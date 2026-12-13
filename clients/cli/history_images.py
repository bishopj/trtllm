"""
history_images.py

Pure functions that decide how images are represented in conversation history.
No printing, input or terminal use, so a web client can reuse them unchanged.

Only the current turn carries real image data. Earlier turns are stored in the
form chosen by image_block_for_storage(); change that one function to store
something else (for example a file reference or the full image).
"""

from pathlib import Path
from typing import Any, Dict, List

from image_utils import create_image_content_block

IMAGE_PLACEHOLDER = "[image: {name}]"


def make_image_block(image_path: str) -> Dict[str, Any]:
    """Full image block for sending now; 'name' is client-only metadata."""
    block = create_image_content_block(image_path)
    block["name"] = Path(image_path).name
    return block


def image_block_for_storage(block: Dict[str, Any], keep_full: bool) -> Dict[str, Any]:
    """
    Decide what is kept in history for an image block from a past turn.

    keep_full=False: a text placeholder naming the image.
    keep_full=True: the block unchanged (full image data).
    """
    if keep_full:
        return block
    name = block.get("name") or "image"
    return {"type": "text", "text": IMAGE_PLACEHOLDER.format(name=name)}


def compact_message_images(message: Dict[str, Any], keep_full: bool) -> Dict[str, Any]:
    """Return the message with its image blocks converted for storage."""
    content = message.get("content")
    if not isinstance(content, list):
        return message
    if not any(isinstance(b, dict) and b.get("type") == "image_url" for b in content):
        return message
    new_content = [
        image_block_for_storage(b, keep_full)
        if isinstance(b, dict) and b.get("type") == "image_url" else b
        for b in content
    ]
    return {**message, "content": new_content}


def compact_history_images(messages: List[Dict[str, Any]], keep_full: bool) -> None:
    """Convert image blocks in all given messages for storage, in place."""
    for i, message in enumerate(messages):
        messages[i] = compact_message_images(message, keep_full)


def strip_client_metadata(content: Any) -> Any:
    """Remove client-only keys (such as 'name') from blocks before sending."""
    if not isinstance(content, list):
        return content
    return [
        {k: v for k, v in b.items() if k != "name"}
        if isinstance(b, dict) and b.get("type") == "image_url" else b
        for b in content
    ]
