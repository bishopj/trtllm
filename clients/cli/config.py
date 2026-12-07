"""
config.py

Runtime configuration.
"""
import os


class Config:
    def __init__(self):
        self.model = os.getenv(
                           "TRTLLM_MODEL",
                           "qwen38"
                        )

        self.endpoint = os.getenv(
                            "TRTLLM_ENDPOINT",
                            "http://localhost:9001/v1/chat/completions"
                        )

        self.temperature = 0.8

        self.max_tokens = 8192

        self.thinking = True

        self.timeout = 400
        self.user_id = os.getenv("TRTLLM_USER_ID","bishopj")
        self.data_dir = os.getenv("TRTLLM_CLIENT_DATA_DIR", "/workspace/trtllm/data/client")

