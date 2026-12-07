#!/bin/bash

set -e

CONFIG_FILE="/workspace/trtllm/configs/qwen38.yaml"

CONTAINER_NAME=$(
    python3 /workspace/trtllm/scripts/read_config.py \
    ${CONFIG_FILE} \
    container.name
)

PORT=$(
    python3 /workspace/trtllm/scripts/read_config.py \
    ${CONFIG_FILE} \
    service.port
)

IMAGE="bishop/trtllm-runtime:1.0"

echo
echo "Stopping old container if present..."

docker stop ${CONTAINER_NAME} >/dev/null 2>&1 || true
docker rm   ${CONTAINER_NAME} >/dev/null 2>&1 || true

echo
echo "Starting ${CONTAINER_NAME}..."

docker run -d \
  --name ${CONTAINER_NAME} \
  --gpus all \
  --ipc=host \
  --ulimit memlock=-1 \
  --ulimit stack=67108864 \
  -p ${PORT}:${PORT} \
  -v /workspace:/workspace \
  ${IMAGE} \
  bash -lc "
    cd /workspace/trtllm/server &&
    export CONFIG_FILE=${CONFIG_FILE} &&
    export PYTHONPATH=/workspace/trtllm/server &&
    exec python3 start_server.py
  "

echo
echo "Container started."
echo
echo "Monitor startup with:"
echo "    /workspace/trtllm/scripts/logs-qwen.sh"
echo
echo "Check health with:"
echo "    /workspace/trtllm/scripts/check-qwen.sh"
echo