import os
import logging
import uvicorn

from config_loader import load_config
from server_logging import configure_logging

logger = logging.getLogger("trtllm.startup")


def main():
    configure_logging()

    config_file = os.environ.get(
        "CONFIG_FILE",
        "/workspace/trtllm/configs/qwen38.yaml"
    )

    try:
        cfg = load_config(config_file)
        service_name = cfg["service"]["name"]
        host = cfg["service"]["host"]
        port = cfg["service"]["port"]
        model_name = cfg["model"]["name"]
    except Exception as exc:
        logger.error("Configuration load failed error_type=%s", type(exc).__name__)
        raise RuntimeError("Configuration load failed") from None

    logger.info(
        "Starting server service=%s model=%s host=%s port=%s",
        service_name, model_name, host, port,
    )

    uvicorn.run(
        "openai_server:app",
        host=host,
        port=port,
        access_log=False,
    )


if __name__ == "__main__":
    main()