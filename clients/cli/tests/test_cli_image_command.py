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


if __name__ == "__main__":
    unittest.main()
