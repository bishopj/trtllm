"""
Example: Server Capability Checking in Action

This example demonstrates how the server validates requests against model capabilities.
"""

import json
import sys
sys.path.insert(0, '/workspace/trtllm/server')

from capabilities import check_request_capability


def example_request_validation():
    """Demonstrate capability checking for different scenarios"""
    
    # Load model capabilities
    qwen_caps = {
        "text": {"enabled": True},
        "tool_calling": {"enabled": True, "requires_format": "openai_tools"},
        "multimodal": {
            "enabled": True,
            "type": "vision",
            "image_formats": ["jpeg", "png", "webp", "gif"],
            "max_images_per_request": 1,
            "max_image_size_mb": 20
        }
    }
    
    phi_caps = {
        "text": {"enabled": True},
        "tool_calling": {"enabled": False},
        "multimodal": {"enabled": False}
    }
    
    print("=" * 70)
    print("SERVER CAPABILITY CHECKING EXAMPLES")
    print("=" * 70)
    
    # Example 1: Text-only request (works for all models)
    print("\n[Example 1] Text-only request to Qwen 3.8B")
    print("-" * 70)
    messages = [{"role": "user", "content": "What is the capital of France?"}]
    supported, error = check_request_capability(messages, None, qwen_caps)
    print(f"Request:\n  messages: {messages}")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    
    # Example 2: Text-only request to text-only model
    print("\n[Example 2] Text-only request to Phi 2B")
    print("-" * 70)
    messages = [{"role": "user", "content": "Hello"}]
    supported, error = check_request_capability(messages, None, phi_caps)
    print(f"Request:\n  messages: {messages}")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    
    # Example 3: Tool calling on capable model
    print("\n[Example 3] Tool calling request to Qwen 3.8B (SUPPORTED)")
    print("-" * 70)
    messages = [{"role": "user", "content": "Search for machine learning tutorials"}]
    tools = [{
        "type": "function",
        "function": {
            "name": "search",
            "description": "Search the internet"
        }
    }]
    supported, error = check_request_capability(messages, tools, qwen_caps)
    print(f"Request:\n  messages: {messages}")
    print(f"  tools: search")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    
    # Example 4: Tool calling on text-only model (FAILS)
    print("\n[Example 4] Tool calling request to Phi 2B (NOT SUPPORTED)")
    print("-" * 70)
    messages = [{"role": "user", "content": "Search the web"}]
    tools = [{
        "type": "function",
        "function": {
            "name": "search",
            "description": "Search the internet"
        }
    }]
    supported, error = check_request_capability(messages, tools, phi_caps)
    print(f"Request:\n  messages: {messages}")
    print(f"  tools: search")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    print(f"\nServer Response (400 Bad Request):")
    err_response = {'error': {'message': error, 'type': 'invalid_request_error', 'code': 'unsupported_capability'}}
    print(f"  {json.dumps(err_response, indent=2)}")
    
    # Example 5: Single image on multimodal model
    print("\n[Example 5] Single image to Qwen 3.8B (SUPPORTED)")
    print("-" * 70)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": "What's in this image?"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
        ]
    }]
    supported, error = check_request_capability(messages, None, qwen_caps)
    print(f"Request:\n  messages[0].content:")
    print(f"    - text: 'What's in this image?'")
    print(f"    - image_url: jpeg image (base64)")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    
    # Example 6: Image on text-only model (FAILS)
    print("\n[Example 6] Image to Phi 2B (NOT SUPPORTED)")
    print("-" * 70)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": "What's in this image?"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
        ]
    }]
    supported, error = check_request_capability(messages, None, phi_caps)
    print(f"Request:\n  messages[0].content:")
    print(f"    - text: 'What's in this image?'")
    print(f"    - image_url: jpeg image (base64)")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    print(f"\nServer Response (400 Bad Request):")
    err_response = {'error': {'message': error, 'type': 'invalid_request_error', 'code': 'unsupported_capability'}}
    print(f"  {json.dumps(err_response, indent=2)}")
    
    # Example 7: Multiple images exceeding limit (FAILS)
    print("\n[Example 7] Multiple images to Qwen 3.8B (max 1, requesting 2)")
    print("-" * 70)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": "Compare these images"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,aaa"}},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,bbb"}}
        ]
    }]
    supported, error = check_request_capability(messages, None, qwen_caps)
    print(f"Request:\n  messages[0].content:")
    print(f"    - text: 'Compare these images'")
    print(f"    - image_url[0]: jpeg image (base64)")
    print(f"    - image_url[1]: png image (base64)")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    print(f"\nServer Response (400 Bad Request):")
    err_response = {'error': {'message': error, 'type': 'invalid_request_error', 'code': 'unsupported_capability'}}
    print(f"  {json.dumps(err_response, indent=2)}")
    
    # Example 8: Unsupported image format (FAILS)
    print("\n[Example 8] TIFF image to Qwen 3.8B (format not supported)")
    print("-" * 70)
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": "What's this?"},
            {"type": "image_url", "image_url": {"url": "data:image/tiff;base64,..."}}
        ]
    }]
    supported, error = check_request_capability(messages, None, qwen_caps)
    print(f"Request:\n  messages[0].content:")
    print(f"    - text: 'What's this?'")
    print(f"    - image_url: tiff image (base64)")
    print(f"Result: {'✓ ACCEPTED' if supported else f'✗ REJECTED: {error}'}")
    print(f"\nServer Response (400 Bad Request):")
    err_response = {'error': {'message': error, 'type': 'invalid_request_error', 'code': 'unsupported_capability'}}
    print(f"  {json.dumps(err_response, indent=2)}")
    
    print("\n" + "=" * 70)
    print("KEY POINTS")
    print("=" * 70)
    print("""
1. Capability checking happens EARLY in the request pipeline
   - Before prompt rendering
   - Before model inference
   - Saves compute for invalid requests

2. Error messages are DESCRIPTIVE
   - Clients know exactly what went wrong
   - Clients know what's supported

3. Errors are OPENAI COMPATIBLE
   - 400 Bad Request status code
   - Follow OpenAI error format
   - Compatible with existing clients

4. Models declare their capabilities
   - Qwen 3.8B: text + tools + vision
   - Phi 2B: text only
   - Easy to add new models with different capabilities

5. Extensible design
   - New capabilities can be added without code changes
   - Just add to YAML, validation logic handles it
    """)


if __name__ == "__main__":
    example_request_validation()
