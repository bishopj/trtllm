"""
test_image_handling.py

Comprehensive tests for image handling utilities.
Tests image validation, encoding, metadata extraction, and content block building.
"""

import base64
import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

# Add parent directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from image_utils import (
    image_to_base64,
    get_image_dimensions,
    validate_image_file,
    get_mime_type,
    create_image_content_block,
    create_text_content_block,
    build_multimodal_message,
    get_image_metadata,
    display_image_metadata,
    ImageValidationError,
    ImageProcessingError,
    MAX_IMAGE_SIZE_MB,
)


class TestImageValidation(unittest.TestCase):
    """Test image file validation."""
    
    @classmethod
    def setUpClass(cls):
        """Find real test images in the CLI directory."""
        cli_dir = Path(__file__).parent.parent
        cls.real_jpg = cli_dir / "photo2.jpeg"
        cls.real_webp = cli_dir / "photo1.webp"
        cls.has_real_images = cls.real_jpg.exists() and cls.real_webp.exists()
    
    def setUp(self):
        """Create temporary test images."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
    
    def tearDown(self):
        """Clean up temporary files."""
        self.temp_dir.cleanup()
    
    def test_validate_existing_png_file(self):
        """Test validation passes for PNG-like files."""
        # Create a simple test file with PNG extension
        test_png = self.temp_path / "test.png"
        test_png.write_bytes(b"fake png data for testing")
        result = validate_image_file(str(test_png))
        self.assertTrue(result)
    
    def test_validate_existing_jpg_file(self):
        """Test validation passes for JPG file."""
        if self.has_real_images and self.real_jpg.exists():
            result = validate_image_file(str(self.real_jpg))
            self.assertTrue(result)
        else:
            # Use a temporary test file
            test_jpg = self.temp_path / "test.jpg"
            test_jpg.write_bytes(b"fake jpg data for testing")
            result = validate_image_file(str(test_jpg))
            self.assertTrue(result)
    
    def test_validate_nonexistent_file(self):
        """Test validation fails for nonexistent file."""
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_file("/nonexistent/path/image.png")
        self.assertIn("not found", str(ctx.exception))
    
    def test_validate_directory_not_file(self):
        """Test validation fails when path is a directory."""
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_file(str(self.temp_path))
        self.assertIn("not a file", str(ctx.exception))
    
    def test_validate_unsupported_format(self):
        """Test validation fails for unsupported file format."""
        unsupported = self.temp_path / "test.bmp"
        unsupported.write_text("fake image data")
        
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_file(str(unsupported))
        self.assertIn("Unsupported image format", str(ctx.exception))
    
    def test_validate_file_too_large(self):
        """Test validation fails for files exceeding size limit."""
        large_file = self.temp_path / "large.png"
        # Create file larger than MAX_IMAGE_SIZE_MB
        large_data = b"x" * int((MAX_IMAGE_SIZE_MB + 1) * 1024 * 1024)
        large_file.write_bytes(large_data)
        
        with self.assertRaises(ImageValidationError) as ctx:
            validate_image_file(str(large_file))
        self.assertIn("too large", str(ctx.exception))


class TestMimeType(unittest.TestCase):
    """Test MIME type detection."""
    
    def test_png_mime_type(self):
        """Test PNG MIME type."""
        self.assertEqual(get_mime_type("image.png"), "image/png")
    
    def test_jpeg_mime_type(self):
        """Test JPEG MIME type (both extensions)."""
        self.assertEqual(get_mime_type("image.jpg"), "image/jpeg")
        self.assertEqual(get_mime_type("image.jpeg"), "image/jpeg")
    
    def test_gif_mime_type(self):
        """Test GIF MIME type."""
        self.assertEqual(get_mime_type("image.gif"), "image/gif")
    
    def test_webp_mime_type(self):
        """Test WebP MIME type."""
        self.assertEqual(get_mime_type("image.webp"), "image/webp")
    
    def test_case_insensitive(self):
        """Test MIME type detection is case-insensitive."""
        self.assertEqual(get_mime_type("IMAGE.PNG"), "image/png")
        self.assertEqual(get_mime_type("Image.Jpeg"), "image/jpeg")
    
    def test_unsupported_format(self):
        """Test unsupported format raises error."""
        with self.assertRaises(ImageValidationError) as ctx:
            get_mime_type("image.bmp")
        self.assertIn("Unsupported", str(ctx.exception))


class TestImageEncoding(unittest.TestCase):
    """Test image to base64 encoding."""
    
    def setUp(self):
        """Create temporary test image."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        
        self.test_image = self.temp_path / "test.png"
        self.test_data = b"fake image data"
        self.test_image.write_bytes(self.test_data)
    
    def tearDown(self):
        """Clean up temporary files."""
        self.temp_dir.cleanup()
    
    def test_encode_image_to_base64(self):
        """Test encoding image to base64."""
        result = image_to_base64(str(self.test_image))
        
        # Verify it's valid base64
        decoded = base64.b64decode(result)
        self.assertEqual(decoded, self.test_data)
    
    def test_encode_nonexistent_file(self):
        """Test encoding nonexistent file raises error."""
        with self.assertRaises(ImageValidationError):
            image_to_base64("/nonexistent/path/image.png")
    
    def test_encode_unsupported_format(self):
        """Test encoding unsupported format raises error."""
        unsupported = self.temp_path / "test.bmp"
        unsupported.write_bytes(b"fake data")
        
        with self.assertRaises(ImageValidationError):
            image_to_base64(str(unsupported))


class TestImageDimensions(unittest.TestCase):
    """Test image dimension detection."""
    
    @classmethod
    def setUpClass(cls):
        """Find real test images."""
        cli_dir = Path(__file__).parent.parent
        cls.real_jpg = cli_dir / "photo2.jpeg"
        cls.real_webp = cli_dir / "photo1.webp"
        cls.has_real_images = cls.real_jpg.exists() and cls.real_webp.exists()
    
    def setUp(self):
        """Create temporary test image."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
    
    def tearDown(self):
        """Clean up temporary files."""
        self.temp_dir.cleanup()
    
    def test_get_image_dimensions_with_pil(self):
        """Test getting dimensions when PIL is available."""
        if self.has_real_images and self.real_jpg.exists():
            try:
                import PIL
                width, height = get_image_dimensions(str(self.real_jpg))
                self.assertGreater(width, 0)
                self.assertGreater(height, 0)
            except ImportError:
                self.skipTest("PIL not installed")
        else:
            self.skipTest("No real test images available")
    
    def test_get_dimensions_nonexistent_file(self):
        """Test getting dimensions for nonexistent file."""
        with self.assertRaises(ImageValidationError):
            get_image_dimensions("/nonexistent/path/image.png")
    
    def test_get_dimensions_unsupported_format(self):
        """Test getting dimensions for unsupported format."""
        unsupported = self.temp_path / "test.bmp"
        unsupported.write_bytes(b"fake data")
        
        with self.assertRaises(ImageValidationError):
            get_image_dimensions(str(unsupported))


class TestContentBlocks(unittest.TestCase):
    """Test content block creation for OpenAI format."""
    
    @classmethod
    def setUpClass(cls):
        """Find real test images."""
        cli_dir = Path(__file__).parent.parent
        cls.real_jpg = cli_dir / "photo2.jpeg"
        cls.real_webp = cli_dir / "photo1.webp"
        cls.has_real_images = cls.real_jpg.exists() and cls.real_webp.exists()
    
    def test_create_text_block(self):
        """Test creating text content block."""
        text = "What is in this image?"
        block = create_text_content_block(text)
        
        self.assertEqual(block["type"], "text")
        self.assertEqual(block["text"], text)
    
    def test_create_image_block_with_data_url(self):
        """Test creating image content block with data URL."""
        if self.has_real_images and self.real_jpg.exists():
            block = create_image_content_block(str(self.real_jpg))
            
            self.assertEqual(block["type"], "image_url")
            self.assertIn("image_url", block)
            self.assertIn("url", block["image_url"])
            self.assertIn("detail", block["image_url"])
            self.assertEqual(block["image_url"]["detail"], "auto")
            self.assertTrue(block["image_url"]["url"].startswith("data:image/"))
        else:
            self.skipTest("No real test images available")
    
    def test_create_image_block_with_provided_url(self):
        """Test creating image content block with provided URL."""
        url = "https://example.com/image.jpg"
        block = create_image_content_block("/dummy/path.jpg", image_url=url)
        
        self.assertEqual(block["type"], "image_url")
        self.assertEqual(block["image_url"]["url"], url)
    
    def test_build_multimodal_message(self):
        """Test building complete multimodal message."""
        if self.has_real_images and self.real_jpg.exists():
            text = "Describe this image"
            message = build_multimodal_message(text, str(self.real_jpg))
            
            self.assertEqual(message["role"], "user")
            self.assertIsInstance(message["content"], list)
            self.assertEqual(len(message["content"]), 2)
            
            # Check text block
            self.assertEqual(message["content"][0]["type"], "text")
            self.assertEqual(message["content"][0]["text"], text)
            
            # Check image block
            self.assertEqual(message["content"][1]["type"], "image_url")
            self.assertIn("url", message["content"][1]["image_url"])
        else:
            self.skipTest("No real test images available")


class TestImageMetadata(unittest.TestCase):
    """Test image metadata extraction."""
    
    @classmethod
    def setUpClass(cls):
        """Find real test images."""
        cli_dir = Path(__file__).parent.parent
        cls.real_jpg = cli_dir / "photo2.jpeg"
        cls.real_webp = cli_dir / "photo1.webp"
        cls.has_real_images = cls.real_jpg.exists() and cls.real_webp.exists()
    
    def setUp(self):
        """Create temporary test image."""
        self.temp_dir = tempfile.TemporaryDirectory()
        self.temp_path = Path(self.temp_dir.name)
        
        self.test_image = self.temp_path / "test.png"
        self.test_data = b"fake image data" * 100  # Make it larger
        self.test_image.write_bytes(self.test_data)
    
    def tearDown(self):
        """Clean up temporary files."""
        self.temp_dir.cleanup()
    
    def test_get_image_metadata(self):
        """Test extracting image metadata."""
        if self.has_real_images and self.real_jpg.exists():
            metadata = get_image_metadata(str(self.real_jpg))
            
            self.assertIn("filename", metadata)
            self.assertIn("format", metadata)
            self.assertIn("mime_type", metadata)
            self.assertIn("path", metadata)
            self.assertIn("size_bytes", metadata)
            self.assertIn("size_mb", metadata)
            self.assertGreater(metadata["size_bytes"], 0)
        else:
            self.skipTest("No real test images available")
    
    def test_display_image_metadata(self):
        """Test formatting image metadata as string."""
        if self.has_real_images and self.real_jpg.exists():
            display = display_image_metadata(str(self.real_jpg))
            
            self.assertIn(".jpeg", display.lower())
            self.assertIn("bytes", display)
        else:
            self.skipTest("No real test images available")
    
    def test_metadata_nonexistent_file(self):
        """Test metadata extraction for nonexistent file."""
        with self.assertRaises(ImageValidationError):
            get_image_metadata("/nonexistent/path/image.png")


class TestOpenAIFormatCompliance(unittest.TestCase):
    """Test compliance with OpenAI multimodal format."""
    
    def test_message_has_role_and_content(self):
        """Test message has required role and content fields."""
        message = build_multimodal_message(
            "What?",
            "/dummy/image.jpg",
            image_url="https://example.com/img.jpg"
        )
        
        self.assertIn("role", message)
        self.assertIn("content", message)
        self.assertEqual(message["role"], "user")
    
    def test_content_is_array(self):
        """Test content is array of blocks."""
        message = build_multimodal_message(
            "What?",
            "/dummy/image.jpg",
            image_url="https://example.com/img.jpg"
        )
        
        self.assertIsInstance(message["content"], list)
        self.assertGreater(len(message["content"]), 0)
    
    def test_content_blocks_have_type(self):
        """Test each content block has type field."""
        message = build_multimodal_message(
            "What?",
            "/dummy/image.jpg",
            image_url="https://example.com/img.jpg"
        )
        
        for block in message["content"]:
            self.assertIn("type", block)
            self.assertIn(block["type"], ["text", "image_url"])
    
    def test_text_block_format(self):
        """Test text block follows OpenAI format."""
        block = create_text_content_block("Test text")
        
        self.assertEqual(block["type"], "text")
        self.assertIn("text", block)
        self.assertEqual(len(block), 2)  # Only type and text
    
    def test_image_block_format(self):
        """Test image block follows OpenAI format."""
        block = create_image_content_block(
            "/dummy/path.jpg",
            image_url="https://example.com/img.jpg"
        )
        
        self.assertEqual(block["type"], "image_url")
        self.assertIn("image_url", block)
        self.assertIn("url", block["image_url"])
        self.assertIn("detail", block["image_url"])
        self.assertEqual(block["image_url"]["detail"], "auto")


if __name__ == "__main__":
    unittest.main()
