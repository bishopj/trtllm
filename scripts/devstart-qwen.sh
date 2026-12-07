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

DEV_CONTAINER_NAME="${CONTAINER_NAME}-dev"

echo
echo "Stopping old development container if present..."

docker stop ${DEV_CONTAINER_NAME} >/dev/null 2>&1 || true
docker rm   ${DEV_CONTAINER_NAME} >/dev/null 2>&1 || true

echo
echo "Starting ${DEV_CONTAINER_NAME}..."

docker run -d \
  --name ${DEV_CONTAINER_NAME} \
  --gpus all \
  --ipc=host \
  --ulimit memlock=-1 \
  --ulimit stack=67108864 \
  -p ${PORT}:${PORT} \
  -v /workspace:/workspace \
  ${IMAGE} \
  sleep infinity

echo
echo "Development container started."
echo
echo "Connect with:"
echo "    docker exec -it ${DEV_CONTAINER_NAME} bash"
echo
echo "Then start the server manually:"
echo
echo "    cd /workspace/trtllm/services"
echo "    export CONFIG_FILE=${CONFIG_FILE}"
echo "    export PYTHONPATH=/workspace/trtllm/server"
echo "    python3 start_server.py"
echo
