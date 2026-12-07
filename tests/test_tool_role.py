"""Tests for OpenAI Tool Role support."""

import pytest
from pydantic import ValidationError

from server.openai_server import Message


class TestToolRoleValidation:
    """Test Message model validation with tool role."""

    def test_valid_tool_message(self):
        """Tool message with all required fields."""
        msg = Message(
            role="tool",
            tool_call_id="call_abc123def456",
            content="Result of tool execution"
        )
        assert msg.role == "tool"
        assert msg.tool_call_id == "call_abc123def456"
        assert msg.content == "Result of tool execution"

    def test_tool_message_missing_call_id(self):
        """Tool message without tool_call_id should fail."""
        with pytest.raises(ValidationError) as exc_info:
            Message(role="tool", content="Result")
        assert "tool_call_id is required" in str(exc_info.value)

    def test_tool_message_missing_content(self):
        """Tool message without content should fail."""
        with pytest.raises(ValidationError) as exc_info:
            Message(role="tool", tool_call_id="call_123")
        assert "content is required" in str(exc_info.value)

    def test_tool_message_with_none_content(self):
        """Tool message with None content should fail."""
        with pytest.raises(ValidationError) as exc_info:
            Message(
                role="tool",
                tool_call_id="call_123",
                content=None
            )
        assert "content is required" in str(exc_info.value)

    def test_valid_user_message(self):
        """User message with content."""
        msg = Message(role="user", content="Hello, assistant")
        assert msg.role == "user"
        assert msg.content == "Hello, assistant"
        assert msg.tool_call_id is None

    def test_user_message_missing_content(self):
        """User message without content should fail."""
        with pytest.raises(ValidationError) as exc_info:
            Message(role="user", content=None)
        assert "content is required" in str(exc_info.value)

    def test_valid_assistant_message(self):
        """Assistant message with content."""
        msg = Message(role="assistant", content="Hello, user")
        assert msg.role == "assistant"
        assert msg.content == "Hello, user"
        assert msg.tool_call_id is None

    def test_assistant_message_missing_content(self):
        """Assistant message without content should fail."""
        with pytest.raises(ValidationError) as exc_info:
            Message(role="assistant", content=None)
        assert "content is required" in str(exc_info.value)

    def test_invalid_role(self):
        """Message with invalid role should fail."""
        with pytest.raises(ValidationError):
            Message(role="invalid", content="Test")


class TestToolMessageStructures:
    """Test various tool message structures."""

    def test_tool_message_with_special_characters(self):
        """Tool message with special characters in content."""
        msg = Message(
            role="tool",
            tool_call_id="call_123",
            content="Result with <tags> and special chars: @#$%^&*()"
        )
        assert "<tags>" in msg.content

    def test_tool_message_with_json_content(self):
        """Tool message containing JSON result."""
        json_result = '{"status": "success", "data": [1, 2, 3]}'
        msg = Message(
            role="tool",
            tool_call_id="call_xyz",
            content=json_result
        )
        assert json_result == msg.content

    def test_tool_message_with_multiline_content(self):
        """Tool message with multiline content."""
        content = "Line 1\nLine 2\nLine 3"
        msg = Message(
            role="tool",
            tool_call_id="call_multi",
            content=content
        )
        assert "\n" in msg.content
        assert "Line 2" in msg.content

    def test_tool_message_with_empty_content(self):
        """Tool message with empty string content is valid."""
        msg = Message(
            role="tool",
            tool_call_id="call_empty",
            content=""
        )
        assert msg.content == ""

    def test_tool_call_id_formats(self):
        """Test various tool_call_id formats."""
        formats = [
            "call_123",
            "call_abc123def456",
            "call_very_long_id_12345678901234567890",
            "some_id",
            "1234567890",
        ]
        for call_id in formats:
            msg = Message(
                role="tool",
                tool_call_id=call_id,
                content="Test"
            )
            assert msg.tool_call_id == call_id


class TestConversationScenarios:
    """Test realistic conversation scenarios with tool messages."""

    def test_single_turn_with_tool_message(self):
        """Single turn with tool message after assistant."""
        messages = [
            Message(role="user", content="Get the weather"),
            Message(role="assistant", content="I'll check the weather"),
            Message(role="tool", tool_call_id="call_1", content="Sunny, 25°C")
        ]
        assert len(messages) == 3
        assert messages[2].role == "tool"

    def test_multi_turn_tool_conversation(self):
        """Multi-turn conversation with multiple tool messages."""
        messages = [
            Message(role="user", content="Get weather for SF and NYC"),
            Message(role="tool", tool_call_id="call_1", content="SF: Sunny"),
            Message(role="tool", tool_call_id="call_2", content="NYC: Rainy"),
            Message(role="assistant", content="Here's the weather comparison..."),
        ]
        assert len(messages) == 4
        tool_messages = [m for m in messages if m.role == "tool"]
        assert len(tool_messages) == 2

    def test_tool_message_with_different_call_ids(self):
        """Tool messages from different function calls."""
        msg1 = Message(
            role="tool",
            tool_call_id="call_weather_123",
            content="Sunny, 25°C"
        )
        msg2 = Message(
            role="tool",
            tool_call_id="call_location_456",
            content="San Francisco, CA"
        )
        assert msg1.tool_call_id != msg2.tool_call_id

    def test_serialize_tool_message(self):
        """Tool message serialization."""
        msg = Message(
            role="tool",
            tool_call_id="call_123",
            content="Result"
        )
        data = msg.model_dump()
        assert data["role"] == "tool"
        assert data["tool_call_id"] == "call_123"
        assert data["content"] == "Result"

    def test_deserialize_tool_message(self):
        """Tool message deserialization."""
        data = {
            "role": "tool",
            "tool_call_id": "call_abc",
            "content": "Tool result"
        }
        msg = Message(**data)
        assert msg.role == "tool"
        assert msg.tool_call_id == "call_abc"
        assert msg.content == "Tool result"


class TestBackwardCompatibility:
    """Ensure existing message types still work."""

    def test_user_message_still_works(self):
        """User messages work as before."""
        msg = Message(role="user", content="Hello")
        assert msg.model_dump() == {
            "role": "user",
            "content": "Hello",
            "tool_call_id": None
        }

    def test_assistant_message_still_works(self):
        """Assistant messages work as before."""
        msg = Message(role="assistant", content="Hi there")
        assert msg.model_dump() == {
            "role": "assistant",
            "content": "Hi there",
            "tool_call_id": None
        }

    def test_message_dict_conversion(self):
        """Message model converts correctly to/from dict."""
        original = {
            "role": "user",
            "content": "Test message"
        }
        msg = Message(**original)
        dumped = msg.model_dump()
        assert dumped["role"] == "user"
        assert dumped["content"] == "Test message"


class TestEdgeCases:
    """Test edge cases and boundary conditions."""

    def test_very_long_content(self):
        """Tool message with very long content."""
        content = "x" * 10000
        msg = Message(
            role="tool",
            tool_call_id="call_long",
            content=content
        )
        assert len(msg.content) == 10000

    def test_unicode_content(self):
        """Tool message with unicode characters."""
        msg = Message(
            role="tool",
            tool_call_id="call_unicode",
            content="日本語テキスト 🎉 Ñoño"
        )
        assert "日本語" in msg.content
        assert "🎉" in msg.content

    def test_whitespace_content(self):
        """Tool message with whitespace-only content."""
        msg = Message(
            role="tool",
            tool_call_id="call_ws",
            content="   \n\t  "
        )
        assert msg.content.strip() == ""

    def test_exact_role_match(self):
        """Role must match exactly (case-sensitive)."""
        with pytest.raises(ValidationError):
            Message(role="Tool", content="Test")  # Capital T
        
        with pytest.raises(ValidationError):
            Message(role="TOOL", content="Test")  # All caps


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
