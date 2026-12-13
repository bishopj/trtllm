# Phase 3A: Multimodal Image Support - Quick Start Guide

> This is a historical implementation plan. For current CLI image and
> conversation commands, see [CLI images and conversations](README.md#cli-images-and-conversations).
> For the reviewed implementation and verification status, see
> [Phase 3A current status](PHASE_3A_CURRENT_STATUS.md).

**Purpose**: Fast-track guide to begin Phase 3A implementation  
**Time to Read**: 10 minutes  
**Prerequisite**: Read MULTIMODAL_DESIGN.md first (30 minutes)

---

## 🎯 Phase 3A Goal

User can ask questions about a local image file from CLI.

```bash
# Example:
python3 clients/cli/trtllm_client.py
> //image What's happening in this photo? /path/to/image.jpg
Assistant: [Response about the image]
```

---

## 📋 Implementation Order

### Step 0A: Capability Management - YAML Schema (1.5 hours)
- [x] Design capability flags in `config.yaml`
- [x] Add capabilities section for Qwen 3.8B model
- [x] Document text, tool_calling, multimodal capabilities
- [x] Create schema validation for capabilities
- [x] **Files**: config.yaml (modify), server/config.py (new validation)

### Step 0B: Capability Management - Server Integration (3-4 hours)
- [x] Create `server/capabilities.py`
  - `load_capabilities(model_config)` - Load from YAML
  - `check_request_capability(request, capabilities)` - Validate request
  - `UnsupportedCapabilityError` - Custom exception
- [x] Update `server/openai_server.py`
  - Add capability check before processing
  - Return OpenAI-compatible error if unsupported
  - Log capability checks
- [x] Update `/v1/models` endpoint to report capabilities
- [x] Add unit tests for capability checking
- [x] **Files**: server/capabilities.py (new), server/openai_server.py (modify)

### Step 1: Research (2 hours)
- [x] Find Qwen 3.8B image input documentation
- [x] Identify TensorRT-LLM Qwen multimodal API
- [x] Determine image format (Base64 URLs? File paths?)
- [x] Check token limit for images
- [x] **Document findings in MULTIMODAL_DESIGN.md**

### Step 2: Database (3 hours)
- [x] Create migration script for new columns
- [x] Add `content_blocks` JSON column
- [x] Add `has_images` boolean flag
- [x] Add `image_count` integer
- [x] Update Message model in sqlite_history.py
- [x] Test migration on dev database

### Step 3: Client Image Handling (5 hours)
- [x] Create `clients/cli/image_utils.py`
  - `image_to_base64(filepath)` - Encode image
  - `get_image_dimensions(filepath)` - Get size
  - `validate_image(filepath)` - Check validity
  - `get_mime_type(filepath)` - Detect MIME type
- [x] Update `clients/cli/conversation.py`
  - Add `add_image_message(text, image_path)` method
  - Store content_blocks format
- [x] Update `clients/cli/client.py`
  - Add `chat_with_image(text, image_path)` method
  - Handle content as array in request
- [x] Test with sample image

### Step 4: CLI Command (3 hours)
- [x] Update `clients/cli/trtllm_client.py`
  - Add `//image <text> <image_path>` command
  - Parse command arguments
  - Call chat_with_image()
  - Display response
- [x] Update help text
- [x] Test interactively

### Step 5: Server Reception (4 hours)
- [x] Update `server/openai_server.py`
  - Accept `message.content` as array
  - Validate multimodal format
  - Extract images and text
  - Store content_blocks
- [x] Add validation function `validate_multimodal_content()`
- [x] Test with curl

### Step 6: Prompt Rendering (3 hours)
- [x] Update `server/prompt_renderer.py`
  - Handle content_blocks format
  - Extract text parts
  - Return images separately
  - Build prompt with images
- [x] Add `extract_images_from_content()` function
- [x] Test with sample content

### Step 7: Qwen Integration (5-8 hours) ⚠️ VARIABLE
- [x] Update `server/qwen_service.py`
  - Add image support to generate()
  - Format images for Qwen API
  - Handle image responses
  - **This step depends on Qwen/TRT-LLM API** - May need adjustment
- [x] Test with real Qwen call
- [x] Handle edge cases

### Step 8: Database Storage (2 hours)
- [x] Update `server/sqlite_history.py`
  - Store content_blocks in database
  - Track image metadata
  - Set has_images flag
  - Count images
- [x] Test storage and retrieval

### Step 9: Testing (5 hours)
- [x] Unit tests for image utilities
- [x] Unit tests for content block parsing
- [x] Unit tests for capability checking
- [x] Integration test: CLI to server
- [x] Test backward compatibility
- [x] Test with various image formats/sizes
- [x] Test unsupported capability rejection

### Step 10: Documentation (2 hours)
- [x] Update README.md with Phase 3A info
- [x] Add image examples to usage section
- [x] Document capability management system
- [x] Update OPENAI_COMPATIBILITY.md
- [x] Add Phase 3A tests to test suite

---

## ⏱️ Revised Timeline

| Phase | Duration | Tasks | Cumulative |
|-------|----------|-------|-----------|
| 0A | 1.5h | Capability YAML schema | 1.5h |
| 0B | 3-4h | Capability server integration | 4.5-5.5h |
| 1 | 2h | Research Qwen API | 6.5-7.5h |
| 2 | 3h | Database migration | 9.5-10.5h |
| 3 | 5h | Client image handling | 14.5-15.5h |
| 4 | 3h | CLI command | 17.5-18.5h |
| 5 | 4h | Server reception | 21.5-22.5h |
| 6 | 3h | Prompt rendering | 24.5-25.5h |
| 7 | 5-8h | Qwen integration | 29.5-33.5h |
| 8 | 2h | Database storage | 31.5-35.5h |
| 9 | 5h | Testing | 36.5-40.5h |
| 10 | 2h | Documentation | **38.5-42.5h** |

**Total: 38.5-42.5 hours (vs 30-37h before capability management)**  
**New estimate: ~2-2.5 weeks (instead of 1.5-2 weeks)**  
**Main additions: Steps 0A & 0B for capability management (4.5-5.5h)**

---

## 🔑 Key Implementation Points

### Multimodal Message Format

**Input (OpenAI format):**
```json
{
  "role": "user",
  "content": [
    {"type": "text", "text": "What's in this?"},
    {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
  ]
}
```

**Storage (database):**
```json
{
  "role": "user",
  "content": "What's in this?",
  "content_blocks": [
    {"type": "text", "text": "What's in this?"},
    {
      "type": "image_url",
      "image_url": {"url": "data:image/jpeg;base64,..."},
      "image_metadata": {"filename": "photo.jpg", "size": 102400}
    }
  ],
  "has_images": true,
  "image_count": 1
}
```

### Model Capabilities Example (config.yaml)

```yaml
models:
  qwen_3_8b:
    model_name: "Qwen/Qwen-3B-Instruct"
    capabilities:
      text:
        enabled: true
      tool_calling:
        enabled: true
      multimodal:
        enabled: true
        type: "vision"
        image_formats: ["jpeg", "png", "webp"]
        max_images_per_request: 1
  
  phi_2b:
    model_name: "Microsoft/phi-2"
    capabilities:
      text:
        enabled: true
      tool_calling:
        enabled: false  # Phi doesn't support this
      multimodal:
        enabled: false  # Phi is text-only
```

### Capability Checking in Request Flow

```
Client Request
    ↓
Check capability: tool_calling enabled? ✓
Check capability: multimodal enabled? ✓
Check capability: image count ≤ max_images? ✓
    ↓
Process Request
    ↓
(If capability missing: Return OpenAI error immediately)
```

### Backward Compatibility

**Still works (old format):**
```json
{
  "role": "user",
  "content": "What is 2+2?"
}
```

### Critical Path

1. **Define capability flags** (1.5h) - Design foundation
2. **Server integration** (3-4h) - Validation logic
3. **Research Qwen API** (2h) - Blocker if unclear
4. **Database migration** (3h) - Foundation for images
5. **Client image handling** (5h) - Core feature
6. **CLI command** (3h) - User interface
5. **Server acceptance** (4h) - Communication
6. **Prompt rendering** (3h) - Format for LLM
7. **Qwen integration** (5-8h) - Variable
8. Everything else depends on steps 1-7

---

## 🧪 Testing Checklist

### Unit Tests to Write
```python
# test_image_utils.py
test_image_to_base64()
test_get_image_dimensions()
test_validate_image_valid()
test_validate_image_invalid()
test_get_mime_type()

# test_multimodal_client.py
test_chat_with_image()
test_content_blocks_format()
test_backward_compat_string()

# test_multimodal_server.py
test_server_receives_multimodal()
test_server_validates_format()
test_server_stores_content_blocks()
```

### Integration Tests
```bash
# Test 1: CLI to server
python3 client/trtllm_client.py
> //image What is this? /path/to/test.jpg
# Verify: Response about image, stored in DB

# Test 2: Backward compatibility
python3 client/trtllm_client.py
> What is 2+2?
# Verify: Works as before (string content)

# Test 3: Multiple images (Phase 3B)
> //image Compare these /img1.jpg /img2.jpg
# Verify: Both images processed

# Test 4: API compatibility
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen-3.8b",
    "messages": [{
      "role": "user",
      "content": [
        {"type": "text", "text": "What is this?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
      ]
    }]
  }'
# Verify: Correct response format
```

---

## 📁 Files to Modify/Create (Done)

### Create New
- `clients/cli/image_utils.py` - Image handling utilities
- Database migration script
- Phase 3A test suite

### Modify Existing
- `clients/cli/client.py` - Add chat_with_image()
- `clients/cli/trtllm_client.py` - Add //image command
- `clients/cli/conversation.py` - Add add_image_message()
- `server/openai_server.py` - Accept multimodal format
- `server/prompt_renderer.py` - Handle content blocks
- `server/qwen_service.py` - Integrate images
- `server/sqlite_history.py` - Store multimodal
- `README.md` - Document Phase 3A
- `NEXT_STEPS.md` - Already updated ✅

---

## ⚠️ Known Risks

### High Risk
- **Qwen API unknown**: Step 1 research determines feasibility
- **TensorRT-LLM image format**: May differ from expectations
- **Image size limits**: Unknown without testing

### Medium Risk
- Database migration on existing databases
- Backward compatibility in edge cases
- Multiple image handling complexity

### Low Risk
- Base64 encoding (standard library)
- File I/O (Python built-in)
- API format (OpenAI standard)

---

## 🎯 Success Criteria

### Phase 3A Complete When

- ✅ Single image in CLI works: `//image <text> <path>`
- ✅ Image question answered correctly by Qwen
- ✅ Content stored in database with metadata
- ✅ OpenAI format fully compatible
- ✅ Backward compatible with text-only
- ✅ All 66+ existing tests still pass
- ✅ 10+ new multimodal tests added
- ✅ Documentation updated
- ✅ Hermes can send multimodal requests

---

## 📞 Support Resources

### Documentation
- **MULTIMODAL_DESIGN.md** - Full design and architecture
- **OPENAI_COMPATIBILITY.md** - OpenAI format details
- **README.md** - Getting started

### External Resources
- OpenAI API docs for multimodal format
- Qwen 3.8B documentation
- TensorRT-LLM Qwen integration guide

### Code References
- Existing client.py for API patterns
- Existing prompt_renderer.py for format handling
- Existing conversation.py for message handling

---

## 🚀 Estimated Timeline

| Week | Focus | Hours | Cumulative |
|------|-------|-------|------------|
| **Week 1** | Research, DB, Client image handling | 10 | 10 |
| **Week 1-2** | CLI, Server, Rendering, Qwen | 15-20 | 25-30 |
| **Week 2** | Testing, Integration, Documentation | 5-7 | 30-37 |
| **Total** | **Phase 3A Complete** | **30-37h** | **±35h estimate** |

---

## ✨ Next Steps Right Now

1. Investigate non image multimodal support - qwen
2. Investigate GGUF adaptation
---

**Base project complete**
