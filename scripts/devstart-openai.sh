#!/bin/bash

cd /workspace/trtllm/server

export CONFIG_FILE=/workspace/trtllm/configs/qwen38.yaml
export PYTHONPATH=/workspace/trtllm/server

exec python3 start_server.py

