#!/bin/bash
set -e
/workspace/trtllm/scripts/devstart-qwen.sh
docker exec -it trtllm-qwen38-dev bash -lc "
    /workspace/trtllm/scripts/devstart-openai.sh
"

