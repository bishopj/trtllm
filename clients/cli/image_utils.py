"""
image_utils.py

Image handling utilities for CLI client multimodal support.
Provides functions for encoding, validating, and processing images.
"""

import base64
import os
import json
from pathlib import Path
from typing import Tuple, Optional, Dict, Any

from logger_config import get_logger

logger = get_logger(__name__)

# Configuration
MAX_IMAGE_SIZE_MB = 20
SUPPORTED_FORMATS = {".jpg", ".jpeg", ".png", ".gif", ".webp"}
MIME_TYPE_MAP = {
    ".jpg": "image/jpeg",
    ".jpeg": "image/jpeg",
    ".png": "image/png",
    ".gif": "image/gif",
    ".webp": "image/webp",
}


class ImageValidationError(Exception):
    """Raised when image validation fails."""
    pass


class ImageProcessingError(Exception):
    """Raised when image processing fails."""
    pass


def get_mime_type(image_path: str) -> str:
    """
    Get MIME type for an image file based on extension.
    
    Args:
        image_path: Path to image file
        
    Returns:
        MIME type string (e.g., "image/jpeg")
        
    Raises:
        ImageValidationError: If file extension is not supported
    """
    ext = Path(image_path).suffix.lower()
    if ext not in MIME_TYPE_MAP:
        raise ImageValidationError(
            f"Unsupported image format: {ext}. "
            f"Supported formats: {', '.join(SUPPORTED_FORMATS)}"
        )
    return MIME_TYPE_MAP[ext]


def validate_image_file(image_path: str) -> bool:
    """
    Validate that an image file exists and meets requirements.
    
    Checks:
    - File exists
    - File is readable
    - File format is supported
    - File size is under limit
    
    Args:
        image_path: Path to image file
        
    Returns:
        True if validation passes
        
    Raises:
        ImageValidationError: If validation fails
    """
    path = Path(image_path)
    
    # Check existence
    if not path.exists():
        raise ImageValidationError(f"Image file not found: {image_path}")
    
    # Check if it's a file
    if not path.is_file():
        raise ImageValidationError(f"Path is not a file: {image_path}")
    
    # Check readability
    if not os.access(path, os.R_OK):
        raise ImageValidationError(f"Image file is not readable: {image_path}")
    
    # Check file size
    file_size_mb = path.stat().st_size / (1024 * 1024)
    if file_size_mb > MAX_IMAGE_SIZE_MB:
        raise ImageValidationError(
            f"Image file is too large: {file_size_mb:.2f}MB. "
            f"Maximum allowed size: {MAX_IMAGE_SIZE_MB}MB"
        )
    
    # Check format
    ext = path.suffix.lower()
    if ext not in SUPPORTED_FORMATS:
        raise ImageValidationError(
            f"Unsupported image format: {ext}. "
            f"Supported formats: {', '.join(SUPPORTED_FORMATS)}"
        )
    
    logger.debug(f"Image validation passed: {image_path} ({file_size_mb:.2f}MB)")
    return True


def image_to_base64(image_path: str) -> str:
    """
    Convert image file to base64 string for transmission.
    
    Args:
        image_path: Path to image file
        
    Returns:
        Base64-encoded image string
        
    Raises:
        ImageValidationError: If file validation fails
        ImageProcessingError: If encoding fails
    """
    try:
        validate_image_file(image_path)
        
        with open(image_path, "rb") as f:
            image_data = f.read()
        
        base64_str = base64.b64encode(image_data).decode("utf-8")
        logger.debug(f"Image encoded to base64: {len(base64_str)} characters")
        return base64_str
        
    except ImageValidationError:
        raise
    except Exception as e:
        raise ImageProcessingError(f"Failed to encode image to base64: {str(e)}")


def get_image_dimensions(image_path: str) -> Tuple[int, int]:
    """
    Get image dimensions (width, height).
    
    Uses PIL Image if available, otherwise returns (0, 0) as placeholder.
    
    Args:
        image_path: Path to image file
        
    Returns:
        Tuple of (width, height) in pixels
        
    Raises:
        ImageValidationError: If file validation fails
        ImageProcessingError: If dimension detection fails
    """
    try:
        validate_image_file(image_path)
        
        try:
            from PIL import Image
            img = Image.open(image_path)
            width, height = img.size
            logger.debug(f"Image dimensions: {width}x{height}")
            return (width, height)
        except ImportError:
            logger.warning(
                "PIL not installed. Image dimensions unavailable. "
                "Install with: pip install Pillow"
            )
            return (0, 0)
        except Exception as e:
            raise ImageProcessingError(f"Failed to read image dimensions: {str(e)}")
            
    except ImageValidationError:
        raise


def create_image_content_block(
    image_path: str,
    image_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Create an image content block for OpenAI format multimodal message.
    
    Format:
    {
        "type": "image_url",
        "image_url": {
            "url": "data:image/jpeg;base64,<base64_string>",
            "detail": "auto"
        }
    }
    
    Args:
        image_path: Path to local image file
        image_url: Optional pre-formatted image URL (for testing)
        
    Returns:
        Content block dict for image_url
        
    Raises:
        ImageValidationError: If file validation fails
        ImageProcessingError: If encoding fails
    """
    if image_url:
        # Use provided URL (for testing or remote images)
        url = image_url
    else:
        # Encode local file as data URL
        base64_str = image_to_base64(image_path)
        mime_type = get_mime_type(image_path)
        url = f"data:{mime_type};base64,{base64_str}"
    
    return {
        "type": "image_url",
        "image_url": {
            "url": url,
            "detail": "auto"
        }
    }


def create_text_content_block(text: str) -> Dict[str, Any]:
    """
    Create a text content block for OpenAI format multimodal message.
    
    Format:
    {
        "type": "text",
        "text": "What is in this image?"
    }
    
    Args:
        text: Text content
        
    Returns:
        Content block dict for text
    """
    return {
        "type": "text",
        "text": text
    }


def build_multimodal_message(
    text: str,
    image_path: str,
    image_url: Optional[str] = None
) -> Dict[str, Any]:
    """
    Build a multimodal message with text and image in OpenAI format.
    
    The message content is an array of content blocks:
    [
        {"type": "text", "text": "..."},
        {"type": "image_url", "image_url": {...}}
    ]
    
    Args:
        text: Question or instruction for the image
        image_path: Path to local image file
        image_url: Optional pre-formatted image URL (for testing)
        
    Returns:
        Message dict with content as array of blocks
        
    Raises:
        ImageValidationError: If file validation fails
        ImageProcessingError: If encoding fails
    """
    content_blocks = [
        create_text_content_block(text),
        create_image_content_block(image_path, image_url)
    ]
    
    return {
        "role": "user",
        "content": content_blocks
    }


def get_image_metadata(image_path: str) -> Dict[str, Any]:
    """
    Get comprehensive metadata about an image file.
    
    Returns:
        Dict containing:
        - path: Absolute path
        - filename: Filename only
        - size_bytes: File size in bytes
        - size_mb: File size in MB
        - format: File extension
        - mime_type: MIME type
        - width: Image width in pixels (or 0 if unknown)
        - height: Image height in pixels (or 0 if unknown)
        
    Raises:
        ImageValidationError: If file validation fails
    """
    try:
        validate_image_file(image_path)
        path = Path(image_path)
        
        file_size_bytes = path.stat().st_size
        file_size_mb = file_size_bytes / (1024 * 1024)
        
        width, height = get_image_dimensions(image_path)
        
        return {
            "path": str(path.absolute()),
            "filename": path.name,
            "size_bytes": file_size_bytes,
            "size_mb": f"{file_size_mb:.2f}",
            "format": path.suffix.lower(),
            "mime_type": get_mime_type(image_path),
            "width": width,
            "height": height,
        }
    except ImageValidationError:
        raise


def display_image_metadata(image_path: str) -> str:
    """
    Format image metadata as a human-readable string.
    
    Args:
        image_path: Path to image file
        
    Returns:
        Formatted metadata string
        
    Raises:
        ImageValidationError: If file validation fails
    """
    metadata = get_image_metadata(image_path)
    
    lines = [
        f"Image: {metadata['filename']}",
        f"  Path: {metadata['path']}",
        f"  Size: {metadata['size_mb']}MB ({metadata['size_bytes']} bytes)",
        f"  Format: {metadata['format']} ({metadata['mime_type']})",
    ]
    
    if metadata['width'] > 0:
        lines.append(f"  Dimensions: {metadata['width']}x{metadata['height']} pixels")
    
    return "\n".join(lines)
