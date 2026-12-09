"""
Tests for server-side multimodal (image) message support.
Tests validation, extraction, and capability checking.
"""

import pytest
from openai_server import (
    validate_multimodal_content,
    extract_content_for_prompt,
    Message,
    ContentBlock,
    ImageUrl,
)
from capabilities import (
    has_multimodal_content,
    count_images,
    check_request_capability,
)


class TestMultimodalValidation:
    """Test validate_multimodal_content() function."""
    
    def test_valid_string_content_backward_compat(self):
        """String content should be valid (backward compatibility)."""
        is_valid, error = validate_multimodal_content("What is 2+2?")
        assert is_valid is True
        assert error is None
    
    def test_valid_text_content_block(self):
        """Single text content block should be valid."""
        content = [{"type": "text", "text": "What is this?"}]
        is_valid, error = validate_multimodal_content(content)
        assert is_valid is True
        assert error is None
    
    def test_valid_text_and_image_blocks(self):
        """Text + image content blocks should be valid."""
        content = [
            {"type": "text", "text": "What's in this?"},
            {
                "type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64,iVBORw0KGgo="}
            }
        ]
        is_valid, error = validate_multimodal_content(content)
        assert is_valid is True
        assert error is None


class TestContentExtraction:
    """Test extract_content_for_prompt() function."""
    
    def test_extract_string_content(self):
        """String content should extract as text with no images."""
        result = extract_content_for_prompt("What is 2+2?", {})
        assert result["text"] == "What is 2+2?"
        assert result["images"] == []
        assert result["has_images"] is False


class TestMultimodalCapabilityChecking:
    """Test multimodal capability checking."""
    
    def test_has_multimodal_content_text_only(self):
        """Text-only messages should not be detected as multimodal."""
        messages = [{"role": "user", "content": "What is 2+2?"}]
        assert has_multimodal_content(messages) is False


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
