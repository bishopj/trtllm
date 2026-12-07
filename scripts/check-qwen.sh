#!/bin/bash

echo
echo "=== Root Endpoint ==="
curl -s http://localhost:9001/

echo
echo
echo "=== Models Endpoint ==="
curl -s http://localhost:9001/v1/models

echo
echo
echo "=== Sample Completion ==="

curl -s \
  -X POST \
  http://localhost:9001/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "messages":[
      {
        "role":"user",
        "content":"Reply with the word OK"
      }
    ]
  }'

echo
echo
echo "=== Health Check Complete ==="