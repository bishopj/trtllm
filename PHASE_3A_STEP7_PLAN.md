# Phase 3A Step 7: Qwen Service Integration - Implementation Plan

**Goal:** Integrate multimodal images with Qwen inference engine for end-to-end testing

**Current State:** 
- Prompt renderer returns (prompt_text, images) tuple
- qwen_service.generate() accepts images parameter
- Ready to process multimodal content

---

## Qwen 3.8B Multimodal API Research

### What We Know
1. **Qwen 3.8B supports vision/multimodal input**
2. **TensorRT-LLM wraps the Qwen model**
3. **Base64 encoding already done by client**

### Questions to Answer
1. How does TensorRT-LLM Qwen accept image data?
2. What format? (PIL Image, bytes, file path, embedded in prompt?)
3. How to pass images to llm.generate()?

---

## Implementation Strategy

### Phase 7A: Understand TensorRT-LLM Qwen API
1. Check TensorRT-LLM documentation for multimodal support
2. Research Qwen chat template for image tokens
3. Determine image input format and structure

### Phase 7B: Image Formatting
1. Decode Base64 images to bytes
2. Convert to PIL Image if needed
3. Format for Qwen inference engine
4. Create helper function: `format_images_for_qwen(images)`

### Phase 7C: Update qwen_service.generate()
1. Accept images parameter
2. Decode Base64 to actual image data
3. Format for Qwen API
4. Pass to llm.generate() with correct parameter

### Phase 7D: Testing
1. Test with single image
2. Test with multiple images
3. Test backward compatibility (no images)
4. End-to-end CLI test

---

## Image Data Flow for Qwen

```
Client Input:
  "data:image/jpeg;base64,ABC123..."
  
Step 6 (Prompt Renderer):
  images = [
    {"url": "data:image/jpeg;base64,ABC123..."}
  ]
  
Step 7 (Qwen Service):
  1. Decode Base64: "ABC123..." → bytes
  2. Convert to PIL Image (if needed)
  3. Format for Qwen API
  4. Pass to llm.generate()
  5. Get response about image
```

---

## Qwen Multimodal Format (Expected)

Based on Qwen's documentation, multimodal images likely use:

**Option A: PIL Image in generate() call**
```python
from PIL import Image
import io
import base64

# Decode Base64
image_data = base64.b64decode("ABC123...")
image = Image.open(io.BytesIO(image_data))

# Pass to Qwen
result = llm.generate(
    prompt,
    sampling_params=params,
    images=[image]  # PIL Image objects
)
```

**Option B: Image paths**
```python
# Save to temp file
image_path = "/tmp/image_xyz.jpg"
# ... save image ...

result = llm.generate(
    prompt,
    sampling_params=params,
    image_paths=[image_path]
)
```

**Option C: Embedded in prompt**
```python
# Format image in prompt like:
# "<image>/path/to/image.jpg</image> What's in this?"
# Or: "<image_tokens>...</image_tokens> What's in this?"
```

**Most Likely:** Option A (PIL Image objects) - standard for PyTorch/Transformers models

---

## Implementation Approach

### 1. Add Helper Function to qwen_service.py

```python
def _format_images_for_qwen(images: list[dict]) -> list:
    """
    Convert image metadata to format needed by Qwen inference.
    
    Args:
        images: List of image metadata dicts from prompt renderer
               Each has {"url": "data:image/jpeg;base64,..."}
    
    Returns:
        List of PIL Image objects (or other format needed by Qwen)
    """
    if not images:
        return []
    
    formatted_images = []
    for img_data in images:
        # Extract MIME type and base64 data
        url = img_data.get("url", "")
        if url.startswith("data:"):
            # Format: "data:image/jpeg;base64,ABC123..."
            parts = url.split(",", 1)
            if len(parts) == 2:
                mime_type, b64_data = parts
                try:
                    # Decode base64 to bytes
                    image_bytes = base64.b64decode(b64_data)
                    # Convert to PIL Image
                    image = Image.open(io.BytesIO(image_bytes))
                    formatted_images.append(image)
                except Exception as e:
                    logger.error(f"Failed to decode image: {e}")
                    continue
    
    return formatted_images
```

### 2. Update generate() Method

```python
def generate(
    self,
    prompt: str,
    sampling_settings: Mapping[str, int | float] | None = None,
    images: list[dict] | None = None,
) -> dict[str, Any]:
    """Generate text from prompt and optional images."""
    
    # Format images for Qwen
    formatted_images = []
    if images:
        formatted_images = self._format_images_for_qwen(images)
    
    # ... existing settings setup ...
    
    # Pass images to Qwen if supported
    # Try with images parameter
    if formatted_images:
        try:
            result = self.llm.generate(
                prompt,
                sampling_params=params,
                images=formatted_images  # Try this first
            )
        except TypeError:
            # If images not supported, log warning
            logger.warning("Qwen service does not accept images parameter, using text-only")
            result = self.llm.generate(prompt, sampling_params=params)
    else:
        result = self.llm.generate(prompt, sampling_params=params)
    
    # ... rest of generate logic unchanged ...
```

### 3. Fallback Strategy

If Qwen doesn't support direct image parameter:
1. Try embedding images in prompt text
2. Use special tokens like `<image_path>` or `<image>`
3. Fall back to text-only with warning

---

## Testing Approach

### Unit Tests
```python
def test_format_images_for_qwen_valid():
    """Single image formats correctly."""
    
def test_format_images_for_qwen_multiple():
    """Multiple images format correctly."""
    
def test_format_images_for_qwen_invalid_base64():
    """Invalid base64 handled gracefully."""
    
def test_generate_with_images():
    """generate() accepts images parameter."""
```

### Integration Test (CLI)
```bash
# Terminal 1: Start server
python server/start_server.py

# Terminal 2: Send multimodal request
python clients/cli/trtllm_client.py
> //image "What's in this image?" /path/to/test/image.jpg

# Expected: LLM response about the image
```

---

## Risk Mitigation

**What could go wrong:**

1. **TensorRT-LLM Qwen doesn't support image parameter**
   - Mitigation: Fallback gracefully, log warning, use text-only
   
2. **Image format incompatibility**
   - Mitigation: Try PIL Image, bytes, file path - catch exceptions
   
3. **Memory issues with large images**
   - Mitigation: Add image size validation, resize if needed
   
4. **Model not configured for multimodal**
   - Mitigation: Check model capabilities, return error
   
5. **Performance issues**
   - Mitigation: Acceptable for first version, optimize later

---

## Success Criteria

✅ Qwen service accepts images parameter  
✅ Images formatted correctly for Qwen  
✅ generate() processes images without errors  
✅ CLI end-to-end test works  
✅ Backward compatibility maintained (text-only still works)  
✅ Error handling graceful  

---

## Files to Modify

1. **server/qwen_service.py**
   - Add imports: base64, io, PIL.Image, logging
   - Add _format_images_for_qwen() helper
   - Update generate() to process images
   - Add error handling and logging

2. **server/tests/test_qwen_multimodal.py** (optional for now)
   - Test image formatting
   - Test generate() with images

---

## Estimated Time: 1-2 hours

Ready to implement!

---

## Next Steps After Step 7

If Step 7 works end-to-end:
- ✅ Users can ask questions about images
- ⏳ Step 8: Store multimodal messages in database
- ⏳ Step 9: Retrieve and continue conversations with images
- ⏳ Step 10: Documentation

If Step 7 hits issues:
- Debug TensorRT-LLM Qwen API
- Try different image formats
- Fallback to text-only mode
- Document findings for future work

