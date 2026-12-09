# Phase 3A Step 5: Server Multimodal Reception - Implementation Plan

**Date:** 2026-12-09  
**Status:** Starting  
**Objective:** Accept multimodal (text + image) requests from CLI client  
**Estimated Duration:** 4-5 hours  

---

## Overview

The server currently accepts messages with `content: str`. We need to modify it to:

1. **Accept multimodal content:** `content: str | list[ContentBlock]`
2. **Validate multimodal format:** Ensure content blocks follow OpenAI standard
3. **Extract text and images:** Separate text from Base64-encoded images
4. **Pass to LLM:** Send extracted content to Qwen backend
5. **Store in database:** Save structured message with content blocks
6. **Maintain backward compatibility:** Still accept `content: str`

---

## Changes Required

### 1. Message Model Update (openai_server.py)

**Current:**
```python
class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
```

**New - Support both string and content blocks:**
```python
class ContentBlock(BaseModel):
    type: Literal["text", "image_url"]
    text: str | None = None
    image_url: dict[str, str] | None = None

class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str | list[ContentBlock] | None = None
    tool_call_id: str | None = None
```

**Key changes:**
- `content` now accepts `str`, `list[ContentBlock]`, or `None`
- New `ContentBlock` model for array format
- Support OpenAI's standard multimodal format
- Validation logic handles both formats

---

### 2. Multimodal Content Validation (new: openai_server.py)

**Function:** `validate_multimodal_content(content)`

```python
def validate_multimodal_content(content: Any) -> tuple[bool, str | None]:
    """
    Validate that multimodal content is properly formatted.
    
    Args:
        content: Either a string (backward compat) or list of content blocks
        
    Returns:
        (is_valid, error_message)
        
    Valid formats:
    - String: "What is 2+2?" (text-only, backward compat)
    - Array: [
        {"type": "text", "text": "What's in this?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
      ]
    
    Invalid:
    - Empty content blocks
    - image_url without "url" field
    - Unsupported types
    - Malformed Base64
    """
```

**Validations:**
1. ✓ If string: Accept as-is (backward compat)
2. ✓ If list: Must have at least one block
3. ✓ Each block must have valid "type" (text or image_url)
4. ✓ Text blocks must have "text" field
5. ✓ Image blocks must have "image_url" with "url" field
6. ✓ Image URL must start with "data:image/" (Base64 encoded)
7. ✓ Check image format in MIME type (jpeg, png, etc.)
8. ✗ If any validation fails: Return (False, error_message)

---

### 3. Content Extraction (new: openai_server.py)

**Function:** `extract_content_for_prompt(content, model_config)`

```python
def extract_content_for_prompt(content, model_config):
    """
    Extract text and images from multimodal content.
    
    Args:
        content: str | list[ContentBlock]
        model_config: Model configuration with multimodal settings
        
    Returns:
        {
            "text": "What's in this image?",
            "images": [
                {
                    "data": "iVBORw0KGgo...",  # Base64 without prefix
                    "mime_type": "image/jpeg",
                    "source": "base64"
                }
            ],
            "has_images": True,
            "image_count": 1
        }
    """
```

**Logic:**
1. If `content` is string → return `{"text": content, "images": [], "has_images": False}`
2. If `content` is list of blocks:
   - Collect all text parts
   - Collect all images with MIME types
   - Validate image count ≤ max_images_per_request
   - Return structured dict with text, images, counts

---

### 4. Capability Checking Enhancement

**Current:** Checks if `tools` are requested but not supported  
**New:** Also check if `multimodal` content is in request but not supported

```python
def check_request_capability(messages, tools, capabilities):
    """Enhanced to also check for multimodal content."""
    
    # Check tools (existing)
    if tools and not capabilities.get("tool_calling", {}).get("enabled", False):
        return (False, "Tool calling is not supported by this model")
    
    # Check multimodal (new)
    has_images = False
    for msg in messages:
        if isinstance(msg.get("content"), list):
            has_images = True
            break
    
    if has_images and not capabilities.get("multimodal", {}).get("enabled", False):
        return (False, "Multimodal content (images) is not supported by this model")
    
    # Check image count limit
    if has_images:
        max_images = capabilities.get("multimodal", {}).get("max_images_per_request", 1)
        image_count = sum(1 for msg in messages 
                         for block in (msg.get("content") if isinstance(msg.get("content"), list) else [])
                         if block.get("type") == "image_url")
        if image_count > max_images:
            return (False, f"Maximum {max_images} image(s) per request, got {image_count}")
    
    return (True, None)
```

---

### 5. Chat Endpoint Modification

**Flow:**
```
POST /v1/chat/completions
    ↓
1. Parse request (Message.content now accepts str | list)
    ↓
2. Validate multimodal format via validate_multimodal_content()
    ↓
3. Check capabilities:
       - Tools supported?
       - Multimodal supported?
       - Image count within limits?
    ↓
4. Extract content via extract_content_for_prompt()
       - Text → prompt template
       - Images → pass to Qwen service
    ↓
5. Build prompt with text only (images handled separately)
    ↓
6. Call svc.generate(prompt, images=..., sampling_settings=...)
    ↓
7. Store both content blocks AND extracted form in database
    ↓
8. Return response
```

**Code changes in `/v1/chat/completions`:**

```python
# Step 1: Convert Message objects to dicts (existing)
messages_dicts = [m.model_dump() for m in req.messages]

# Step 2: Validate multimodal format (new)
for msg in messages_dicts:
    is_valid, error = validate_multimodal_content(msg.get("content"))
    if not is_valid:
        raise HTTPException(422, f"Invalid message format: {error}")

# Step 3: Enhanced capability checking (modified)
is_supported, error_message = check_request_capability(
    messages_dicts,
    tools_list,
    capabilities
)

# Step 4: Extract content (new)
extracted = extract_content_for_prompt(messages_dicts[-1]["content"], model_cfg)
# extracted = {
#     "text": "...",
#     "images": [{...}],
#     "has_images": True,
#     "image_count": 1
# }

# Step 5: Render prompt (existing, but now with extracted text)
prompt = request.app.state.prompt_renderer.render(
    messages_dicts,  # Pass full messages (content blocks preserved)
    template_name,
    add_generation_prompt=True,
    enable_thinking=enable_thinking,
    reasoning_effort=template_effort,
    tools=tools_for_template,
)

# Step 6: Pass to service (modified)
response_data = svc.generate(
    prompt,
    sampling_settings=sampling_settings,
    images=extracted["images"] if extracted["has_images"] else None,
)

# Step 7: Store with multimodal metadata (modified)
request.app.state.history.add_interaction(
    user_id, conversation_id,
    [m.model_dump() for m in req.messages],  # Store original content blocks
    response_text,
    {
        "model": model_cfg["name"],
        "template": template_name,
        "generation": sampling_settings,
        "enable_thinking": enable_thinking,
        "reasoning_effort": reasoning_effort,
        "multimodal_metadata": {  # NEW
            "has_images": extracted["has_images"],
            "image_count": extracted["image_count"],
        }
    },
)
```

---

### 6. Database Storage Updates

**New columns in messages table:**
- `content_blocks` (JSON): Full content block structure
- `has_images` (boolean): Whether message contains images
- `image_count` (integer): How many images

**Migration script:** Already created in db_migrations.py (from prior work)

**SQLite storage (sqlite_history.py):**

```python
def add_interaction(self, user_id, conversation_id, messages, response_text, metadata):
    """
    Modified to extract and store multimodal metadata.
    """
    # Extract last message content
    last_msg = messages[-1] if messages else {}
    last_content = last_msg.get("content", "")
    
    # Determine if has images
    has_images = isinstance(last_content, list)
    image_count = sum(1 for block in (last_content if has_images else [])
                     if block.get("type") == "image_url")
    
    # Store with multimodal info
    self._store_message(
        conversation_id,
        "user",
        content_blocks=last_content if has_images else None,
        content_text=last_content if isinstance(last_content, str) else None,
        has_images=has_images,
        image_count=image_count,
        metadata=metadata,
    )
```

---

## Implementation Steps

### Step 1: Update Message and ContentBlock Models (30 min)
- [ ] Add ContentBlock model
- [ ] Update Message.content type to `str | list[ContentBlock] | None`
- [ ] Update validation logic

**File:** `server/openai_server.py` lines 44-66

### Step 2: Add Validation Function (45 min)
- [ ] Implement `validate_multimodal_content()`
- [ ] Test with valid/invalid content
- [ ] Add docstring with examples

**File:** `server/openai_server.py` (new function)

### Step 3: Add Content Extraction Function (45 min)
- [ ] Implement `extract_content_for_prompt()`
- [ ] Parse Base64 data URLs
- [ ] Extract MIME types
- [ ] Validate image limits

**File:** `server/openai_server.py` (new function)

### Step 4: Enhance Capability Checking (45 min)
- [ ] Update capabilities.py to check for multimodal content
- [ ] Check image count limits
- [ ] Add appropriate error messages

**File:** `server/capabilities.py` (modify `check_request_capability`)

### Step 5: Modify Chat Endpoint (60 min)
- [ ] Add validation calls
- [ ] Extract content before rendering prompt
- [ ] Pass images to service
- [ ] Store multimodal metadata

**File:** `server/openai_server.py` lines 280-370

### Step 6: Database Storage (30 min)
- [ ] Update sqlite_history.py to store multimodal metadata
- [ ] Extract and save content_blocks
- [ ] Save has_images and image_count flags

**File:** `server/sqlite_history.py` (modify `add_interaction`)

### Step 7: Testing (120 min)
- [ ] Unit tests for validation
- [ ] Unit tests for extraction
- [ ] Integration test: Send multimodal from CLI
- [ ] Integration test: Backward compat (text-only)
- [ ] Test database storage
- [ ] Test capability error responses

**Files:** `server/tests/test_multimodal_server.py` (new)

---

## Testing Checklist

### Unit Tests
- [ ] `validate_multimodal_content()` with string content
- [ ] `validate_multimodal_content()` with valid content blocks
- [ ] `validate_multimodal_content()` with invalid formats
- [ ] `validate_multimodal_content()` with missing fields
- [ ] `extract_content_for_prompt()` extracts text correctly
- [ ] `extract_content_for_prompt()` extracts Base64 correctly
- [ ] `extract_content_for_prompt()` detects MIME type
- [ ] Capability check rejects multimodal on text-only model
- [ ] Capability check accepts multimodal on Qwen
- [ ] Image count limit enforced

### Integration Tests
- [ ] CLI sends multimodal → Server receives correctly
- [ ] Server validates format → Sends 422 on invalid
- [ ] Server stores in database → Can retrieve as content_blocks
- [ ] Text-only messages still work (backward compat)
- [ ] Thinking blocks still work with multimodal
- [ ] Tool calls still work with multimodal

### Manual Testing
```bash
# Start server in container
docker exec trtllm-qwen38-dev bash -c "cd /workspace/trtllm && python3 server/start_server.py &"

# Send multimodal from CLI
python3 clients/cli/trtllm_client.py
> //image What's in this photo? /path/to/image.jpg
# Should: Send to server, process, respond about image

# Check database
sqlite3 /workspace/trtllm/data/conversations.db "SELECT * FROM messages ORDER BY created_at DESC LIMIT 1"
# Should show: has_images=1, image_count=1, content_blocks=[...]
```

---

## Potential Issues & Mitigations

| Issue | Mitigation |
|-------|-----------|
| Base64 image too large | Check size before passing to Qwen |
| Qwen doesn't support images | Fall back to text-only? Or error? |
| Content block parsing breaks | Comprehensive validation + tests |
| Database migration fails | Backup before running migration |
| Backward compat broken | Test extensively with text-only messages |
| Performance with large images | Compress before passing to service |

---

## Success Criteria

✅ **Phase 3A Step 5 Complete When:**

1. Server accepts `message.content` as `str` or `list[ContentBlock]`
2. Validation rejects malformed content blocks with 422 error
3. Capability checking prevents multimodal on non-multimodal models
4. Image Base64 correctly extracted from data URLs
5. Text correctly extracted from content blocks
6. Database stores full content_blocks with metadata
7. Text-only messages (backward compat) still work
8. All existing tests still pass
9. 10+ new server-side multimodal tests added
10. Integration test: CLI → Server → Database → Retrieval works

---

## Files to Modify

| File | Type | Changes |
|------|------|---------|
| `server/openai_server.py` | Modify | Message model, validation, extraction, chat endpoint |
| `server/capabilities.py` | Modify | Enhance `check_request_capability()` |
| `server/sqlite_history.py` | Modify | Store multimodal metadata |
| `server/tests/test_multimodal_server.py` | Create | Server-side multimodal tests |

---

## Deliverables

1. ✅ Multimodal Message model
2. ✅ Validation function with comprehensive tests
3. ✅ Content extraction function
4. ✅ Enhanced capability checking
5. ✅ Modified chat endpoint
6. ✅ Database storage for multimodal
7. ✅ Test suite (10+ tests)
8. ✅ Backward compatibility verified

---

## Timeline

- **Phase 1 (Validation & Extraction):** 1.5 hours
- **Phase 2 (Capability & Endpoint):** 1.5 hours
- **Phase 3 (Database & Testing):** 1.5 hours
- **Phase 4 (Integration testing):** 1 hour

**Total: 5-6 hours** (conservative estimate)

---

## Next Step (Phase 3A Step 6)

After Step 5 is complete and tested:
- **Step 6:** Prompt rendering with multimodal support
- **Step 7:** Qwen service integration (handle images in generate())

---

## Resources

- OpenAI API Format: https://platform.openai.com/docs/guides/vision
- Qwen Multimodal: Check Qwen documentation for image handling
- TensorRT-LLM: Check for Qwen multimodal API in tensor rt_llm.LLM

