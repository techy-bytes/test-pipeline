# 📊 GCP Logs Monitoring Guide for Load Testing

This guide shows you how to monitor your exam-api logs in Google Cloud Platform during load testing.

## 🔍 **Viewing Logs in GCP Console**

### **Method 1: Google Cloud Console (Web UI)**

1. **Navigate to Cloud Logging**:
   ```
   https://console.cloud.google.com/logs
   ```

2. **Filter for your application**:
   ```
   resource.type="k8s_container"
   resource.labels.container_name="exam-api"
   resource.labels.cluster_name="exam"
   ```

3. **Advanced filters for load testing**:
   ```
   # All API requests
   jsonPayload.message="Incoming request"
   
   # Batch predictions only
   jsonPayload.message="Batch prediction request"
   
   # Prediction results
   jsonPayload.message="Batch prediction completed"
   
   # Errors only
   severity="ERROR"
   
   # High traffic monitoring
   jsonPayload.process_time_ms>1000
   ```

### **Method 2: Command Line (gcloud)**

```bash
# Real-time log streaming
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api" \
  --limit=50 \
  --format="table(timestamp,jsonPayload.message,jsonPayload.method,jsonPayload.batch_size,jsonPayload.process_time_ms)" \
  --freshness=1m

# Filter for batch predictions during load test
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed'" \
  --limit=100 \
  --format="table(timestamp,jsonPayload.batch_size,jsonPayload.species_distribution,jsonPayload.avg_confidence)"

# Monitor errors during load test
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND severity=ERROR" \
  --limit=50 \
  --format="table(timestamp,jsonPayload.message,jsonPayload.error)"

# Performance monitoring
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.process_time_ms>500" \
  --limit=50 \
  --format="table(timestamp,jsonPayload.method,jsonPayload.url,jsonPayload.process_time_ms)"
```

## 📈 **Load Testing Monitoring Dashboard**

### **Key Metrics to Watch:**

1. **Request Volume**:
   ```bash
   # Count requests per minute
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Incoming request'" \
     --format="value(timestamp)" | wc -l
   ```

2. **Batch Processing Stats**:
   ```bash
   # Average batch size and confidence
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed'" \
     --limit=100 \
     --format="csv(jsonPayload.batch_size,jsonPayload.avg_confidence)"
   ```

3. **Performance Metrics**:
   ```bash
   # Response times
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Request completed'" \
     --limit=100 \
     --format="csv(jsonPayload.process_time_ms,jsonPayload.status_code)"
   ```

## 🚨 **Real-time Monitoring During Load Test**

### **Terminal 1: Real-time Request Monitor**
```bash
# Monitor all incoming requests
gcloud logging tail "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Incoming request'" \
  --format="table(timestamp,jsonPayload.method,jsonPayload.url,jsonPayload.client_ip)"
```

### **Terminal 2: Performance Monitor**
```bash
# Monitor response times and status codes
gcloud logging tail "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Request completed'" \
  --format="table(timestamp,jsonPayload.method,jsonPayload.status_code,jsonPayload.process_time_ms)"
```

### **Terminal 3: Prediction Analytics**
```bash
# Monitor batch predictions and results
gcloud logging tail "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed'" \
  --format="table(timestamp,jsonPayload.batch_size,jsonPayload.species_distribution,jsonPayload.avg_confidence)"
```

### **Terminal 4: Error Monitor**
```bash
# Watch for any errors
gcloud logging tail "resource.type=k8s_container AND resource.labels.container_name=exam-api AND severity=ERROR"
```

## 📊 **Load Test Analysis Queries**

### **During Your Locust Load Test:**

1. **Traffic Pattern Analysis**:
   ```bash
   # Requests per endpoint
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Incoming request' AND timestamp>='$(date -d '5 minutes ago' --iso-8601)'" \
     --format="csv(jsonPayload.url)" | sort | uniq -c
   ```

2. **Species Prediction Distribution**:
   ```bash
   # See what species are being predicted most
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed' AND timestamp>='$(date -d '5 minutes ago' --iso-8601)'" \
     --format="value(jsonPayload.species_distribution)"
   ```

3. **Performance Analysis**:
   ```bash
   # Average response time during load test
   gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Request completed' AND timestamp>='$(date -d '5 minutes ago' --iso-8601)'" \
     --format="csv(jsonPayload.process_time_ms)" | awk -F',' '{sum+=$1; n++} END {print "Average response time:", sum/n, "ms"}'
   ```

## 🔧 **Log Analysis Scripts**

### **Quick Performance Summary**:
```bash
#!/bin/bash
echo "=== EXAM API Load Test Summary ==="
echo "Time range: Last 10 minutes"
echo ""

# Total requests
TOTAL_REQUESTS=$(gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Incoming request' AND timestamp>='$(date -d '10 minutes ago' --iso-8601)'" --format="value(timestamp)" | wc -l)
echo "Total requests: $TOTAL_REQUESTS"

# Total batch predictions
BATCH_PREDICTIONS=$(gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed' AND timestamp>='$(date -d '10 minutes ago' --iso-8601)'" --format="value(timestamp)" | wc -l)
echo "Batch predictions: $BATCH_PREDICTIONS"

# Error count
ERRORS=$(gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND severity=ERROR AND timestamp>='$(date -d '10 minutes ago' --iso-8601)'" --format="value(timestamp)" | wc -l)
echo "Errors: $ERRORS"

echo ""
echo "=== Recent Activity ==="
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Batch prediction completed'" \
  --limit=5 \
  --format="table(timestamp,jsonPayload.batch_size,jsonPayload.avg_confidence)"
```

## 📱 **Mobile/Quick Access**

### **One-liner commands for quick checks:**

```bash
# Quick health check
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api" --limit=10 --format="table(timestamp,severity,jsonPayload.message)"

# Quick error check
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND severity=ERROR" --limit=5

# Quick performance check
gcloud logging read "resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.process_time_ms>1000" --limit=10
```

## 🎯 **What to Look For During Load Testing**

### **✅ Good Signs:**
- Consistent response times (< 1000ms)
- No ERROR level logs
- Batch predictions completing successfully
- Even distribution of predicted species
- High confidence scores (> 0.8)

### **⚠️ Warning Signs:**
- Response times > 2000ms consistently
- Increasing error rates
- Memory or CPU related errors
- Timeouts

### **🚨 Red Flags:**
- 503 Service Unavailable errors
- Model loading failures
- Kubernetes pod restarts
- Out of memory errors

## 📊 **Grafana-style Monitoring (Optional)**

If you want to set up more advanced monitoring:

1. **Enable Google Cloud Monitoring**
2. **Create custom dashboards**
3. **Set up alerting policies**

```bash
# Example: Set up log-based metrics
gcloud logging metrics create exam_api_requests \
  --description="Count of API requests" \
  --log-filter="resource.type=k8s_container AND resource.labels.container_name=exam-api AND jsonPayload.message='Incoming request'"

gcloud logging metrics create exam_api_errors \
  --description="Count of API errors" \
  --log-filter="resource.type=k8s_container AND resource.labels.container_name=exam-api AND severity=ERROR"
```

This comprehensive logging setup will give you complete visibility into your API's performance during load testing! 🚀
