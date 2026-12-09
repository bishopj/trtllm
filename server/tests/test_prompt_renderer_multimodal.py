"""
Unit tests for multimodal prompt rendering.

Tests the new multimodal functionality in prompt_renderer.py including:
- Content block extraction (text and images)
- Render method returning (prompt, images) tuple
- Backward compatibility with string-only content
- Multiple images handling
- Mixed text and images
"""

import unittest
from pathlib import Path

# Need to add server directory to path for imports
import sys
sys.path.insert(0, str(Path(__file__).parent.parent))

from prompt_renderer import _extract_text_from_content_blocks


class TestExtractTextFromContentBlocks(unittest.TestCase):
    """Test the _extract_text_from_content_blocks helper function."""

    def test_string_content_returns_string_and_empty_images(self):
        """String content should return as-is with empty images list."""
        text, images = _extract_text_from_content_blocks("Hello world")
        self.assertEqual(text, "Hello world")
        self.assertEqual(images, [])

    def test_empty_string_returns_empty_string(self):
        """Empty string should return empty string."""
        text, images = _extract_text_from_content_blocks("")
        self.assertEqual(text, "")
        self.assertEqual(images, [])

    def test_single_text_block(self):
        """Single text content block should extract text."""
        content = [{"type": "text", "text": "What is this?"}]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "What is this?")
        self.assertEqual(images, [])

    def test_single_image_block(self):
        """Single image content block should extract image."""
        image_url = {"url": "data:image/jpeg;base64,ABC123"}
        content = [{"type": "image_url", "image_url": image_url}]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0], image_url)

    def test_text_and_single_image(self):
        """Text and image blocks mixed should extract both."""
        image_url = {"url": "data:image/jpeg;base64,ABC123"}
        content = [
            {"type": "text", "text": "What's in this?"},
            {"type": "image_url", "image_url": image_url},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "What's in this?")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0], image_url)

    def test_multiple_text_blocks(self):
        """Multiple text blocks should be concatenated with spaces."""
        content = [
            {"type": "text", "text": "First"},
            {"type": "text", "text": "Second"},
            {"type": "text", "text": "Third"},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "First Second Third")
        self.assertEqual(images, [])

    def test_multiple_images(self):
        """Multiple images should all be extracted."""
        image1 = {"url": "data:image/jpeg;base64,ABC"}
        image2 = {"url": "data:image/png;base64,XYZ"}
        content = [
            {"type": "image_url", "image_url": image1},
            {"type": "image_url", "image_url": image2},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "")
        self.assertEqual(len(images), 2)
        self.assertIn(image1, images)
        self.assertIn(image2, images)

    def test_mixed_text_and_multiple_images(self):
        """Complex mix of text blocks and images."""
        image1 = {"url": "data:image/jpeg;base64,ABC"}
        image2 = {"url": "data:image/png;base64,XYZ"}
        content = [
            {"type": "text", "text": "Look at"},
            {"type": "image_url", "image_url": image1},
            {"type": "text", "text": "and"},
            {"type": "image_url", "image_url": image2},
            {"type": "text", "text": "What do you think?"},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Look at and What do you think?")
        self.assertEqual(len(images), 2)
        self.assertIn(image1, images)
        self.assertIn(image2, images)

    def test_empty_content_list(self):
        """Empty content list should return empty text and images."""
        text, images = _extract_text_from_content_blocks([])
        self.assertEqual(text, "")
        self.assertEqual(images, [])

    def test_content_block_with_missing_text(self):
        """Content block with 'text' type but missing 'text' field should be skipped."""
        content = [
            {"type": "text"},  # Missing 'text' field
            {"type": "text", "text": "Valid text"},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Valid text")
        self.assertEqual(images, [])

    def test_content_block_with_empty_text(self):
        """Content block with empty text should be skipped."""
        content = [
            {"type": "text", "text": ""},  # Empty text
            {"type": "text", "text": "Valid text"},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Valid text")
        self.assertEqual(images, [])

    def test_content_block_with_missing_image_url(self):
        """Content block with 'image_url' type but missing 'image_url' field should be skipped."""
        image_url = {"url": "data:image/jpeg;base64,ABC"}
        content = [
            {"type": "image_url"},  # Missing 'image_url' field
            {"type": "image_url", "image_url": image_url},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0], image_url)

    def test_unknown_content_type_ignored(self):
        """Content blocks with unknown type should be ignored."""
        content = [
            {"type": "unknown", "data": "something"},
            {"type": "text", "text": "Valid text"},
            {"type": "audio", "audio": "something"},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Valid text")
        self.assertEqual(images, [])

    def test_non_dict_block_ignored(self):
        """Non-dict items in content list should be ignored gracefully."""
        content = [
            "string",  # Not a dict
            {"type": "text", "text": "Valid"},
            123,  # Not a dict
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Valid")
        self.assertEqual(images, [])

    def test_image_url_with_detail_field(self):
        """Image URL with detail field (OpenAI format) should be preserved."""
        image_url = {
            "url": "data:image/jpeg;base64,ABC",
            "detail": "low"
        }
        content = [
            {"type": "text", "text": "Image:"},
            {"type": "image_url", "image_url": image_url},
        ]
        text, images = _extract_text_from_content_blocks(content)
        self.assertEqual(text, "Image:")
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0]["url"], image_url["url"])
        self.assertEqual(images[0]["detail"], "low")

    def test_type_error_on_non_string_non_list(self):
        """Non-string, non-list content should raise TypeError."""
        with self.assertRaises(TypeError):
            _extract_text_from_content_blocks(123)
        
        with self.assertRaises(TypeError):
            _extract_text_from_content_blocks({"type": "text"})


class TestRenderReturnType(unittest.TestCase):
    """Test that render() method returns a tuple."""

    def setUp(self):
        """Create a minimal PromptRenderer for testing."""
        from prompt_renderer import PromptRenderer
        from config_loader import load_config
        cfg = load_config("config/qwen38.yaml")
        
        model_cfg = cfg["model"]
        self.renderer = PromptRenderer(
            model_cfg["path"],
            model_cfg["chat_templates"],
        )

    def test_render_returns_tuple_with_string_content(self):
        """render() with string content should return (str, list) tuple."""
        messages = [{"role": "user", "content": "What is 2+2?"}]
        result = self.renderer.render(messages, "default")
        
        self.assertIsInstance(result, tuple)
        self.assertEqual(len(result), 2)
        
        prompt, images = result
        self.assertIsInstance(prompt, str)
        self.assertIsInstance(images, list)
        self.assertEqual(images, [])
        self.assertIn("2+2", prompt)

    def test_render_with_multimodal_content_returns_images(self):
        """render() with multimodal content should return extracted images."""
        image_url = {"url": "data:image/jpeg;base64,ABC123"}
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "What's in this?"},
                    {"type": "image_url", "image_url": image_url},
                ],
            }
        ]
        
        prompt, images = self.renderer.render(messages, "default")
        
        self.assertIsInstance(prompt, str)
        self.assertIsInstance(images, list)
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0], image_url)
        self.assertIn("What's in this?", prompt)

    def test_render_multiple_images_in_content_blocks(self):
        """render() should extract multiple images from content blocks."""
        image1 = {"url": "data:image/jpeg;base64,ABC"}
        image2 = {"url": "data:image/png;base64,XYZ"}
        messages = [
            {
                "role": "user",
                "content": [
                    {"type": "image_url", "image_url": image1},
                    {"type": "text", "text": "Compare these"},
                    {"type": "image_url", "image_url": image2},
                ],
            }
        ]
        
        prompt, images = self.renderer.render(messages, "default")
        
        self.assertEqual(len(images), 2)
        self.assertIn(image1, images)
        self.assertIn(image2, images)

    def test_render_conversation_with_mixed_messages(self):
        """render() should handle conversation with text and multimodal messages."""
        image_url = {"url": "data:image/jpeg;base64,ABC123"}
        messages = [
            {"role": "user", "content": "What is this?"},
            {"role": "assistant", "content": "I need to see the image."},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": "Here it is:"},
                    {"type": "image_url", "image_url": image_url},
                ],
            },
        ]
        
        prompt, images = self.renderer.render(messages, "default")
        
        self.assertIsInstance(prompt, str)
        self.assertEqual(len(images), 1)
        self.assertEqual(images[0], image_url)
        self.assertIn("What is this?", prompt)
        self.assertIn("Here it is:", prompt)

    def test_render_text_only_backward_compatibility(self):
        """Backward compatibility: text-only conversation should work unchanged."""
        messages = [
            {"role": "user", "content": "What is 2+2?"},
            {"role": "assistant", "content": "4"},
            {"role": "user", "content": "What is 3+3?"},
        ]
        
        prompt, images = self.renderer.render(messages, "default")
        
        self.assertIsInstance(prompt, str)
        self.assertEqual(images, [])
        self.assertIn("2+2", prompt)
        self.assertIn("3+3", prompt)


if __name__ == "__main__":
    unittest.main()
