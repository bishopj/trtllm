"""
test_cli_tool_support.py

Tests for CLI tool role message support.
Verifies that the CLI client properly handles tool role messages,
tool_call_id fields, and tool_result commands.
"""

import unittest
from pathlib import Path
import sys

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "clients" / "cli"))

from commands import Command, SlashCommandParser
from conversation import Conversation


class TestToolRoleCommands(unittest.TestCase):
    """Test tool_result command parsing."""

    def setUp(self):
        self.parser = SlashCommandParser()

    def test_tool_result_command_basic(self):
        """Parse tool_result command with call_id and content."""
        cmd = self.parser.parse("//tool_result call_123 tool executed successfully")
        self.assertIsInstance(cmd, Command)
        self.assertEqual(cmd.action, "tool_result")
        self.assertEqual(cmd.argument, "call_123")
        self.assertEqual(cmd.extra["content"], "tool executed successfully")

    def test_tool_result_command_empty_content(self):
        """Parse tool_result command with only call_id."""
        cmd = self.parser.parse("//tool_result call_456")
        self.assertIsInstance(cmd, Command)
        self.assertEqual(cmd.action, "tool_result")
        self.assertEqual(cmd.argument, "call_456")
        self.assertEqual(cmd.extra["content"], "")

    def test_tool_result_command_multiword_content(self):
        """Parse tool_result command with multi-word content."""
        cmd = self.parser.parse("//tool_result abc_123 The weather in SF is 72 degrees and sunny")
        self.assertIsInstance(cmd, Command)
        self.assertEqual(cmd.action, "tool_result")
        self.assertEqual(cmd.argument, "abc_123")
        self.assertEqual(cmd.extra["content"], "The weather in SF is 72 degrees and sunny")


class TestConversationToolSupport(unittest.TestCase):
    """Test conversation management for tool role messages."""

    def setUp(self):
        self.conv = Conversation(system_prompt="You are a helpful assistant.")

    def test_add_tool_result(self):
        """Add a tool result message to conversation."""
        self.conv.add_tool_result("call_1", "Result from tool")
        messages = self.conv.get_messages()
        
        # Should have system message + tool message
        self.assertEqual(len(messages), 2)
        
        tool_msg = messages[1]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertEqual(tool_msg["tool_call_id"], "call_1")
        self.assertEqual(tool_msg["content"], "Result from tool")

    def test_mixed_message_types(self):
        """Add user, assistant, and tool messages to conversation."""
        self.conv.add_user("What's the weather?")
        self.conv.add_assistant("I'll check the weather for you.")
        self.conv.add_tool_result("call_123", "Weather in SF: 72F, sunny")
        self.conv.add_assistant("The weather in San Francisco is 72 degrees and sunny.")
        
        messages = self.conv.get_messages()
        
        # System + 4 messages
        self.assertEqual(len(messages), 5)
        
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[1]["role"], "user")
        self.assertEqual(messages[2]["role"], "assistant")
        self.assertEqual(messages[3]["role"], "tool")
        self.assertEqual(messages[4]["role"], "assistant")

    def test_tool_message_structure(self):
        """Verify tool message has correct structure."""
        self.conv.add_tool_result("call_xyz", "Tool execution result")
        messages = self.conv.get_messages()
        
        tool_msg = messages[1]
        self.assertIn("role", tool_msg)
        self.assertIn("tool_call_id", tool_msg)
        self.assertIn("content", tool_msg)
        self.assertNotIn("thinking", tool_msg)  # Tool messages don't have thinking field

    def test_tool_message_without_system_prompt(self):
        """Add tool message to conversation without system prompt."""
        conv = Conversation()  # No system prompt
        conv.add_user("Question")
        conv.add_tool_result("call_1", "Result")
        
        messages = conv.get_messages()
        self.assertEqual(len(messages), 2)
        self.assertEqual(messages[0]["role"], "user")
        self.assertEqual(messages[1]["role"], "tool")


class TestClientMessagePayloadConstruction(unittest.TestCase):
    """Test that the client properly constructs payloads with tool messages."""

    def test_tool_message_payload_includes_tool_call_id(self):
        """Tool messages in payload must include tool_call_id."""
        # Simulate what client.chat() does
        messages = [
            {"role": "user", "content": "Hello"},
            {"role": "assistant", "content": "Hi there"},
            {"role": "tool", "tool_call_id": "call_123", "content": "Tool result"},
        ]
        
        payload_messages = []
        for msg in messages:
            payload_msg = {
                "role": msg["role"],
                "content": msg.get("content", ""),
            }
            
            # For tool role messages, include tool_call_id
            if msg["role"] == "tool" and msg.get("tool_call_id"):
                payload_msg["tool_call_id"] = msg["tool_call_id"]
            
            payload_messages.append(payload_msg)
        
        # Verify tool message is properly formatted
        tool_msg = payload_messages[2]
        self.assertEqual(tool_msg["role"], "tool")
        self.assertEqual(tool_msg["tool_call_id"], "call_123")
        self.assertEqual(tool_msg["content"], "Tool result")

    def test_thinking_field_excluded_from_payload(self):
        """Thinking field must be excluded from payload."""
        messages = [
            {
                "role": "assistant",
                "content": "Here's my answer",
                "thinking": "Let me think about this..."
            }
        ]
        
        payload_messages = []
        for msg in messages:
            payload_msg = {
                "role": msg["role"],
                "content": msg.get("content", ""),
            }
            
            if msg["role"] == "tool" and msg.get("tool_call_id"):
                payload_msg["tool_call_id"] = msg["tool_call_id"]
            
            payload_messages.append(payload_msg)
        
        # Verify thinking is not in payload
        payload_msg = payload_messages[0]
        self.assertNotIn("thinking", payload_msg)
        self.assertIn("role", payload_msg)
        self.assertIn("content", payload_msg)

    def test_user_assistant_messages_exclude_tool_call_id(self):
        """User and assistant messages must not include tool_call_id."""
        messages = [
            {"role": "user", "content": "Question"},
            {"role": "assistant", "content": "Answer"},
        ]
        
        payload_messages = []
        for msg in messages:
            payload_msg = {
                "role": msg["role"],
                "content": msg.get("content", ""),
            }
            
            if msg["role"] == "tool" and msg.get("tool_call_id"):
                payload_msg["tool_call_id"] = msg["tool_call_id"]
            
            payload_messages.append(payload_msg)
        
        # Verify no tool_call_id in user/assistant messages
        for msg in payload_messages:
            if msg["role"] in ("user", "assistant"):
                self.assertNotIn("tool_call_id", msg)


class TestConversationClear(unittest.TestCase):
    """Test conversation state management."""

    def test_clear_preserves_system_prompt(self):
        """Clearing conversation should preserve system prompt."""
        conv = Conversation(system_prompt="You are helpful.")
        conv.add_user("Question")
        conv.add_tool_result("call_1", "Result")
        
        self.assertEqual(len(conv.get_messages()), 3)
        
        conv.clear()
        messages = conv.get_messages()
        
        # Should only have system prompt
        self.assertEqual(len(messages), 1)
        self.assertEqual(messages[0]["role"], "system")
        self.assertEqual(messages[0]["content"], "You are helpful.")

    def test_multiple_tool_results_in_sequence(self):
        """Add multiple tool results in sequence."""
        conv = Conversation()
        conv.add_tool_result("call_1", "First result")
        conv.add_tool_result("call_2", "Second result")
        conv.add_tool_result("call_3", "Third result")
        
        messages = conv.get_messages()
        self.assertEqual(len(messages), 3)
        
        for i, msg in enumerate(messages):
            self.assertEqual(msg["role"], "tool")
            self.assertEqual(msg["tool_call_id"], f"call_{i+1}")


if __name__ == "__main__":
    unittest.main()
