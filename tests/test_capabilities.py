"""
Unit tests for model capability management system.
"""

import pytest
from server.capabilities import (
    UnsupportedCapabilityError,
    load_capabilities,
    has_multimodal_content,
    count_images,
    get_image_formats,
    check_request_capability,
    validate_model_capabilities,
    get_capability_summary,
)


class TestUnsupportedCapabilityError:
    """Test UnsupportedCapabilityError exception"""
    
    def test_error_message(self):
        err = UnsupportedCapabilityError("multimodal", "phi-2b")
        assert "phi-2b" in str(err)
        assert "multimodal" in str(err)
    
    def test_error_with_reason(self):
        err = UnsupportedCapabilityError("multimodal", "phi-2b", "text-only model")
        assert "text-only model" in str(err)
    
    def test_to_openai_error(self):
        err = UnsupportedCapabilityError("tool_calling", "phi-2b")
        openai_err = err.to_openai_error()
        
        assert openai_err["error"]["type"] == "invalid_request_error"
        assert openai_err["error"]["code"] == "unsupported_capability"
        assert openai_err["error"]["capability"] == "tool_calling"


class TestHasMultimodalContent:
    """Test multimodal content detection"""
    
    def test_text_only_string(self):
        messages = [{"role": "user", "content": "Hello"}]
        assert not has_multimodal_content(messages)
    
    def test_text_only_array(self):
        messages = [{
            "role": "user",
            "content": [{"type": "text", "text": "Hello"}]
        }]
        assert not has_multimodal_content(messages)
    
    def test_with_image(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "What's this?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        }]
        assert has_multimodal_content(messages)
    
    def test_multiple_messages(self):
        messages = [
            {"role": "user", "content": "Text"},
            {
                "role": "assistant",
                "content": [
                    {"type": "text", "text": "Response"},
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}
                ]
            }
        ]
        assert has_multimodal_content(messages)


class TestCountImages:
    """Test image counting"""
    
    def test_no_images(self):
        messages = [{"role": "user", "content": "Hello"}]
        assert count_images(messages) == 0
    
    def test_single_image(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "What's this?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        }]
        assert count_images(messages) == 1
    
    def test_multiple_images(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "Compare"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,aaa"}},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,bbb"}},
            ]
        }]
        assert count_images(messages) == 2
    
    def test_across_multiple_messages(self):
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
                ]
            },
            {
                "role": "assistant",
                "content": "Here's what I see"
            },
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": {"url": "data:image/png;base64,..."}}
                ]
            }
        ]
        assert count_images(messages) == 2


class TestGetImageFormats:
    """Test image format detection"""
    
    def test_no_images(self):
        messages = [{"role": "user", "content": "Hello"}]
        assert get_image_formats(messages) == set()
    
    def test_single_format_data_url(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        }]
        assert get_image_formats(messages) == {"jpeg"}
    
    def test_multiple_formats_data_url(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,aaa"}},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64,bbb"}},
            ]
        }]
        assert get_image_formats(messages) == {"jpeg", "png"}
    
    def test_format_case_insensitive(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/JPEG;base64,..."}}
            ]
        }]
        assert get_image_formats(messages) == {"jpeg"}


class TestCheckRequestCapability:
    """Test request capability checking"""
    
    def test_text_only_supported(self):
        messages = [{"role": "user", "content": "Hello"}]
        capabilities = {"text": {"enabled": True}}
        
        supported, error = check_request_capability(messages, None, capabilities)
        assert supported
        assert error == ""
    
    def test_text_only_model_rejects_multimodal(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "What's this?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        }]
        capabilities = {
            "text": {"enabled": True},
            "multimodal": {"enabled": False}
        }
        
        supported, error = check_request_capability(messages, None, capabilities)
        assert not supported
        assert "multimodal" in error.lower()
    
    def test_multimodal_model_accepts_images(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "text", "text": "What's this?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        }]
        capabilities = {
            "text": {"enabled": True},
            "multimodal": {
                "enabled": True,
                "image_formats": ["jpeg", "png"],
                "max_images_per_request": 1
            }
        }
        
        supported, error = check_request_capability(messages, None, capabilities)
        assert supported
        assert error == ""
    
    def test_image_count_exceeded(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,aaa"}},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,bbb"}},
            ]
        }]
        capabilities = {
            "multimodal": {
                "enabled": True,
                "max_images_per_request": 1,
                "image_formats": ["jpeg"]
            }
        }
        
        supported, error = check_request_capability(messages, None, capabilities)
        assert not supported
        assert "max" in error.lower()
        assert "2" in error
    
    def test_unsupported_format(self):
        messages = [{
            "role": "user",
            "content": [
                {"type": "image_url", "image_url": {"url": "data:image/tiff;base64,..."}}
            ]
        }]
        capabilities = {
            "multimodal": {
                "enabled": True,
                "image_formats": ["jpeg", "png"],
                "max_images_per_request": 1
            }
        }
        
        supported, error = check_request_capability(messages, None, capabilities)
        assert not supported
        assert "tiff" in error.lower()
    
    def test_tool_calling_supported(self):
        messages = [{"role": "user", "content": "Call a function"}]
        tools = [{"type": "function", "function": {"name": "test"}}]
        capabilities = {
            "text": {"enabled": True},
            "tool_calling": {"enabled": True}
        }
        
        supported, error = check_request_capability(messages, tools, capabilities)
        assert supported
        assert error == ""
    
    def test_tool_calling_not_supported(self):
        messages = [{"role": "user", "content": "Call a function"}]
        tools = [{"type": "function", "function": {"name": "test"}}]
        capabilities = {
            "text": {"enabled": True},
            "tool_calling": {"enabled": False}
        }
        
        supported, error = check_request_capability(messages, tools, capabilities)
        assert not supported
        assert "tool" in error.lower()


class TestValidateModelCapabilities:
    """Test capability validation"""
    
    def test_valid_config(self):
        config = {
            "capabilities": {
                "text": {"enabled": True},
                "multimodal": {
                    "enabled": True,
                    "max_image_size_mb": 20,
                    "max_images_per_request": 1
                }
            }
        }
        
        result = validate_model_capabilities(config)
        assert "multimodal" in result
    
    def test_invalid_max_size(self):
        config = {
            "capabilities": {
                "multimodal": {
                    "enabled": True,
                    "max_image_size_mb": -1
                }
            }
        }
        
        with pytest.raises(ValueError):
            validate_model_capabilities(config)
    
    def test_invalid_max_images(self):
        config = {
            "capabilities": {
                "multimodal": {
                    "enabled": True,
                    "max_images_per_request": 0
                }
            }
        }
        
        with pytest.raises(ValueError):
            validate_model_capabilities(config)
    
    def test_invalid_formats_type(self):
        config = {
            "capabilities": {
                "multimodal": {
                    "image_formats": "jpeg,png"  # Should be list
                }
            }
        }
        
        with pytest.raises(ValueError):
            validate_model_capabilities(config)


class TestGetCapabilitySummary:
    """Test capability summary generation"""
    
    def test_text_only(self):
        capabilities = {"text": {"enabled": True}}
        summary = get_capability_summary(capabilities)
        assert "Text" in summary
    
    def test_text_and_tools(self):
        capabilities = {
            "text": {"enabled": True},
            "tool_calling": {"enabled": True}
        }
        summary = get_capability_summary(capabilities)
        assert "Text" in summary
        assert "Tool" in summary
    
    def test_multimodal_vision(self):
        capabilities = {
            "text": {"enabled": True},
            "multimodal": {"enabled": True, "type": "vision"}
        }
        summary = get_capability_summary(capabilities)
        assert "Multimodal" in summary
        assert "vision" in summary
    
    def test_all_enabled(self):
        capabilities = {
            "text": {"enabled": True},
            "tool_calling": {"enabled": True},
            "multimodal": {"enabled": True, "type": "vision"}
        }
        summary = get_capability_summary(capabilities)
        assert "Text" in summary
        assert "Tool" in summary
        assert "Multimodal" in summary
    
    def test_none_enabled(self):
        capabilities = {}
        summary = get_capability_summary(capabilities)
        assert "No capabilities" in summary
