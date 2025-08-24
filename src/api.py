# Enhanced API with OpenTelemetry tracing and Google Cloud Logging
# This example demonstrates a FastAPI application instrumented with OpenTelemetry
# to send traces to Google Cloud Trace and logs to Google Cloud Logging.
# The logs are automatically correlated with the traces.

from fastapi import FastAPI, HTTPException, Request
from pydantic import BaseModel
import joblib
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
import os
import logging
import json
import time
from typing import List
from contextlib import asynccontextmanager

# Import OpenTelemetry components
try:
    from opentelemetry import trace
    from opentelemetry.instrumentation.fastapi import FastAPIInstrumentor
    from opentelemetry.instrumentation.logging import LoggingInstrumentor
    from opentelemetry.sdk.trace import TracerProvider
    from opentelemetry.sdk.trace.export import BatchSpanProcessor
    from opentelemetry.exporter.gcp.trace import GcpSpanExporter
    
    # Import Google Cloud Logging handler
    from google.cloud.logging.handlers import CloudLoggingHandler, setup_logging
    from google.cloud import logging as cloud_logging
    
    TELEMETRY_AVAILABLE = True
    print("OpenTelemetry and Google Cloud Logging available")
except ImportError as e:
    print(f"OpenTelemetry or Google Cloud Logging not available: {e}")
    print("Falling back to basic logging")
    TELEMETRY_AVAILABLE = False

# Global variables for model, label encoder, and telemetry
model = None
label_encoder = None
tracer_provider = None
feature_names = ['sepal_length', 'sepal_width', 'petal_length', 'petal_width']

def setup_telemetry():
    """Configures logging and tracing for the application."""
    global tracer_provider
    
    if not TELEMETRY_AVAILABLE:
        # Fallback to structured logging
        logging.basicConfig(level=logging.INFO, format='%(message)s')
        return

    try:
        # 1. Configure Google Cloud Logging
        log_client = cloud_logging.Client()
        handler = CloudLoggingHandler(log_client)
        setup_logging(handler, log_level=logging.INFO)
        print("Successfully configured Google Cloud Logging.")
        
        # 2. Configure OpenTelemetry for Tracing
        tracer_provider = TracerProvider()
        gcp_exporter = GcpSpanExporter()
        tracer_provider.add_span_processor(BatchSpanProcessor(gcp_exporter))
        trace.set_tracer_provider(tracer_provider)
        
        # 3. Instrument the standard `logging` library
        LoggingInstrumentor().instrument(set_logging_format=True)
        print("Successfully configured OpenTelemetry tracing.")
        
    except Exception as e:
        print(f"Could not configure telemetry: {e}. Using basic logging.")
        logging.basicConfig(level=logging.INFO)

def shutdown_telemetry():
    """Shuts down the tracer provider."""
    if tracer_provider:
        tracer_provider.shutdown()
        print("Tracer provider shut down.")

def log_structured(level: str, message: str, **kwargs):
    """Log structured data - works with or without GCP logging"""
    logger = logging.getLogger(__name__)
    log_data = {"message": message, "service": "exam-api", **kwargs}
    
    if level.upper() == "ERROR":
        logger.error(json.dumps(log_data))
    elif level.upper() == "WARNING":
        logger.warning(json.dumps(log_data))
    else:
        logger.info(json.dumps(log_data))

class IrisFeatures(BaseModel):
    sepal_length: float
    sepal_width: float
    petal_length: float
    petal_width: float

class PredictionResponse(BaseModel):
    species: str
    confidence: float

def load_model():
    """Load the trained model and label encoder."""
    global model, label_encoder
    
    log_structured("INFO", "Attempting to load model and label encoder")
    
    if os.path.exists('model.joblib') and os.path.exists('label_encoder.joblib'):
        model = joblib.load('model.joblib')
        label_encoder = joblib.load('label_encoder.joblib')
        log_structured("INFO", "Model and label encoder loaded successfully")
        return True
    
    log_structured("WARNING", "Model files not found, will need to train new model")
    return False

def train_and_save_model():
    """Train the model and save it for inference."""
    global model, label_encoder
    
    log_structured("INFO", "Starting model training")
    
    # Try different possible data paths
    data_paths = ['data/iris.csv', '../data/iris.csv', './data/iris.csv']
    df = None
    
    for path in data_paths:
        if os.path.exists(path):
            df = pd.read_csv(path)
            log_structured("INFO", f"Found data at {path}")
            break
    
    if df is None:
        raise FileNotFoundError("Could not find iris.csv in any of the expected locations")
    
    # Prepare features and target
    X = df[feature_names]
    y = df['species']
    
    # Encode labels
    label_encoder = LabelEncoder()
    y_encoded = label_encoder.fit_transform(y)
    
    # Train model
    model = RandomForestClassifier(random_state=42, n_estimators=100)
    model.fit(X, y_encoded)
    
    # Save model and encoder
    joblib.dump(model, 'model.joblib')
    joblib.dump(label_encoder, 'label_encoder.joblib')
    
    log_structured("INFO", "Model training completed and saved", 
                  dataset_size=len(df), 
                  features=len(feature_names),
                  classes=list(df['species'].unique()))
    
    return True

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifespan management"""
    # On startup
    setup_telemetry()
    
    global model, label_encoder
    if not load_model():
        log_structured("INFO", "Model not found. Training new model...")
        train_and_save_model()
        log_structured("INFO", "Model trained and saved successfully")
    else:
        log_structured("INFO", "Model loaded successfully")
    
    log_structured("INFO", "Application startup complete")
    yield
    
    # On shutdown
    shutdown_telemetry()
    log_structured("INFO", "Application shutdown complete")

app = FastAPI(title="Exam API - Iris Classifier", version="1.0.0", lifespan=lifespan)

# Instrument FastAPI with OpenTelemetry if available
if TELEMETRY_AVAILABLE:
    try:
        FastAPIInstrumentor.instrument_app(app)
        print("FastAPI instrumented with OpenTelemetry")
    except Exception as e:
        print(f"Could not instrument FastAPI: {e}")

# Get tracer and logger
if TELEMETRY_AVAILABLE:
    try:
        tracer = trace.get_tracer(__name__)
    except:
        tracer = None
else:
    tracer = None

logger = logging.getLogger(__name__)

@app.middleware("http")
async def log_requests(request: Request, call_next):
    """Log all incoming requests with tracing support"""
    start_time = time.time()
    
    log_structured("INFO", "Incoming request", 
                  method=request.method, 
                  url=str(request.url),
                  client_ip=request.client.host if request.client else "unknown")
    
    response = await call_next(request)
    
    process_time = time.time() - start_time
    log_structured("INFO", "Request completed",
                  method=request.method,
                  url=str(request.url),
                  status_code=response.status_code,
                  process_time_ms=round(process_time * 1000, 2))
    
    return response

@app.get("/")
async def root():
    """Health check endpoint with tracing."""
    log_structured("INFO", "Root endpoint accessed")
    
    if tracer:
        with tracer.start_as_current_span("root_endpoint") as span:
            span.set_attribute("endpoint", "/")
            span.set_attribute("service.name", "exam-api")
            result = {"message": "Exam API - Iris Classifier is running", "status": "healthy"}
            return result
    else:
        return {"message": "Exam API - Iris Classifier is running", "status": "healthy"}

@app.get("/health")
async def health_check():
    """Detailed health check with tracing."""
    log_structured("INFO", "Health check endpoint accessed")
    
    if model is None or label_encoder is None:
        log_structured("ERROR", "Health check failed - model not loaded")
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if tracer:
        with tracer.start_as_current_span("health_check") as span:
            span.set_attribute("model.loaded", True)
            span.set_attribute("features.count", len(feature_names))
            span.set_attribute("classes.count", len(label_encoder.classes_))
            
            result = {
                "status": "healthy",
                "model_loaded": True,
                "feature_names": feature_names,
                "classes": label_encoder.classes_.tolist()
            }
            return result
    else:
        return {
            "status": "healthy",
            "model_loaded": True,
            "feature_names": feature_names,
            "classes": label_encoder.classes_.tolist()
        }

@app.post("/predict", response_model=PredictionResponse)
async def predict(features: IrisFeatures):
    """Predict iris species based on features with tracing."""
    log_structured("INFO", "Single prediction request", 
                  sepal_length=features.sepal_length,
                  sepal_width=features.sepal_width,
                  petal_length=features.petal_length,
                  petal_width=features.petal_width)
    
    if model is None or label_encoder is None:
        log_structured("ERROR", "Prediction failed - model not loaded")
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    try:
        if tracer:
            with tracer.start_as_current_span("single_prediction") as span:
                span.set_attribute("input.sepal_length", features.sepal_length)
                span.set_attribute("input.sepal_width", features.sepal_width)
                span.set_attribute("input.petal_length", features.petal_length)
                span.set_attribute("input.petal_width", features.petal_width)
                
                # Prepare features for prediction
                feature_array = np.array([[
                    features.sepal_length,
                    features.sepal_width,
                    features.petal_length,
                    features.petal_width
                ]])
                
                # Make prediction
                prediction = model.predict(feature_array)[0]
                probabilities = model.predict_proba(feature_array)[0]
                
                # Decode prediction
                species = label_encoder.inverse_transform([prediction])[0]
                confidence = float(max(probabilities))
                
                span.set_attribute("output.species", species)
                span.set_attribute("output.confidence", confidence)
                
                log_structured("INFO", "Single prediction completed",
                              predicted_species=species,
                              confidence=confidence)
                
                return PredictionResponse(species=species, confidence=confidence)
        else:
            # Fallback without tracing
            feature_array = np.array([[
                features.sepal_length,
                features.sepal_width,
                features.petal_length,
                features.petal_width
            ]])
            
            prediction = model.predict(feature_array)[0]
            probabilities = model.predict_proba(feature_array)[0]
            species = label_encoder.inverse_transform([prediction])[0]
            confidence = float(max(probabilities))
            
            log_structured("INFO", "Single prediction completed",
                          predicted_species=species,
                          confidence=confidence)
            
            return PredictionResponse(species=species, confidence=confidence)
    
    except Exception as e:
        log_structured("ERROR", "Single prediction failed", error=str(e))
        raise HTTPException(status_code=500, detail=f"Prediction failed: {str(e)}")

@app.post("/predict_batch")
async def predict_batch(features_list: List[IrisFeatures]):
    """Predict iris species for multiple samples with enhanced tracing."""
    log_structured("INFO", "Batch prediction request", batch_size=len(features_list))
    
    if model is None or label_encoder is None:
        log_structured("ERROR", "Batch prediction failed - model not loaded")
        raise HTTPException(status_code=503, detail="Model not loaded")
    
    if not features_list:
        log_structured("INFO", "Empty batch prediction request")
        return []
    
    try:
        if tracer:
            with tracer.start_as_current_span("batch_prediction") as span:
                span.set_attribute("batch.size", len(features_list))
                
                with tracer.start_as_current_span("data_preparation") as prep_span:
                    # Prepare features for prediction
                    feature_arrays = []
                    for features in features_list:
                        feature_arrays.append([
                            features.sepal_length,
                            features.sepal_width,
                            features.petal_length,
                            features.petal_width
                        ])
                    
                    feature_matrix = np.array(feature_arrays)
                    prep_span.set_attribute("data.shape", str(feature_matrix.shape))
                
                with tracer.start_as_current_span("model_inference") as inf_span:
                    # Make predictions
                    predictions = model.predict(feature_matrix)
                    probabilities = model.predict_proba(feature_matrix)
                    inf_span.set_attribute("model.type", "RandomForestClassifier")
                    inf_span.set_attribute("predictions.count", len(predictions))
                
                with tracer.start_as_current_span("results_processing") as proc_span:
                    # Decode predictions
                    results = []
                    species_counts = {}
                    for i, pred in enumerate(predictions):
                        species = label_encoder.inverse_transform([pred])[0]
                        confidence = float(max(probabilities[i]))
                        results.append(PredictionResponse(species=species, confidence=confidence))
                        
                        # Count species for logging
                        species_counts[species] = species_counts.get(species, 0) + 1
                    
                    avg_confidence = round(sum(float(max(prob)) for prob in probabilities) / len(probabilities), 3)
                    
                    span.set_attribute("results.species_distribution", str(species_counts))
                    span.set_attribute("results.avg_confidence", avg_confidence)
                    proc_span.set_attribute("species.unique_count", len(species_counts))
                    
                    log_structured("INFO", "Batch prediction completed",
                                  batch_size=len(features_list),
                                  species_distribution=species_counts,
                                  avg_confidence=avg_confidence)
                    
                    return results
        else:
            # Fallback without tracing
            feature_arrays = []
            for features in features_list:
                feature_arrays.append([
                    features.sepal_length,
                    features.sepal_width,
                    features.petal_length,
                    features.petal_width
                ])
            
            feature_matrix = np.array(feature_arrays)
            predictions = model.predict(feature_matrix)
            probabilities = model.predict_proba(feature_matrix)
            
            results = []
            species_counts = {}
            for i, pred in enumerate(predictions):
                species = label_encoder.inverse_transform([pred])[0]
                confidence = float(max(probabilities[i]))
                results.append(PredictionResponse(species=species, confidence=confidence))
                species_counts[species] = species_counts.get(species, 0) + 1
            
            avg_confidence = round(sum(float(max(prob)) for prob in probabilities) / len(probabilities), 3)
            
            log_structured("INFO", "Batch prediction completed",
                          batch_size=len(features_list),
                          species_distribution=species_counts,
                          avg_confidence=avg_confidence)
            
            return results
    
    except Exception as e:
        log_structured("ERROR", "Batch prediction failed", 
                      batch_size=len(features_list),
                      error=str(e))
        raise HTTPException(status_code=500, detail=f"Batch prediction failed: {str(e)}")

if __name__ == "__main__":
    import uvicorn
    port = int(os.environ.get("PORT", 8000))
    uvicorn.run(app, host="0.0.0.0", port=port)
