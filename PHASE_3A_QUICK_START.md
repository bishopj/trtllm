# Phase 3A: Multimodal Image Support - Quick Start Guide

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

### Step 1: Research (2 hours)
- [ ] Find Qwen 3.8B image input documentation
- [ ] Identify TensorRT-LLM Qwen multimodal API
- [ ] Determine image format (Base64 URLs? File paths?)
- [ ] Check token limit for images
- [ ] **Document findings in MULTIMODAL_DESIGN.md**

### Step 2: Database (3 hours)
- [ ] Create migration script for new columns
- [ ] Add `content_blocks` JSON column
- [ ] Add `has_images` boolean flag
- [ ] Add `image_count` integer
- [ ] Update Message model in sqlite_history.py
- [ ] Test migration on dev database

### Step 3: Client Image Handling (5 hours)
- [ ] Create `clients/cli/image_utils.py`
  - `image_to_base64(filepath)` - Encode image
  - `get_image_dimensions(filepath)` - Get size
  - `validate_image(filepath)` - Check validity
  - `get_mime_type(filepath)` - Detect MIME type
- [ ] Update `clients/cli/conversation.py`
  - Add `add_image_message(text, image_path)` method
  - Store content_blocks format
- [ ] Update `clients/cli/client.py`
  - Add `chat_with_image(text, image_path)` method
  - Handle content as array in request
- [ ] Test with sample image

### Step 4: CLI Command (3 hours)
- [ ] Update `clients/cli/trtllm_client.py`
  - Add `//image <text> <image_path>` command
  - Parse command arguments
  - Call chat_with_image()
  - Display response
- [ ] Update help text
- [ ] Test interactively

### Step 5: Server Reception (4 hours)
- [ ] Update `server/openai_server.py`
  - Accept `message.content` as array
  - Validate multimodal format
  - Extract images and text
  - Store content_blocks
- [ ] Add validation function `validate_multimodal_content()`
- [ ] Test with curl

### Step 6: Prompt Rendering (3 hours)
- [ ] Update `server/prompt_renderer.py`
  - Handle content_blocks format
  - Extract text parts
  - Return images separately
  - Build prompt with images
- [ ] Add `extract_images_from_content()` function
- [ ] Test with sample content

### Step 7: Qwen Integration (5-8 hours) ⚠️ VARIABLE
- [ ] Update `server/qwen_service.py`
  - Add image support to generate()
  - Format images for Qwen API
  - Handle image responses
  - **This step depends on Qwen/TRT-LLM API** - May need adjustment
- [ ] Test with real Qwen call
- [ ] Handle edge cases

### Step 8: Database Storage (2 hours)
- [ ] Update `server/sqlite_history.py`
  - Store content_blocks in database
  - Track image metadata
  - Set has_images flag
  - Count images
- [ ] Test storage and retrieval

### Step 9: Testing (5 hours)
- [ ] Unit tests for image utilities
- [ ] Unit tests for content block parsing
- [ ] Integration test: CLI to server
- [ ] Test backward compatibility
- [ ] Test with various image formats/sizes

### Step 10: Documentation (2 hours)
- [ ] Update README.md with Phase 3A info
- [ ] Add image examples to usage section
- [ ] Update OPENAI_COMPATIBILITY.md
- [ ] Add Phase 3A tests to test suite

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

### Backward Compatibility

**Still works (old format):**
```json
{
  "role": "user",
  "content": "What is 2+2?"
}
```

### Critical Path

1. **Research Qwen API** (2h) - Blocker if unclear
2. **Database migration** (3h) - Foundation
3. **Client image handling** (5h) - Core feature
4. **CLI command** (3h) - User interface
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

## 📁 Files to Modify/Create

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

1. **Read MULTIMODAL_DESIGN.md** (30 min)
2. **Do Step 1 Research** (2h) - Qwen image API
3. **Report findings** - Update design doc with actual Qwen API
4. **Begin Step 2** - Database migration

---

**Start now. Phase 3A is the highest priority next step. Good luck! 🚀**
