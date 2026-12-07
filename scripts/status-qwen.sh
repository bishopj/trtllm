#!/bin/bash

docker ps \
  --filter "name=trtllm-qwen38"

echo
curl -s http://localhost:9001/ || true
echo
