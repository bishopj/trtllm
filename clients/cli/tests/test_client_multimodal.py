"""
test_client_multimodal.py

Tests for TRTLLMClient multimodal (image) methods.
"""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch, MagicMock

from client import TRTLLMClient
from image_utils import ImageValidationError


class MockConfig:
    """Mock configuration for testing."""
    def __init__(self):
        self.endpoint = "http://localhost:8000/v1/chat/completions"
        self.model = "qwen-3.8b"
        self.temperature = 0.7
        self.max_tokens = 1024
        self.timeout = 30
        self.user_id = "test_user"
        self.data_dir = "/tmp"


class TestClientMultimodal(unittest.TestCase):
    """Test multimodal methods in TRTLLMClient."""
    
    def setUp(self):
        """Set up test client and mock configuration."""
        self.config = MockConfig()
        
        # Patch user_id loading and control methods
        with patch('client.load_user_id', return_value='test_user'):
            self.client = TRTLLMClient(self.config)
        
        # Find real test images
        cli_dir = Path(__file__).parent.parent
        self.real_jpg = cli_dir / "photo2.jpeg"
        self.real_webp = cli_dir / "photo1.webp"
        self.has_real_images = self.real_jpg.exists() and self.real_webp.exists()
    
    @patch('client.requests.post')
    def test_chat_with_image_single(self, mock_post):
        """Test sending a single image with text."""
        if not self.has_real_images:
            self.skipTest("No real test images available")
        
        # Mock the API response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "test_id",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "This is a test image response."
                },
                "finish_reason": "stop"
            }]
        }
        mock_post.return_value = mock_response
        
        # Call chat_with_image
        response = self.client.chat_with_image(
            "What is in this image?",
            str(self.real_jpg)
        )
        
        # Verify the call was made
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        
        # Check the payload structure
        self.assertIn('json', call_args.kwargs)
        payload = call_args.kwargs['json']
        
        # Verify multimodal format
        self.assertIn('messages', payload)
        self.assertEqual(len(payload['messages']), 1)
        message = payload['messages'][0]
        self.assertEqual(message['role'], 'user')
        self.assertIsInstance(message['content'], list)
        
        # Check content blocks
        content_blocks = message['content']
        self.assertEqual(len(content_blocks), 2)
        
        # Text block
        self.assertEqual(content_blocks[0]['type'], 'text')
        self.assertEqual(content_blocks[0]['text'], "What is in this image?")
        
        # Image block
        self.assertEqual(content_blocks[1]['type'], 'image_url')
        self.assertIn('image_url', content_blocks[1])
        self.assertTrue(content_blocks[1]['image_url']['url'].startswith('data:image/'))
    
    @patch('client.requests.post')
    def test_chat_with_images_multiple(self, mock_post):
        """Test sending multiple images with text."""
        if not self.has_real_images:
            self.skipTest("No real test images available")
        
        # Mock the API response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "test_id",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "These are test images."
                },
                "finish_reason": "stop"
            }]
        }
        mock_post.return_value = mock_response
        
        # Call chat_with_images with multiple images
        response = self.client.chat_with_images(
            "Compare these images",
            [str(self.real_jpg), str(self.real_webp)]
        )
        
        # Verify the call was made
        mock_post.assert_called_once()
        call_args = mock_post.call_args
        
        # Check the payload structure
        self.assertIn('json', call_args.kwargs)
        payload = call_args.kwargs['json']
        
        # Verify multimodal format
        self.assertIn('messages', payload)
        message = payload['messages'][0]
        
        # Check content blocks (1 text + 2 images)
        content_blocks = message['content']
        self.assertEqual(len(content_blocks), 3)
        
        # Text block
        self.assertEqual(content_blocks[0]['type'], 'text')
        self.assertEqual(content_blocks[0]['text'], "Compare these images")
        
        # Image blocks
        for i in range(1, 3):
            self.assertEqual(content_blocks[i]['type'], 'image_url')
            self.assertIn('image_url', content_blocks[i])
    
    def test_chat_with_image_invalid_file(self):
        """Test chat_with_image with invalid file raises error."""
        with self.assertRaises(ImageValidationError):
            self.client.chat_with_image(
                "What is this?",
                "/nonexistent/path/image.jpg"
            )
    
    def test_chat_with_image_unsupported_format(self):
        """Test chat_with_image with unsupported format raises error."""
        temp_dir = tempfile.TemporaryDirectory()
        unsupported = Path(temp_dir.name) / "test.bmp"
        unsupported.write_bytes(b"fake image data")
        
        try:
            with self.assertRaises(ImageValidationError):
                self.client.chat_with_image(
                    "What is this?",
                    str(unsupported)
                )
        finally:
            temp_dir.cleanup()
    
    @patch('client.requests.post')
    def test_chat_with_image_with_tools(self, mock_post):
        """Test chat_with_image can include tools in payload."""
        if not self.has_real_images:
            self.skipTest("No real test images available")
        
        # Mock the API response
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "test_id",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {
                    "role": "assistant",
                    "content": "Using tools"
                },
                "finish_reason": "stop"
            }]
        }
        mock_post.return_value = mock_response
        
        # Define tools
        tools = [
            {
                "type": "function",
                "function": {
                    "name": "describe_image",
                    "description": "Describe an image"
                }
            }
        ]
        
        # Call with tools
        response = self.client.chat_with_image(
            "Analyze this image",
            str(self.real_jpg),
            tools=tools
        )
        
        # Check tools were included in payload
        call_args = mock_post.call_args
        payload = call_args.kwargs['json']
        self.assertIn('tools', payload)
        self.assertEqual(len(payload['tools']), 1)


class TestImageContentBlockFormat(unittest.TestCase):
    """Test that content blocks follow OpenAI format."""
    
    @classmethod
    def setUpClass(cls):
        """Find real test images."""
        cli_dir = Path(__file__).parent.parent
        cls.real_jpg = cli_dir / "photo2.jpeg"
        cls.has_real_images = cls.real_jpg.exists()
    
    def setUp(self):
        """Set up test client."""
        self.config = MockConfig()
        with patch('client.load_user_id', return_value='test_user'):
            self.client = TRTLLMClient(self.config)
    
    @patch('client.requests.post')
    def test_content_array_format(self, mock_post):
        """Test message.content is an array for multimodal messages."""
        if not self.has_real_images:
            self.skipTest("No real test images available")
        
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "test_id",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Test"},
                "finish_reason": "stop"
            }]
        }
        mock_post.return_value = mock_response
        
        self.client.chat_with_image("What?", str(self.real_jpg))
        
        payload = mock_post.call_args.kwargs['json']
        message = payload['messages'][0]
        
        # Content should be array
        self.assertIsInstance(message['content'], list)
        
        # Each block should have type
        for block in message['content']:
            self.assertIn('type', block)
            self.assertIn(block['type'], ['text', 'image_url'])
    
    @patch('client.requests.post')
    def test_image_url_has_detail(self, mock_post):
        """Test image_url block includes detail field."""
        if not self.has_real_images:
            self.skipTest("No real test images available")
        
        mock_response = MagicMock()
        mock_response.json.return_value = {
            "id": "test_id",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "Test"},
                "finish_reason": "stop"
            }]
        }
        mock_post.return_value = mock_response
        
        self.client.chat_with_image("What?", str(self.real_jpg))
        
        payload = mock_post.call_args.kwargs['json']
        message = payload['messages'][0]
        
        # Find image block
        image_block = None
        for block in message['content']:
            if block['type'] == 'image_url':
                image_block = block
                break
        
        self.assertIsNotNone(image_block)
        self.assertIn('image_url', image_block)
        self.assertIn('url', image_block['image_url'])
        self.assertIn('detail', image_block['image_url'])
        self.assertEqual(image_block['image_url']['detail'], 'auto')


if __name__ == "__main__":
    unittest.main()
