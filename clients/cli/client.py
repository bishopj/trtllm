"""
client.py

HTTP interface to TRT-LLM service.
"""

import requests
from urllib.parse import urlsplit, urlunsplit
from logger_config import get_logger
from identity import load_user_id

logger = get_logger(__name__)

class TRTLLMClient:

    def __init__(self, config):

        self.config = config
        self.user_id = load_user_id(config.user_id, config.data_dir)
        self.conversation_id = None
        endpoint = urlsplit(config.endpoint)
        suffix = "/v1/chat/completions"
        if not endpoint.path.endswith(suffix) or endpoint.query or endpoint.fragment:
            raise ValueError("TRTLLM_ENDPOINT must end in /v1/chat/completions without query or fragment.")
        self.control_url = urlunsplit((endpoint.scheme, endpoint.netloc, endpoint.path[:-len(suffix)], "", ""))

    def control(self, method, path, **kwargs):
        response = requests.request(
            method, self.control_url + "/control" + path,
            headers={"X-User-Id": self.user_id}, timeout=self.config.timeout, **kwargs,
        )
        response.raise_for_status()
        return response.json() if response.content else None

    def start_conversation(self):
        result = self.control("POST", "/conversations", json={"type": "chat"})
        self.conversation_id = result["id"]

    def chat(self, messages):
        """
        Send messages to LLM, excluding thinking blocks.
        
        The messages may contain a 'thinking' field for debugging/logging,
        but we only send 'role' and 'content' to the LLM to avoid confusion.
        """
        
        # Filter messages to exclude thinking field
        payload_messages = []
        for msg in messages:
            # Only include role and content, exclude thinking field
            payload_msg = {
                "role": msg["role"],
                "content": msg["content"]+"\n",
            }
            payload_messages.append(payload_msg)

        payload = {
            "model": self.config.model,
            "messages": payload_messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens
        }

        
        logger.debug("Sending payload to LLM")
        import json

        logger.debug(
            "PAYLOAD:\n%s",
            json.dumps(payload, indent=2)
        )

        
        response = requests.post(
            self.config.endpoint,
            json=payload,
            headers={
                "X-User-Id": self.user_id,
                **({"X-Conversation-Id": self.conversation_id} if self.conversation_id else {}),
            },
            timeout=self.config.timeout
        )

        response.raise_for_status()

        data = response.json()

        logger.debug(
            "RAW RESPONSE:\n%s",
            json.dumps(data, indent=2)
        )

        reply = data["choices"][0]["message"]["content"]
        finish_reason = data["choices"][0].get("finish_reason", "unknown")
        
        # Log finish_reason for debugging
        logger.debug(f"Finish reason: {finish_reason}")
        if finish_reason != "stop":
            logger.info(f"Response ended with finish_reason: {finish_reason}")

        #print("\nDEBUG RESPONSE:")
        #print(repr(reply))
        #print()

        return reply
