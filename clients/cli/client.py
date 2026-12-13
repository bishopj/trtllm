"""
client.py

HTTP interface to TRT-LLM service.
"""

import requests
from urllib.parse import urlsplit, urlunsplit
from logger_config import get_logger
from identity import load_user_id
from response_handler import LLMResponse
from history_images import strip_client_metadata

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

    def chat(self, messages, tools=None):
        """
        Send messages to LLM, returning structured response.
        
        The messages may contain:
        - 'thinking' field (for debugging/logging) - excluded from payload
        - 'tool_call_id' field (for tool role messages) - included in payload
        - 'role': one of "user", "assistant", "tool"
        - 'content': message text (string) OR multimodal content blocks (array)
        
        Only role, content, and tool_call_id are sent to the LLM.
        Tool role messages must have tool_call_id set.
        
        Args:
            messages: List of message dicts
            tools: Optional list of tool definitions in OpenAI format
            
        Returns:
            LLMResponse object containing:
            - content: Text response from LLM
            - finish_reason: "stop", "tool_calls", "length", etc.
            - tool_calls: List of ToolCall objects if finish_reason="tool_calls"
            - raw_response: Original API response dict (for debugging)
        """
        
        payload_messages = []
        for msg in messages:
            payload_msg = {
                "role": msg["role"],
                "content": strip_client_metadata(msg.get("content", "")),
            }
            
            # For tool role messages, include tool_call_id
            if msg["role"] == "tool" and msg.get("tool_call_id"):
                payload_msg["tool_call_id"] = msg["tool_call_id"]
            
            # For user/assistant with text content, add newline if not empty or not multimodal
            # Note: multimodal messages have content as list, text messages have content as string
            if msg["role"] in ("user", "assistant") and payload_msg["content"]:
                # Only append newline if content is a string (not multimodal array)
                if isinstance(payload_msg["content"], str):
                    payload_msg["content"] = payload_msg["content"] + "\n"
            
            payload_messages.append(payload_msg)

        payload = {
            "model": self.config.model,
            "messages": payload_messages,
            "temperature": self.config.temperature,
            "max_tokens": self.config.max_tokens
        }
        
        # Add tools if provided
        if tools:
            payload["tools"] = tools
        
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

        # Parse into structured LLMResponse
        llm_response = LLMResponse.from_api_response(data)
        
        # Log details
        logger.debug(f"Finish reason: {llm_response.finish_reason}")
        if llm_response.finish_reason != "stop":
            logger.info(f"Response ended with finish_reason: {llm_response.finish_reason}")
        
        if llm_response.tool_calls:
            logger.info(f"Response includes {len(llm_response.tool_calls)} tool call(s)")
            for tc in llm_response.tool_calls:
                logger.debug(f"  Tool call: {tc.id} -> {tc.name}")

        return llm_response

    def chat_with_image(self, text: str, image_path: str, tools=None):
        """
        Send a text question with an image to the LLM.
        
        Supports OpenAI-compatible multimodal format with structured content blocks.
        Image is encoded as base64 data URL for transmission.
        
        Args:
            text: Question or instruction for the image
            image_path: Path to local image file (jpg, png, gif, webp)
            tools: Optional list of tool definitions in OpenAI format
            
        Returns:
            LLMResponse object containing structured response
            
        Raises:
            ImageValidationError: If image file is invalid or unsupported
            ImageProcessingError: If image encoding fails
        """
        from image_utils import build_multimodal_message
        
        # Build multimodal message with text and image
        message = build_multimodal_message(text, image_path)
        
        logger.debug(f"Sending multimodal message with image: {image_path}")
        
        # Send to LLM
        return self.chat([message], tools=tools)
    
    def chat_with_images(self, text: str, image_paths: list, tools=None):
        """
        Send a text question with multiple images to the LLM.
        
        Supports OpenAI-compatible multimodal format with structured content blocks.
        Images are encoded as base64 data URLs for transmission.
        
        Args:
            text: Question or instruction for the images
            image_paths: List of paths to local image files
            tools: Optional list of tool definitions in OpenAI format
            
        Returns:
            LLMResponse object containing structured response
            
        Raises:
            ImageValidationError: If any image file is invalid or unsupported
            ImageProcessingError: If image encoding fails
        """
        from image_utils import create_text_content_block, create_image_content_block
        
        # Build content blocks with text and images
        content_blocks = [create_text_content_block(text)]
        
        for image_path in image_paths:
            content_blocks.append(create_image_content_block(image_path))
            logger.debug(f"Added image to message: {image_path}")
        
        message = {
            "role": "user",
            "content": content_blocks
        }
        
        logger.debug(f"Sending multimodal message with {len(image_paths)} image(s)")
        
        # Send to LLM
        return self.chat([message], tools=tools)
