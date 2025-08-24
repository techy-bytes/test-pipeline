"""
Enhanced Locust Load Testing Script for Exam API
This script includes better logging and GCP monitoring integration
"""

from locust import HttpUser, task, between, events
import json
import random
import logging
import time
from datetime import datetime

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class APIUser(HttpUser):
    host = "http://35.224.9.205"  # Update with your actual external IP
    wait_time = between(1, 3)
    
    def on_start(self):
        """Called when a user starts"""
        logger.info(f"Load test user started at {datetime.now()}")
        
    def on_stop(self):
        """Called when a user stops"""
        logger.info(f"Load test user stopped at {datetime.now()}")
    
    @task
    def get_endpoint(self):
        """Test the root endpoint"""
        with self.client.get("/", name="Root Health Check", catch_response=True) as response:
            if response.status_code == 200:
                response.success()
                logger.info("Root endpoint - SUCCESS")
            else:
                response.failure(f"Root endpoint failed with status {response.status_code}")
                logger.error(f"Root endpoint - FAILED: {response.status_code}")
    
    @task
    def health_check(self):
        """Test the health endpoint"""
        with self.client.get("/health", name="Health Check", catch_response=True) as response:
            if response.status_code == 200:
                try:
                    result = response.json()
                    if result.get("status") == "healthy":
                        response.success()
                        logger.info("Health check - SUCCESS")
                    else:
                        response.failure("Health check returned unhealthy status")
                        logger.warning("Health check - UNHEALTHY")
                except json.JSONDecodeError:
                    response.failure("Health check response is not valid JSON")
                    logger.error("Health check - INVALID JSON")
            else:
                response.failure(f"Health check failed with status {response.status_code}")
                logger.error(f"Health check - FAILED: {response.status_code}")
    
    @task(3)  # Higher weight for the main functionality
    def predict_batch_task(self):
        """
        POST request with randomized iris data for more realistic testing
        """
        # Generate random iris-like data (2-4 samples per batch)
        batch_size = random.randint(2, 4)
        payload = []
        
        for _ in range(batch_size):
            # Generate realistic iris measurements
            payload.append({
                "sepal_length": round(random.uniform(4.0, 8.0), 1),
                "sepal_width": round(random.uniform(2.0, 5.0), 1),
                "petal_length": round(random.uniform(1.0, 7.0), 1),
                "petal_width": round(random.uniform(0.1, 3.0), 1)
            })
        
        with self.client.post(
            "/predict_batch",
            json=payload,
            headers={"Content-Type": "application/json"},
            name="Batch Prediction (Random)",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    result = response.json()
                    if len(result) == batch_size:
                        # Log species distribution for analysis
                        species_count = {}
                        confidences = []
                        for pred in result:
                            species = pred.get("species")
                            confidence = pred.get("confidence", 0)
                            species_count[species] = species_count.get(species, 0) + 1
                            confidences.append(confidence)
                        
                        avg_confidence = sum(confidences) / len(confidences)
                        
                        response.success()
                        logger.info(f"Batch prediction - SUCCESS: {batch_size} samples, "
                                  f"species: {species_count}, avg_confidence: {avg_confidence:.3f}")
                    else:
                        response.failure(f"Expected {batch_size} predictions, got {len(result)}")
                        logger.error(f"Batch prediction - MISMATCH: expected {batch_size}, got {len(result)}")
                except json.JSONDecodeError:
                    response.failure("Batch prediction response is not valid JSON")
                    logger.error("Batch prediction - INVALID JSON")
                except Exception as e:
                    response.failure(f"Batch prediction analysis failed: {str(e)}")
                    logger.error(f"Batch prediction - ANALYSIS ERROR: {str(e)}")
            else:
                response.failure(f"Batch prediction failed with HTTP {response.status_code}")
                logger.error(f"Batch prediction - HTTP ERROR: {response.status_code}")
    
    @task(1)
    def predict_single_batch(self):
        """
        POST request with single prediction (classic setosa sample)
        """
        payload = [{
            "sepal_length": 5.1, 
            "sepal_width": 3.5, 
            "petal_length": 1.4, 
            "petal_width": 0.2
        }]
        
        with self.client.post(
            "/predict_batch",
            json=payload,
            headers={"Content-Type": "application/json"},
            name="Batch Prediction (Setosa)",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    result = response.json()
                    if len(result) == 1:
                        species = result[0].get("species")
                        confidence = result[0].get("confidence", 0)
                        
                        # This should predict setosa with high confidence
                        if species == "setosa" and confidence > 0.8:
                            response.success()
                            logger.info(f"Setosa prediction - SUCCESS: {species} ({confidence:.3f})")
                        else:
                            response.failure(f"Unexpected setosa prediction: {species} ({confidence:.3f})")
                            logger.warning(f"Setosa prediction - UNEXPECTED: {species} ({confidence:.3f})")
                    else:
                        response.failure(f"Expected 1 prediction, got {len(result)}")
                        logger.error(f"Setosa prediction - MISMATCH: expected 1, got {len(result)}")
                except json.JSONDecodeError:
                    response.failure("Setosa prediction response is not valid JSON")
                    logger.error("Setosa prediction - INVALID JSON")
                except Exception as e:
                    response.failure(f"Setosa prediction analysis failed: {str(e)}")
                    logger.error(f"Setosa prediction - ANALYSIS ERROR: {str(e)}")
            else:
                response.failure(f"Setosa prediction failed with HTTP {response.status_code}")
                logger.error(f"Setosa prediction - HTTP ERROR: {response.status_code}")

    @task(1)
    def predict_single_endpoint(self):
        """
        Test the single prediction endpoint
        """
        payload = {
            "sepal_length": round(random.uniform(4.0, 8.0), 1),
            "sepal_width": round(random.uniform(2.0, 5.0), 1),
            "petal_length": round(random.uniform(1.0, 7.0), 1),
            "petal_width": round(random.uniform(0.1, 3.0), 1)
        }
        
        with self.client.post(
            "/predict",
            json=payload,
            headers={"Content-Type": "application/json"},
            name="Single Prediction",
            catch_response=True
        ) as response:
            if response.status_code == 200:
                try:
                    result = response.json()
                    species = result.get("species")
                    confidence = result.get("confidence", 0)
                    
                    if species in ["setosa", "versicolor", "virginica"] and confidence > 0:
                        response.success()
                        logger.info(f"Single prediction - SUCCESS: {species} ({confidence:.3f})")
                    else:
                        response.failure(f"Invalid single prediction: {species} ({confidence:.3f})")
                        logger.error(f"Single prediction - INVALID: {species} ({confidence:.3f})")
                except json.JSONDecodeError:
                    response.failure("Single prediction response is not valid JSON")
                    logger.error("Single prediction - INVALID JSON")
                except Exception as e:
                    response.failure(f"Single prediction analysis failed: {str(e)}")
                    logger.error(f"Single prediction - ANALYSIS ERROR: {str(e)}")
            else:
                response.failure(f"Single prediction failed with HTTP {response.status_code}")
                logger.error(f"Single prediction - HTTP ERROR: {response.status_code}")


# Event listeners for better monitoring
@events.request.add_listener
def on_request(request_type, name, response_time, response_length, exception, context, **kwargs):
    """Log every request for detailed analysis"""
    if exception:
        logger.error(f"REQUEST FAILED: {request_type} {name} - {exception}")
    else:
        logger.info(f"REQUEST: {request_type} {name} - {response_time:.2f}ms")

@events.test_start.add_listener
def on_test_start(environment, **kwargs):
    """Called when the test starts"""
    logger.info("="*50)
    logger.info("LOAD TEST STARTED")
    logger.info(f"Target: {environment.host}")
    logger.info(f"Users: {environment.runner.target_user_count}")
    logger.info(f"Start time: {datetime.now()}")
    logger.info("="*50)

@events.test_stop.add_listener
def on_test_stop(environment, **kwargs):
    """Called when the test stops"""
    logger.info("="*50)
    logger.info("LOAD TEST COMPLETED")
    logger.info(f"End time: {datetime.now()}")
    logger.info("Check GCP logs for detailed analysis!")
    logger.info("="*50)

# Usage instructions:
"""
To run this load test:

1. Install locust:
   pip install locust

2. Update the host IP in the script (line 17)

3. Run the test:
   locust -f enhanced_load_test.py --host=http://YOUR_EXTERNAL_IP

4. Open browser to http://localhost:8089

5. Monitor logs in GCP using the commands from GCP_LOGS_GUIDE.md

6. Recommended test parameters:
   - Users: Start with 10, gradually increase to 50-100
   - Spawn rate: 5 users per second
   - Duration: 5-10 minutes for meaningful data

Example command line execution:
locust -f enhanced_load_test.py --users 50 --spawn-rate 5 --run-time 300s --host=http://35.224.9.205
"""
