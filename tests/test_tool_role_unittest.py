"""Tests for OpenAI Tool Role support - unittest version."""

import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, '/workspace/trtllm/server')

from openai_server import Message, ChatCompletionRequest
from pydantic import ValidationError


class TestToolRoleValidation(unittest.TestCase):
    """Test Message model validation with tool role."""

    def test_valid_tool_message(self):
        """Tool message with all required fields."""
        msg = Message(
            role="tool",
            tool_call_id="call_abc123def456",
            content="Result of tool execution"
        )
        self.assertEqual(msg.role, "tool")
        self.assertEqual(msg.tool_call_id, "call_abc123def456")
        self.assertEqual(msg.content, "Result of tool execution")

    def test_tool_message_missing_call_id(self):
        """Tool message without tool_call_id should fail."""
        with self.assertRaises(ValidationError) as ctx:
            Message(role="tool", content="Result")
        self.assertIn("tool_call_id", str(ctx.exception))

    def test_tool_message_missing_content(self):
        """Tool message without content should fail."""
        with self.assertRaises(ValidationError) as ctx:
            Message(role="tool", tool_call_id="call_123")
        self.assertIn("content", str(ctx.exception))

    def test_tool_message_with_none_content(self):
        """Tool message with None content should fail."""
        with self.assertRaises(ValidationError) as ctx:
            Message(role="tool", tool_call_id="call_123", content=None)
        self.assertIn("content", str(ctx.exception))

    def test_valid_user_message(self):
        """User message with content."""
        msg = Message(role="user", content="Hello, assistant")
        self.assertEqual(msg.role, "user")
        self.assertEqual(msg.content, "Hello, assistant")
        self.assertIsNone(msg.tool_call_id)

    def test_user_message_missing_content(self):
        """User message without content should fail."""
        with self.assertRaises(ValidationError) as ctx:
            Message(role="user", content=None)
        self.assertIn("content is required", str(ctx.exception))

    def test_valid_assistant_message(self):
        """Assistant message with content."""
        msg = Message(role="assistant", content="Hello, user")
        self.assertEqual(msg.role, "assistant")
        self.assertEqual(msg.content, "Hello, user")
        self.assertIsNone(msg.tool_call_id)

    def test_assistant_message_missing_content(self):
        """Assistant message without content should fail."""
        with self.assertRaises(ValidationError) as ctx:
            Message(role="assistant", content=None)
        self.assertIn("content is required", str(ctx.exception))

    def test_invalid_role(self):
        """Message with invalid role should fail."""
        with self.assertRaises(ValidationError):
            Message(role="invalid", content="Test")

    def test_role_case_sensitivity(self):
        """Role must match exactly (case-sensitive)."""
        with self.assertRaises(ValidationError):
            Message(role="Tool", content="Test")  # Capital T
        
        with self.assertRaises(ValidationError):
            Message(role="TOOL", content="Test")  # All caps


class TestToolMessageStructures(unittest.TestCase):
    """Test various tool message structures."""

    def test_tool_message_with_special_characters(self):
        """Tool message with special characters in content."""
        msg = Message(
            role="tool",
            tool_call_id="call_123",
            content="Result with <tags> and special chars: @#$%^&*()"
        )
        self.assertIn("<tags>", msg.content)
        self.assertIn("@#$%^&*()", msg.content)

    def test_tool_message_with_json_content(self):
        """Tool message containing JSON result."""
        json_result = '{"status": "success", "data": [1, 2, 3]}'
        msg = Message(
            role="tool",
            tool_call_id="call_xyz",
            content=json_result
        )
        self.assertEqual(json_result, msg.content)

    def test_tool_message_with_multiline_content(self):
        """Tool message with multiline content."""
        content = "Line 1\nLine 2\nLine 3"
        msg = Message(
            role="tool",
            tool_call_id="call_multi",
            content=content
        )
        self.assertIn("\n", msg.content)
        self.assertIn("Line 2", msg.content)

    def test_tool_message_with_empty_content(self):
        """Tool message with empty string content is valid."""
        msg = Message(
            role="tool",
            tool_call_id="call_empty",
            content=""
        )
        self.assertEqual(msg.content, "")

    def test_various_call_id_formats(self):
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
            self.assertEqual(msg.tool_call_id, call_id)


class TestConversationScenarios(unittest.TestCase):
    """Test realistic conversation scenarios with tool messages."""

    def test_single_turn_with_tool_message(self):
        """Single turn with tool message after assistant."""
        messages = [
            Message(role="user", content="Get the weather"),
            Message(role="assistant", content="I'll check the weather"),
            Message(role="tool", tool_call_id="call_1", content="Sunny, 25°C")
        ]
        self.assertEqual(len(messages), 3)
        self.assertEqual(messages[2].role, "tool")

    def test_multi_turn_tool_conversation(self):
        """Multi-turn conversation with multiple tool messages."""
        messages = [
            Message(role="user", content="Get weather for SF and NYC"),
            Message(role="tool", tool_call_id="call_1", content="SF: Sunny"),
            Message(role="tool", tool_call_id="call_2", content="NYC: Rainy"),
            Message(role="assistant", content="Here's the weather comparison..."),
        ]
        self.assertEqual(len(messages), 4)
        tool_messages = [m for m in messages if m.role == "tool"]
        self.assertEqual(len(tool_messages), 2)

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
        self.assertNotEqual(msg1.tool_call_id, msg2.tool_call_id)

    def test_serialize_tool_message(self):
        """Tool message serialization."""
        msg = Message(
            role="tool",
            tool_call_id="call_123",
            content="Result"
        )
        data = msg.model_dump()
        self.assertEqual(data["role"], "tool")
        self.assertEqual(data["tool_call_id"], "call_123")
        self.assertEqual(data["content"], "Result")

    def test_deserialize_tool_message(self):
        """Tool message deserialization."""
        data = {
            "role": "tool",
            "tool_call_id": "call_abc",
            "content": "Tool result"
        }
        msg = Message(**data)
        self.assertEqual(msg.role, "tool")
        self.assertEqual(msg.tool_call_id, "call_abc")
        self.assertEqual(msg.content, "Tool result")


class TestBackwardCompatibility(unittest.TestCase):
    """Ensure existing message types still work."""

    def test_user_message_still_works(self):
        """User messages work as before."""
        msg = Message(role="user", content="Hello")
        data = msg.model_dump()
        self.assertEqual(data["role"], "user")
        self.assertEqual(data["content"], "Hello")
        self.assertIsNone(data["tool_call_id"])

    def test_assistant_message_still_works(self):
        """Assistant messages work as before."""
        msg = Message(role="assistant", content="Hi there")
        data = msg.model_dump()
        self.assertEqual(data["role"], "assistant")
        self.assertEqual(data["content"], "Hi there")
        self.assertIsNone(data["tool_call_id"])

    def test_message_dict_conversion(self):
        """Message model converts correctly to/from dict."""
        original = {
            "role": "user",
            "content": "Test message"
        }
        msg = Message(**original)
        dumped = msg.model_dump()
        self.assertEqual(dumped["role"], "user")
        self.assertEqual(dumped["content"], "Test message")


class TestEdgeCases(unittest.TestCase):
    """Test edge cases and boundary conditions."""

    def test_very_long_content(self):
        """Tool message with very long content."""
        content = "x" * 10000
        msg = Message(
            role="tool",
            tool_call_id="call_long",
            content=content
        )
        self.assertEqual(len(msg.content), 10000)

    def test_unicode_content(self):
        """Tool message with unicode characters."""
        msg = Message(
            role="tool",
            tool_call_id="call_unicode",
            content="日本語テキスト 🎉 Ñoño"
        )
        self.assertIn("日本語", msg.content)
        self.assertIn("🎉", msg.content)
        self.assertIn("Ñoño", msg.content)

    def test_whitespace_content(self):
        """Tool message with whitespace-only content."""
        msg = Message(
            role="tool",
            tool_call_id="call_ws",
            content="   \n\t  "
        )
        self.assertEqual(msg.content.strip(), "")


class TestChatCompletionRequestWithToolMessages(unittest.TestCase):
    """Test ChatCompletionRequest with tool messages."""

    def test_request_with_tool_message(self):
        """Create a ChatCompletionRequest with a tool message."""
        req = ChatCompletionRequest(
            model="gpt-4",
            messages=[
                Message(role="user", content="Get the weather"),
                Message(role="tool", tool_call_id="call_1", content="Sunny")
            ]
        )
        self.assertEqual(len(req.messages), 2)
        self.assertEqual(req.messages[1].role, "tool")

    def test_request_serialization_with_tool_messages(self):
        """Serialize a request containing tool messages."""
        req = ChatCompletionRequest(
            model="gpt-4",
            messages=[
                Message(role="user", content="Hello"),
                Message(role="assistant", content="Hi there"),
                Message(role="tool", tool_call_id="call_1", content="Tool result"),
            ]
        )
        messages_data = [m.model_dump() for m in req.messages]
        self.assertEqual(len(messages_data), 3)
        self.assertEqual(messages_data[2]["role"], "tool")
        self.assertEqual(messages_data[2]["tool_call_id"], "call_1")


if __name__ == "__main__":
    unittest.main(verbosity=2)
