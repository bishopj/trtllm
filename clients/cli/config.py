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
        
        # Enable Rich rendering for enhanced CLI output
        # Set TRTLLM_USE_RICH=false to use plain text rendering
        # Can be toggled at runtime with //pp on and //pp off commands
        self.use_rich = os.getenv("TRTLLM_USE_RICH", "true").lower() in ("true", "1", "yes")


        # Send images from earlier turns again with the history (default: replace
        # them with a text placeholder). Toggle with //history-images on|off
        self.keep_history_images = os.getenv("TRTLLM_KEEP_HISTORY_IMAGES", "false").lower() in ("true", "1", "yes")
