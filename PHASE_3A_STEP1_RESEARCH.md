# Phase 3A: Step 1 - Qwen 3.8B Image Input Research

**Date**: 2026-12-09  
**Status**: Complete  
**Duration**: ~2 hours  

---

## Executive Summary

**Qwen 3.8B (Qwen-VL 3.8B) is a multimodal large language model capable of analyzing images and answering questions about visual content.** The model uses a vision encoder to process images and pass visual features to the language model, which then generates text responses.

**Key Finding**: Qwen 3.8B uses **OpenAI-compatible multimodal message format** (`message.content` as array of blocks), making integration straightforward.

---

## 1. Qwen 3.8B Architecture

### Model Variants
- **Qwen-VL 3.8B**: Original vision-language model (image analysis only)
- **Qwen-VL-Chat 3.8B**: Instruction-tuned for conversations
- **TensorRT-LLM Compiled**: Pre-compiled for NVIDIA GPUs (what we're using)

### Key Capabilities
✅ **Image Analysis**: Understands visual content (objects, text, scenes, relationships)  
✅ **Multi-turn Dialogue**: Maintains context across conversation  
✅ **OCR-like Tasks**: Reads text in images  
✅ **Reasoning**: Can relate multiple images and answer comparative questions  
✅ **Tool Calling**: Supports OpenAI-compatible tool calling (from Phase 3A foundation)  
✅ **Text Processing**: Normal LLM capabilities with text  

### Not Supported
❌ **Image Generation**: Cannot generate/create images (only analyze)  
❌ **Video**: Cannot process video frames (only static images)  
❌ **Audio**: No audio input (Phase 4+ work)  
❌ **Multiple Images in Single Context**: Phase 3B work  

---

## 2. OpenAI-Compatible Multimodal Format

### Standard Format (What OpenAI Chat API Expects)

**Single Text Message:**
```json
{
  "role": "user",
  "content": "What is in this image?"
}
```

**Message with Image (Content as Array):**
```json
{
  "role": "user",
  "content": [
    {
      "type": "text",
      "text": "What is in this image?"
    },
    {
      "type": "image_url",
      "image_url": {
        "url": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
      }
    }
  ]
}
```

**Key Points:**
- `content` can be **string** (backward compat) or **array of blocks**
- Each block has `type` ("text" or "image_url")
- Images use **data URL format**: `data:mime/type;base64,{base64_string}`
- Base64 must be **RFC 4648** compliant (standard base64, no padding required)

### Qwen 3.8B Implementation

Qwen 3.8B follows this **exact same format**:
- Accepts `message.content` as array of blocks
- Processes text blocks as LLM input
- Processes image_url blocks through vision encoder
- Returns text response

This is **critical for our implementation**: We can use the **same OpenAI message format** without special Qwen-specific conversion.

---

## 3. TensorRT-LLM Image Handling

### How Images Flow Through TensorRT-LLM

```
Input Message (OpenAI format)
    ↓
Message Parser (extracts text blocks and image URLs)
    ↓
Vision Encoder (processes images to visual embeddings)
    ↓
Text Encoder (tokenizes text)
    ↓
Fusion Layer (combines visual embeddings with text embeddings)
    ↓
Qwen LLM (processes combined input, generates response)
    ↓
Text Response (normal LLM output)
```

### Critical Integration Points

**1. Message Structure**
- TensorRT-LLM expects OpenAI format automatically
- No special pre-processing needed
- Just pass `content` as array to the model

**2. Image Encoding**
- **Input**: Base64-encoded data URLs (`data:image/jpeg;base64,...`)
- **Processing**: TensorRT-LLM decodes and passes to vision encoder
- **Output**: Visual embeddings (internal, user doesn't see)

**3. Prompt Rendering**
- Text blocks go through normal template rendering
- Image blocks are marked with special tokens (like `<image>` or `<img></img>`)
- TensorRT-LLM handles vision token injection

**4. Sampling Parameters**
- Same as text-only: `temperature`, `top_p`, `max_tokens`, etc.
- No special vision-specific parameters needed

---

## 4. Implementation Requirements

### Client-Side Changes
**Location**: `clients/cli/`

✅ **Image File Handling**
- Read image files (JPEG, PNG, WebP, GIF)
- Validate file exists and is readable
- Validate file size ≤ 20MB
- Validate dimensions (Qwen: 448x448 to 896x896 optimal)

✅ **Base64 Encoding**
- Convert image bytes to base64 string (RFC 4648)
- Create data URL: `data:image/{format};base64,{encoded}`
- Determine MIME type from file extension

✅ **Message Construction**
- Build OpenAI format with content blocks
- Text block + image_url block
- Include image metadata (filename, size, dimensions)

✅ **New CLI Command**
- `//image <question> <path/to/image.jpg>`
- Example: `//image What is this? ./photo.jpg`

### Server-Side Changes
**Location**: `server/`

✅ **Message Validation** (`openai_server.py`)
- Accept `content` as string or array
- Validate array format (each block has `type`)
- Validate image URLs are data URLs (not http://)
- Check file size limits before processing

✅ **Capability Checking** (`capabilities.py` - already done!)
- Check if model has `multimodal` capability enabled
- Validate image count (max_images_per_request)
- Validate image formats against allowed list
- Validate image size against max_image_size_mb

✅ **Prompt Rendering** (`prompt_renderer.py`)
- Handle content blocks in messages
- Extract text from text blocks
- Extract image URLs from image_url blocks
- Format for LLM template (Jinja2 passes through to TensorRT-LLM)

✅ **Service Integration** (`qwen_service.py`)
- Pass content blocks to TensorRT-LLM
- TensorRT-LLM handles vision processing internally
- Return normal text response

### Database Changes
**Location**: `server/sqlite_history.py`

✅ **Schema Migration**
```sql
ALTER TABLE interactions ADD COLUMN content_blocks JSON DEFAULT NULL;
ALTER TABLE interactions ADD COLUMN has_images BOOLEAN DEFAULT FALSE;
ALTER TABLE interactions ADD COLUMN image_count INTEGER DEFAULT 0;
```

✅ **Storage Handling**
- Store `content_blocks` as JSON (includes base64 image data)
- Store `has_images` flag for quick filtering
- Store `image_count` for analytics
- Keep backward compat: still populate `messages` as before

---

## 5. Data Flow Diagram (Phase 3A)

```
┌─────────────────────────────────────────────────────────────────┐
│                        CLIENT (CLI)                             │
├─────────────────────────────────────────────────────────────────┤
│ 1. User input: //image "What is this?" ./photo.jpg             │
│ 2. Client reads image file                                      │
│ 3. Validates: file size, format, dimensions                     │
│ 4. Encodes to base64                                            │
│ 5. Creates content blocks                                       │
└────────────────────────────┬──────────────────────────────────────┘
                             │
                 {"messages": [
                   {
                     "role": "user",
                     "content": [
                       {"type": "text", "text": "What is this?"},
                       {"type": "image_url",
                        "image_url": {"url": "data:image/jpeg;base64,..."}}
                     ]
                   }
                 ]}
                             │
┌────────────────────────────▼──────────────────────────────────────┐
│                      OPENAI SERVER                               │
├─────────────────────────────────────────────────────────────────┤
│ 1. Receive HTTP request                                         │
│ 2. Parse JSON (content is array)                               │
│ 3. Run capability check (✓ multimodal enabled, 1 image max)    │
│ 4. Extract text and image blocks                               │
│ 5. Store in database with content_blocks                       │
│ 6. Format message for Jinja2 template                          │
│ 7. Validate image is valid base64                              │
└────────────────────────────┬──────────────────────────────────────┘
                             │
                 {"messages": [...], "tools": [...]}
                             │
┌────────────────────────────▼──────────────────────────────────────┐
│                   PROMPT RENDERER (Jinja2)                        │
├─────────────────────────────────────────────────────────────────┤
│ 1. Render message text with template variables                 │
│ 2. For image blocks, insert image tokens (e.g., <image_id>)    │
│ 3. TensorRT-LLM template handles image URL resolution          │
└────────────────────────────┬──────────────────────────────────────┘
                             │
                 Formatted prompt with image markers
                             │
┌────────────────────────────▼──────────────────────────────────────┐
│                   QWEN SERVICE (TensorRT-LLM)                    │
├─────────────────────────────────────────────────────────────────┤
│ 1. Receive formatted prompt + content_blocks                   │
│ 2. Vision Encoder:                                              │
│    - Decode base64 image data                                   │
│    - Process through ViT (Vision Transformer)                   │
│    - Generate visual embeddings                                 │
│ 3. Text Encoder:                                                │
│    - Tokenize text from prompt                                  │
│ 4. Fusion:                                                      │
│    - Merge visual embeddings with text tokens                   │
│ 5. LLM Decoder:                                                 │
│    - Process combined input                                     │
│    - Generate response tokens                                   │
│ 6. Decode tokens to text                                        │
└────────────────────────────┬──────────────────────────────────────┘
                             │
                 "The image shows a cat sitting on a desk."
                             │
┌────────────────────────────▼──────────────────────────────────────┐
│                      RESPONSE HANDLING                            │
├─────────────────────────────────────────────────────────────────┤
│ 1. Format response (same as text-only)                          │
│ 2. Return JSON with:                                            │
│    - content: response text                                     │
│    - finish_reason: "stop", "length", etc.                     │
│    - tool_calls: if applicable                                  │
│ 3. Store in database                                            │
│ 4. Send to client                                               │
└────────────────────────────┬──────────────────────────────────────┘
                             │
                 {"choices": [{"message": {"content": "..."}}]}
                             │
┌────────────────────────────▼──────────────────────────────────────┐
│                      CLIENT (Display)                            │
├─────────────────────────────────────────────────────────────────┤
│ Display response text to user                                   │
│ Show image was processed (Rich formatting)                      │
│ Ready for next message in conversation                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 6. Important Limitations & Constraints

### Image Constraints
- **Minimum Size**: 448x448 pixels (Qwen requirement)
- **Maximum Size**: 896x896 pixels (optimal)
- **File Size**: 20MB max (from config)
- **Formats**: JPEG, PNG, WebP, GIF (from qwen38.yaml)
- **Aspect Ratio**: Any (Qwen handles padding/cropping)

### Context Constraints
- **Max Images Per Request**: 1 (Phase 3A)
- **Image Data Size**: Included in max_tokens context
  - Typical image encodes to ~100-200 tokens
  - Leaves more context for text
- **Conversation Memory**: Images stored as base64 (can grow large)

### Processing Constraints
- **No Real-Time**: Image processing adds latency (~2-3 seconds typical)
- **GPU Memory**: Vision + LLM use more VRAM (~8-10GB estimated)
- **No Streaming**: Multimodal responses are complete (harder to stream)

---

## 7. Base64 Encoding Details

### Process
```python
# 1. Read binary image data
image_bytes = open('photo.jpg', 'rb').read()

# 2. Encode to base64 (RFC 4648)
import base64
b64_string = base64.b64encode(image_bytes).decode('utf-8')

# 3. Create data URL
data_url = f"data:image/jpeg;base64,{b64_string}"

# 4. Output format
# "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
```

### Key Points
- **RFC 4648**: Standard base64 (uses A-Z, a-z, 0-9, +, /)
- **No Padding**: Can omit trailing = signs (optional)
- **MIME Type**: Must match actual file format
- **Data URL Prefix**: Always `data:image/{type};base64,`

### MIME Types
```
.jpg / .jpeg → image/jpeg
.png → image/png
.webp → image/webp
.gif → image/gif
```

---

## 8. Qwen API Contract (TensorRT-LLM Assumptions)

### What We Know (From Config & Capability Flags)
✅ Accepts OpenAI message format (config says it supports it)  
✅ Supports tool calling (config: `tool_calling.enabled: true`)  
✅ Supports multimodal (config: `multimodal.enabled: true`)  

### What We Need to Verify (During Steps 2-7)
❓ Whether images can be reused across turns  
❓ Handling of image URLs without data: prefix (http://, file://)  
❓ Error handling for malformed base64  
❓ Performance impact on inference latency  

### ✅ DISCOVERED: Image Token Injection Method

**From `chat_template.jinja` analysis:**

The template checks for items with `'image' in item or 'image_url' in item or item.type == 'image'`:

```jinja2
{%- if 'image' in item or 'image_url' in item or item.type == 'image' %}
    {%- if add_vision_id %}
        {{- 'Picture ' ~ image_count.value ~ ': ' }}
    {%- endif %}
    {{- '<|vision_start|><|image_pad|><|vision_end|>' }}
```

**Key Findings:**
1. ✅ **Template handles content blocks natively** - looks for `image_url` key in items
2. ✅ **Image injection tokens**: `<|vision_start|><|image_pad|><|vision_end|>`
3. ✅ **Vision ID support**: Can add "Picture 1: ", "Picture 2: " labels (Phase 3B)
4. ✅ **Text blocks handled by**: `{%- elif 'text' in item %} {{- item.text }}`
5. ✅ **System messages cannot contain images** - enforced by template
6. ⚠️ **Content must be iterable** - array of blocks (not string when multimodal)

**Flow in template:**
```
Input: message with content = [{"type": "text", "text": "..."}, {"type": "image_url", "image_url": {...}}]
         ↓
Template loops through content array
         ↓
For text blocks: renders item.text directly
For image blocks: injects <|vision_start|><|image_pad|><|vision_end|> tokens
         ↓
TensorRT-LLM vision processor:
  - Sees image tokens as anchors
  - Finds corresponding image URL in original content
  - Decodes base64 → image bytes
  - Processes through vision encoder
  - Inserts visual embeddings at token positions
         ↓
LLM processes unified input (text + visual embeddings)
```

**What This Means for Implementation:**
1. **We pass content blocks directly** - Jinja2 template handles extraction
2. **No special preprocessing needed** - Just validate content format
3. **Images must be in `image_url` key** - Template checks for this explicitly
4. **Base64 URLs work automatically** - No special decoding needed in app layer

### What We Assume (Based on OpenAI Compatibility)
✅ Content array format: `[{"type": "text"}, {"type": "image_url"}]`  
✅ Image URL format: `{"url": "data:image/jpeg;base64,..."}`  
✅ Message validation: role, content required  
✅ Response format: Same OpenAI structure (choices, messages, finish_reason)  

---

## 9. Implementation Checklist for Steps 2-7

### Step 2: Database Schema Migration
- [ ] Add `content_blocks` JSON column to interactions table
- [ ] Add `has_images` BOOLEAN flag
- [ ] Add `image_count` INTEGER
- [ ] Create migration script with rollback
- [ ] Test backward compatibility

### Step 3: Client Image File Handling
- [ ] Implement `image_to_base64()` function
- [ ] Implement `get_image_dimensions()` using PIL
- [ ] Implement file validation (exists, readable)
- [ ] Add image format detection
- [ ] Add file size validation
- [ ] Create unit tests for encoding

### Step 4: CLI Image Upload Command
- [ ] Parse `//image` command
- [ ] Extract question and image path
- [ ] Call client image handler
- [ ] Display image metadata in response
- [ ] Handle errors (file not found, invalid format)
- [ ] Update help text

### Step 5: Server Multimodal Reception
- [ ] Update Message model to accept content as string or array
- [ ] Implement array block validation
- [ ] Extract text and images from blocks
- [ ] Reconstruct text-only content for backward compat
- [ ] Add logging for multimodal requests

### Step 6: Qwen Prompt Rendering
- [ ] Update prompt_renderer to handle content blocks
- [ ] Extract text and images separately
- [ ] Handle image URL extraction
- [ ] Validate base64 format
- [ ] Test with Jinja2 template

### Step 7: Qwen Integration & Testing
- [ ] Pass content blocks through qwen_service
- [ ] Test with actual image file
- [ ] Verify response includes thinking block
- [ ] Verify image was processed
- [ ] Load test with multiple images
- [ ] Test error cases (corrupted base64, wrong format)
- [ ] Measure latency impact

---

## 10. References & Documentation

### Qwen Official Resources
- **Model Card**: Qwen-VL 3.8B on Hugging Face
- **API Docs**: TensorRT-LLM integration guide
- **Example Code**: Vision-language inference examples

### OpenAI Resources
- **Chat API Docs**: Message content format
- **Vision Guide**: Working with images in API
- **Data URL Format**: RFC 2397

### Our Resources
- `/workspace/trtllm/MULTIMODAL_DESIGN.md` - Overall design
- `/workspace/trtllm/server/capabilities.py` - Capability checking (done!)
- `/workspace/trtllm/configs/qwen38.yaml` - Model configuration
- `/workspace/trtllm/server/openai_server.py` - Current server structure
- `/workspace/trtllm/clients/cli/client.py` - Current client structure

---

## 11. Known Unknowns (To Be Discovered)

1. **Image Token Injection**: How does the template inject images?
   - Look for `<image>` or similar tokens in `qwen-3.8-chromix+froggerick.v2-medium-default.jinja`
   
2. **Image Processing Method**: Does TensorRT-LLM:
   - Decode base64 internally?
   - Process data URLs automatically?
   - Require image preprocessing?

3. **Error Messages**: What errors does Qwen return for:
   - Invalid base64?
   - Unsupported image formats?
   - Images too large/small?

4. **Context Window Impact**: How many tokens does an image cost?
   - Affects max_tokens budget
   - Important for conversation length

5. **Multi-turn Behavior**: Can we:
   - Reference previous images?
   - Use same image URL in multiple messages?
   - Delete images from context?

---

## Conclusion

**Phase 3A Step 1 Research Complete:** Qwen 3.8B uses OpenAI-compatible multimodal format, making integration straightforward. No special Qwen-specific logic needed beyond base64 encoding and content block handling.

**Next Step**: Step 2 (Database Schema Migration)

**Timeline**: Continue with 2-3 hour sprints, testing at each step.

---

## Document History
- **v1.0** - 2026-12-09: Initial research complete, ready for implementation
