"""
test_cli_image_command.py

Tests for CLI image command integration (Phase 3A Step 4).

Tests:
1. Command parsing for //image command
2. Image command validation and error handling
3. Image metadata extraction
4. Integration with conversation and client
"""

import unittest
from unittest.mock import Mock, patch, MagicMock
from pathlib import Path
import json
import sys
import os
import copy
import base64
import tempfile
from contextlib import redirect_stdout
from io import StringIO
from types import SimpleNamespace

# Add parent directory to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from commands import Command, SlashCommandParser
from image_utils import ImageValidationError, ImageProcessingError


class TestImageCommandParsing(unittest.TestCase):
    """Test //image command parsing."""
    
    def setUp(self):
        self.parser = SlashCommandParser()
    
    def test_image_command_with_question_and_path(self):
        """Parse //image command with question and image path."""
        result = self.parser.parse("//image What is this photo.jpg")
        
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "image")
        self.assertEqual(result.argument, "What is this")
        self.assertEqual(result.extra["path"], "photo.jpg")
    
    def test_image_command_with_multiword_question(self):
        """Parse //image with multi-word question."""
        result = self.parser.parse("//image Describe the contents of image.png")
        
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "image")
        self.assertEqual(result.argument, "Describe the contents of")
        self.assertEqual(result.extra["path"], "image.png")
    
    def test_image_command_with_path_only(self):
        """Parse //image with only image path (no question)."""
        result = self.parser.parse("//image photo.jpg")
        
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "image")
        self.assertEqual(result.argument, "")
        self.assertEqual(result.extra["path"], "photo.jpg")
    
    def test_image_command_with_full_path(self):
        """Parse //image with relative file path.
        
        Note: Last space-separated token is treated as path,
        so question ends before the path. When we do maxsplit=1
        on the command line first, then split remaining, the last
        token becomes the path.
        """
        result = self.parser.parse("//image Analyze this photo.jpg")
        
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "image")
        self.assertEqual(result.argument, "Analyze this")
        self.assertEqual(result.extra["path"], "photo.jpg")
    
    def test_image_command_with_quoted_path(self):
        """Parse //image with quoted path (spaces in name)."""
        # Note: Our parser splits on space, so quoted paths would need special handling
        # For now, this tests current behavior
        result = self.parser.parse("//image What is my image.jpg")
        
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "image")
        self.assertEqual(result.extra["path"], "image.jpg")

    def test_explicit_separator_parses_quoted_image_paths(self):
        result = self.parser.parse(
            """//image What's different? -- "./first  image.png" './second,image.jpg'"""
        )
        self.assertEqual(result.argument, "What's different?")
        self.assertEqual(result.extra["paths"], ["./first  image.png", "./second,image.jpg"])

    def test_explicit_separator_requires_valid_paths(self):
        self.assertEqual(self.parser.parse("//image -- one.png").argument, "")
        for text in ("//image compare --", '//image compare -- ""', '//image compare -- "unfinished'):
            with self.subTest(text=text), self.assertRaises(ValueError):
                self.parser.parse(text)
    
    def test_non_image_command_rejected(self):
        """Non-image slash commands still work."""
        result = self.parser.parse("//status")
        self.assertIsInstance(result, Command)
        self.assertEqual(result.action, "status")
    
    def test_non_command_input_literal(self):
        """Non-command input is literal."""
        from commands import LiteralInput
        result = self.parser.parse("Just a regular question")
        
        self.assertIsInstance(result, LiteralInput)
        self.assertEqual(result.text, "Just a regular question")


class TestImageCommandValidation(unittest.TestCase):
    """Test image command validation."""
    
    def setUp(self):
        self.test_image_dir = Path(__file__).parent.parent
    
    def test_validate_existing_image(self):
        """Validate existing test image."""
        from image_utils import validate_image_file
        
        # Use actual test image if it exists
        test_image = self.test_image_dir / "photo1.webp"
        if test_image.exists():
            # Should not raise
            validate_image_file(str(test_image))
    
    def test_validate_nonexistent_image(self):
        """Validate nonexistent image raises error."""
        from image_utils import validate_image_file
        
        with self.assertRaises(Exception):
            validate_image_file("/nonexistent/path/to/image.jpg")
    
    def test_validate_unsupported_format(self):
        """Validate unsupported image format raises error."""
        from image_utils import validate_image_file
        
        # Create a temporary file with unsupported extension
        import tempfile
        with tempfile.NamedTemporaryFile(suffix=".bmp", delete=False) as f:
            temp_path = f.name
        
        try:
            with self.assertRaises(ImageValidationError):
                validate_image_file(temp_path)
        finally:
            os.unlink(temp_path)


class TestImageMetadataExtraction(unittest.TestCase):
    """Test image metadata extraction."""
    
    def setUp(self):
        self.test_image_dir = Path(__file__).parent.parent
    
    def test_get_dimensions_webp(self):
        """Get dimensions from WebP image."""
        from image_utils import get_image_dimensions
        
        test_image = self.test_image_dir / "photo1.webp"
        if test_image.exists():
            width, height = get_image_dimensions(str(test_image))
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
    
    def test_get_dimensions_jpeg(self):
        """Get dimensions from JPEG image."""
        from image_utils import get_image_dimensions
        
        test_image = self.test_image_dir / "photo2.jpeg"
        if test_image.exists():
            width, height = get_image_dimensions(str(test_image))
            self.assertGreater(width, 0)
            self.assertGreater(height, 0)
    
    def test_get_dimensions_fallback(self):
        """Get dimensions fallback when PIL unavailable."""
        from image_utils import get_image_dimensions
        
        test_image = self.test_image_dir / "photo1.webp"
        if test_image.exists():
            # Even with fallback, should return tuple
            result = get_image_dimensions(str(test_image))
            self.assertIsInstance(result, tuple)
            self.assertEqual(len(result), 2)


class TestImageCommandIntegration(unittest.TestCase):
    """Test CLI image command integration."""
    
    def setUp(self):
        self.test_image_dir = Path(__file__).parent.parent
        self.test_image = self.test_image_dir / "photo1.webp"
    
    def test_image_command_handler_validation(self):
        """Test image command handler validates image."""
        from trtllm_client import handle_command
        
        # Create mock command
        cmd = Command(
            action="image",
            argument="What is this",
            extra={"path": "/nonexistent/image.jpg"}
        )
        
        # Create mock conversation
        mock_conversation = Mock()
        
        # Should raise ValueError due to invalid image
        with self.assertRaises(ValueError) as ctx:
            handle_command(None, cmd, mock_conversation, None)
        
        self.assertIn("Image validation failed", str(ctx.exception))
    
    def test_image_command_handler_success(self):
        """Test image command handler succeeds with valid image."""
        from trtllm_client import handle_command
        
        if not self.test_image.exists():
            self.skipTest(f"Test image not found: {self.test_image}")
        
        # Create mock command
        cmd = Command(
            action="image",
            argument="What is in this image",
            extra={"path": str(self.test_image)}
        )
        
        # Create mock conversation
        mock_conversation = Mock()
        
        # Should succeed
        result = handle_command(None, cmd, mock_conversation, None)
        
        self.assertEqual(result["status"], "image_command")
        self.assertEqual(result["image_path"], str(self.test_image))
        self.assertEqual(result["question"], "What is in this image")
        self.assertIn("width", result)
        self.assertIn("height", result)
        self.assertIn("size_bytes", result)
    
    def test_image_command_missing_path(self):
        """Test image command without path fails."""
        from trtllm_client import handle_command
        
        # Create mock command without path
        cmd = Command(
            action="image",
            argument="What is this",
            extra={}
        )
        
        mock_conversation = Mock()
        
        with self.assertRaises(ValueError) as ctx:
            handle_command(None, cmd, mock_conversation, None)
        
        self.assertIn("Image path is required", str(ctx.exception))
    
    def test_multimodal_message_creation(self):
        """Test multimodal message is properly created."""
        from image_utils import build_multimodal_message
        
        if not self.test_image.exists():
            self.skipTest(f"Test image not found: {self.test_image}")
        
        question = "What is in this image?"
        message = build_multimodal_message(question, str(self.test_image))
        
        # Should have proper OpenAI format
        self.assertEqual(message["role"], "user")
        self.assertIsInstance(message["content"], list)
        
        # Should have text and image blocks
        content_types = [block.get("type") for block in message["content"]]
        self.assertIn("text", content_types)
        self.assertIn("image_url", content_types)
        
        # Text block should have question
        text_block = next((b for b in message["content"] if b.get("type") == "text"), None)
        self.assertIsNotNone(text_block)
        self.assertEqual(text_block["text"], question)
        
        # Image block should have data URL
        image_block = next((b for b in message["content"] if b.get("type") == "image_url"), None)
        self.assertIsNotNone(image_block)
        self.assertIn("image_url", image_block)
        self.assertIn("url", image_block["image_url"])
        self.assertTrue(image_block["image_url"]["url"].startswith("data:image/"))


class TestImageCommandEdgeCases(unittest.TestCase):
    """Test edge cases for image command."""
    
    def test_image_command_empty_question(self):
        """Image command with empty question."""
        from trtllm_client import handle_command
        
        # Create a temporary valid image
        import tempfile
        from PIL import Image
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name
            img = Image.new("RGB", (10, 10), color="red")
            img.save(temp_path)
        
        try:
            cmd = Command(
                action="image",
                argument="",  # No question
                extra={"path": temp_path}
            )
            
            mock_conversation = Mock()
            result = handle_command(None, cmd, mock_conversation, None)
            
            self.assertEqual(result["status"], "image_command")
            self.assertEqual(result["question"], "")
        finally:
            os.unlink(temp_path)
    
    def test_image_path_normalization(self):
        """Image path is properly normalized."""
        from trtllm_client import handle_command
        
        # Create a temporary valid image
        import tempfile
        from PIL import Image
        
        with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as f:
            temp_path = f.name
            img = Image.new("RGB", (10, 10), color="red")
            img.save(temp_path)
        
        try:
            cmd = Command(
                action="image",
                argument="Describe",
                extra={"path": temp_path}
            )
            
            mock_conversation = Mock()
            result = handle_command(None, cmd, mock_conversation, None)
            
            # Path should be preserved as given
            self.assertEqual(result["image_path"], temp_path)
        finally:
            os.unlink(temp_path)


class TestPromptFileCommands(unittest.TestCase):
    def test_multiple_images_respect_history_retention_setting(self):
        from PIL import Image
        from conversation import Conversation

        with tempfile.TemporaryDirectory() as directory:
            image = str(Path(directory) / "image.png")
            Image.new("RGB", (2, 2)).save(image)
            conversation = Conversation(keep_history_images=True)
            conversation.add_user_images("Compare", [image, image])
            conversation.add_user("Follow up")
            self.assertEqual(
                [block["type"] for block in conversation.messages[0]["content"]],
                ["text", "image_url", "image_url"],
            )

    def test_multiple_images_sent_together_and_compacted_afterwards(self):
        from PIL import Image
        from trtllm_client import main

        with tempfile.TemporaryDirectory() as directory:
            first = Path(directory) / "first  image.png"
            second = Path(directory) / "second,image.png"
            Image.new("RGB", (2, 2), "red").save(first)
            Image.new("RGB", (2, 2), "blue").save(second)
            prompts = Path(directory) / "prompts.json"
            tools = [{"type": "function", "function": {"name": "inspect"}}]
            prompts.write_text(json.dumps([
                {"prompt": f'//image Before -- "{first}"'},
                {"prompt": f'//image Compare -- "{first}" "{second}"', "tools": tools},
                {"prompt": f'//image Invalid -- "{first}" "{directory}/missing.png"'},
                {"prompt": "Continue"},
            ]))
            cfg = SimpleNamespace(
                keep_history_images=False, use_rich=False, endpoint="http://localhost:9001/v1/chat/completions",
                user_id="test", data_dir=directory, model="test", temperature=0, max_tokens=10, timeout=1,
            )
            response = Mock()
            response.json.return_value = {
                "choices": [{"message": {"content": "answer"}, "finish_reason": "stop"}]
            }
            output = StringIO()
            with patch("sys.argv", ["trtllm_client.py", "--prompts", str(prompts)]), \
                 patch("trtllm_client.Config", return_value=cfg), \
                 patch("client.load_user_id", return_value="test"), \
                 patch("client.TRTLLMClient.start_conversation"), \
                 patch("client.TRTLLMClient.control", return_value={}), \
                 patch("client.requests.post", return_value=response) as post, \
                 patch("trtllm_client.banner"), \
                 patch("trtllm_client.render_dispatched_response"), \
                 redirect_stdout(output):
                main()

            self.assertEqual(post.call_count, 3)
            payload = post.call_args_list[1].kwargs["json"]
            self.assertEqual(payload["tools"], tools)
            self.assertEqual(payload["messages"][0]["content"][1]["text"], "[image: first  image.png]")
            content = payload["messages"][-1]["content"]
            self.assertEqual(content[0], {"type": "text", "text": "Compare"})
            self.assertEqual([block["type"] for block in content], ["text", "image_url", "image_url"])
            for block, path in zip(content[1:], (first, second)):
                self.assertEqual(base64.b64decode(block["image_url"]["url"].split(",", 1)[1]), path.read_bytes())
                self.assertNotIn("name", block)
            next_payload = post.call_args_list[2].kwargs["json"]
            self.assertEqual(
                [block["text"] for block in next_payload["messages"][2]["content"][1:]],
                ["[image: first  image.png]", "[image: second,image.png]"],
            )
            self.assertIn("Image validation failed", output.getvalue())

    def test_batch_commands_images_tools_and_errors(self):
        from PIL import Image
        from response_handler import LLMResponse, ToolCall
        from trtllm_client import main

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "image.png"
            Image.new("RGB", (2, 2)).save(image)
            prompts = Path(directory) / "prompts.json"
            tools = [{"type": "function", "function": {"name": "inspect"}}]
            prompts.write_text(json.dumps([
                {"prompt": "Hello"},
                {"prompt": f"//image Describe this {image}", "tools": tools},
                {"prompt": "//status"},
                {"prompt": "//image missing.png"},
                {"prompt": "////image literal"},
                {"prompt": "quit"},
            ]))
            sent = []
            tool_call = ToolCall("call-1", "inspect", {})
            responses = iter([
                LLMResponse("hello", "stop", []),
                LLMResponse("", "tool_calls", [tool_call]),
                LLMResponse("literal", "stop", []),
                LLMResponse("quit", "stop", []),
            ])
            client = Mock()
            client.control.return_value = {"status": "ok"}

            def chat(messages, tools=None):
                sent.append((copy.deepcopy(messages), tools))
                return next(responses)

            client.chat.side_effect = chat
            cfg = SimpleNamespace(keep_history_images=False, use_rich=False)
            output = StringIO()
            with patch("sys.argv", ["trtllm_client.py", "--prompts", str(prompts)]), \
                 patch("trtllm_client.Config", return_value=cfg), \
                 patch("trtllm_client.TRTLLMClient", return_value=client), \
                 patch("trtllm_client.banner"), \
                 patch("trtllm_client.render_dispatched_response"), \
                 patch("trtllm_client.show_tool_call_request") as show_tools, \
                 redirect_stdout(output):
                main()

            self.assertEqual(len(sent), 4)
            self.assertEqual(sent[0][0][-1]["content"], "Hello")
            image_content = sent[1][0][-1]["content"]
            self.assertEqual(image_content[0], {"type": "text", "text": "Describe this"})
            self.assertTrue(image_content[1]["image_url"]["url"].startswith("data:image/png;base64,"))
            self.assertEqual(sent[1][1], tools)
            self.assertEqual(sent[2][0][-1]["content"], "//image literal")
            self.assertEqual(sent[3][0][-1]["content"], "quit")
            self.assertEqual(sent[2][0][2]["content"][1]["text"], "[image: image.png]")
            show_tools.assert_called_once_with([tool_call], "")
            self.assertIn("Image validation failed", output.getvalue())
            self.assertTrue(any(call.args[:2] == ("GET", "/status") for call in client.control.call_args_list))

    def test_interactive_image_still_sends_multimodal_message(self):
        from PIL import Image
        from response_handler import LLMResponse
        from trtllm_client import main

        with tempfile.TemporaryDirectory() as directory:
            image = Path(directory) / "image.png"
            Image.new("RGB", (2, 2)).save(image)
            client = Mock()
            client.chat.return_value = LLMResponse("answer", "stop", [])
            cfg = SimpleNamespace(keep_history_images=False, use_rich=False)
            with patch("sys.argv", ["trtllm_client.py"]), \
                 patch("builtins.input", side_effect=[f"//image Describe {image}", "quit"]), \
                 patch("trtllm_client.Config", return_value=cfg), \
                 patch("trtllm_client.TRTLLMClient", return_value=client), \
                 patch("trtllm_client.banner"), \
                 patch("trtllm_client.render_dispatched_response"), \
                 redirect_stdout(StringIO()):
                main()

            client.chat.assert_called_once()
            content = client.chat.call_args.args[0][0]["content"]
            self.assertEqual(content[0]["text"], "Describe")
            self.assertEqual(content[1]["type"], "image_url")
            self.assertIsNone(client.chat.call_args.kwargs["tools"])


if __name__ == "__main__":
    unittest.main()
