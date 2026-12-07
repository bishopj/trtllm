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

PID_FILE="/tmp/qwen-server.pid"

case "${1:-start}" in

start)

    if [ -f "${PID_FILE}" ]; then
        PID=$(cat "${PID_FILE}")

        if kill -0 ${PID} 2>/dev/null; then
            echo
            echo "Server already running (PID ${PID})"
            echo
            exit 0
        fi

        rm -f "${PID_FILE}"
    fi

    echo
    echo "Starting Qwen server..."
    echo

    cd /workspace/trtllm/services

    export CONFIG_FILE=${CONFIG_FILE}
    export PYTHONPATH=/workspace/trtllm/server

    nohup python3 start_server.py \
        >/tmp/qwen-server.log 2>&1 &

    PID=$!

    echo ${PID} > "${PID_FILE}"

    echo "Server started."
    echo "PID    : ${PID}"
    echo "Port   : ${PORT}"
    echo
    echo "View log:"
    echo "    tail -f /tmp/qwen-server.log"
    echo
    ;;

stop)

    echo

    if [ ! -f "${PID_FILE}" ]; then
        echo "Server not running."
        echo
        exit 0
    fi

    PID=$(cat "${PID_FILE}")

    if kill -0 ${PID} 2>/dev/null; then
        echo "Stopping server (PID ${PID})..."
        kill ${PID}
    fi

    rm -f "${PID_FILE}"

    echo "Server stopped."
    echo
    ;;

restart)

    "${0}" stop
    sleep 1
    "${0}" start
    ;;

status)

    echo

    if [ ! -f "${PID_FILE}" ]; then
        echo "Server not running."
        echo
        exit 1
    fi

    PID=$(cat "${PID_FILE}")

    if kill -0 ${PID} 2>/dev/null; then
        echo "Server running."
        echo "PID  : ${PID}"
        echo "Port : ${PORT}"
    else
        echo "PID file exists but process is not running."
    fi

    echo
    ;;

logs)

    tail -f /tmp/qwen-server.log
    ;;

*)

    echo
    echo "Usage:"
    echo "    devstart-qwen.sh start"
    echo "    devstart-qwen.sh stop"
    echo "    devstart-qwen.sh restart"
    echo "    devstart-qwen.sh status"
    echo "    devstart-qwen.sh logs"
    echo
    exit 1
    ;;

esac