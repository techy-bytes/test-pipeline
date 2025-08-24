## Final Test
```
kubectl get services

EXTERNAL_IP=35.224.9.205

curl http://$EXTERNAL_IP

curl http://$EXTERNAL_IP/health

curl -X POST "http://$EXTERNAL_IP/predict" \
  -H "Content-Type: application/json" \
  -d '{"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2}'


curl -X POST http://$EXTERNAL_IP/predict_batch \
  -H "Content-Type: application/json" \
  -d '[
    {"sepal_length": 5.1, "sepal_width": 3.5, "petal_length": 1.4, "petal_width": 0.2},
    {"sepal_length": 6.2, "sepal_width": 2.9, "petal_length": 4.3, "petal_width": 1.3}
  ]'
```
