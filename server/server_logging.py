import logging
import sys


def configure_logging():
    logger = logging.getLogger("trtllm")
    if not logger.handlers:
        handler = logging.StreamHandler(sys.stdout)
        handler.setFormatter(
            logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s")
        )
        logger.addHandler(handler)
    logger.setLevel(logging.INFO)
    logger.propagate = False
    logging.getLogger("trtllm.audit").setLevel(logging.INFO)

    # Uvicorn's access log includes the raw URL, including its query string.
    logging.getLogger("uvicorn.access").disabled = True
