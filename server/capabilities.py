"""
Model capability management system.

Tracks which features each model supports (text, tool calling, multimodal, etc.)
and validates incoming requests against model capabilities.
"""

from typing import Any
from pydantic import BaseModel
import logging

logger = logging.getLogger(__name__)


class UnsupportedCapabilityError(Exception):
    """Raised when a model doesn't support a requested capability"""
    
    def __init__(self, capability: str, model: str, reason: str = ""):
        self.capability = capability
        self.model = model
        self.reason = reason
        super().__init__(
            f"Model '{model}' does not support {capability}" + 
            (f": {reason}" if reason else "")
        )
    
    def to_openai_error(self) -> dict[str, Any]:
        """Convert to OpenAI-compatible error response"""
        return {
            "error": {
                "message": str(self),
                "type": "invalid_request_error",
                "code": "unsupported_capability",
                "capability": self.capability
            }
        }


def load_capabilities(model_config: dict[str, Any]) -> dict[str, Any]:
    """
    Load model capabilities from config.
    
    Args:
        model_config: Model configuration dict (from config.yaml)
    
    Returns:
        Dictionary of capabilities with metadata
    """
    capabilities = model_config.get("capabilities", {})
    
    if not capabilities:
        logger.warning(f"Model {model_config.get('name', 'unknown')} has no capabilities defined")
        # Return minimal defaults for backward compatibility
        return {"text": {"enabled": True}}
    
    return capabilities


def has_multimodal_content(messages: list[dict[str, Any]]) -> bool:
    """
    Check if messages contain multimodal content (images, etc).
    
    Args:
        messages: List of message dicts in OpenAI format
    
    Returns:
        True if any message contains non-text content
    """
    for message in messages:
        content = message.get("content")
        
        # String content is text-only
        if isinstance(content, str):
            continue
        
        # Array content might have images
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict):
                    if block.get("type") != "text":
                        return True
    
    return False


def count_images(messages: list[dict[str, Any]]) -> int:
    """
    Count total images in messages.
    
    Args:
        messages: List of message dicts in OpenAI format
    
    Returns:
        Number of image blocks found
    """
    count = 0
    for message in messages:
        content = message.get("content")
        
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "image_url":
                    count += 1
    
    return count


def get_image_formats(messages: list[dict[str, Any]]) -> set[str]:
    """
    Get formats of all images in messages.
    
    Args:
        messages: List of message dicts in OpenAI format
    
    Returns:
        Set of image format strings (lowercase)
    """
    formats = set()
    for message in messages:
        content = message.get("content")
        
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "image_url":
                    image_url = block.get("image_url", {})
                    if isinstance(image_url, dict):
                        url = image_url.get("url", "")
                        # Extract format from data URL or filename
                        if url.startswith("data:image/"):
                            fmt = url.split(";")[0].replace("data:image/", "").lower()
                            formats.add(fmt)
                        elif "." in url:
                            fmt = url.split(".")[-1].split("?")[0].lower()
                            formats.add(fmt)
    
    return formats


def check_request_capability(
    messages: list[dict[str, Any]],
    tools: list[dict[str, Any]] | None,
    capabilities: dict[str, Any]
) -> tuple[bool, str]:
    """
    Check if model supports all requested capabilities.
    
    Args:
        messages: Chat messages in OpenAI format
        tools: Tool definitions (if any)
        capabilities: Model capabilities from config
    
    Returns:
        Tuple of (is_supported: bool, error_message: str)
    """
    
    # Check multimodal
    if has_multimodal_content(messages):
        multimodal_cap = capabilities.get("multimodal", {})
        
        if not multimodal_cap.get("enabled"):
            return False, "Model does not support multimodal/vision input"
        
        # Check image count
        image_count = count_images(messages)
        max_images = multimodal_cap.get("max_images_per_request", 1)
        if image_count > max_images:
            return False, f"Model supports max {max_images} image(s) per request, got {image_count}"
        
        # Check image formats
        image_formats = get_image_formats(messages)
        allowed_formats = set(fmt.lower() for fmt in multimodal_cap.get("image_formats", []))
        
        if image_formats and allowed_formats:
            unsupported = image_formats - allowed_formats
            if unsupported:
                return False, f"Model does not support {', '.join(unsupported)} image format(s). Supported: {', '.join(allowed_formats)}"
    
    # Check tool calling
    if tools:
        tool_calling_cap = capabilities.get("tool_calling", {})
        
        if not tool_calling_cap.get("enabled"):
            return False, "Model does not support tool calling"
    
    return True, ""


def validate_model_capabilities(config: dict[str, Any]) -> dict[str, Any]:
    """
    Validate that model capabilities are properly configured.
    
    Args:
        config: Model config section
    
    Returns:
        Validated capabilities dict
    
    Raises:
        ValueError: If capabilities are invalid
    """
    capabilities = config.get("capabilities", {})
    
    # Validate multimodal if present
    if "multimodal" in capabilities:
        mm = capabilities["multimodal"]
        if not isinstance(mm, dict):
            raise ValueError("multimodal capability must be a dict")
        
        if "max_image_size_mb" in mm:
            if mm["max_image_size_mb"] <= 0:
                raise ValueError("max_image_size_mb must be positive")
        
        if "max_images_per_request" in mm:
            if mm["max_images_per_request"] <= 0:
                raise ValueError("max_images_per_request must be positive")
        
        if "image_formats" in mm:
            if not isinstance(mm["image_formats"], list):
                raise ValueError("image_formats must be a list")
            if not mm["image_formats"]:
                raise ValueError("image_formats cannot be empty")
    
    return capabilities


def get_capability_summary(capabilities: dict[str, Any]) -> str:
    """
    Get human-readable summary of model capabilities.
    
    Args:
        capabilities: Model capabilities from config
    
    Returns:
        Formatted string describing capabilities
    """
    enabled = []
    
    if capabilities.get("text", {}).get("enabled"):
        enabled.append("Text")
    
    if capabilities.get("tool_calling", {}).get("enabled"):
        enabled.append("Tool Calling")
    
    if capabilities.get("multimodal", {}).get("enabled"):
        mm_type = capabilities["multimodal"].get("type", "vision")
        enabled.append(f"Multimodal ({mm_type})")
    
    if not enabled:
        return "No capabilities enabled"
    
    return ", ".join(enabled)
