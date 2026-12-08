# Next Steps: Phase 2 Complete → Phase 3 Roadmap

**Current State**: 80% OpenAI Compatible (Phase 2 Complete)  
**Last Updated**: 2026-12-09  
**Status**: Planning Phase 3 (Multimodal Priority)

---

## 🎯 Completed Phases

### ✅ Phase 1 (60% → 70%): Dynamic Finish Reason & Tool Role
- Accurate `finish_reason` detection (stop, length)
- Tool role message support for multi-turn workflows
- **Status**: Complete & Verified

### ✅ Phase 2 (70% → 80%): Tool Calling
- Tool definitions parsing and validation
- Tool call parsing from LLM responses
- OpenAI-compatible `tool_calls` array format
- Multi-turn tool workflows
- Rich/Markdown terminal rendering
- Pretty-print toggle for display modes
- **Status**: Complete & Verified (66+ test cases)

---

## 🚀 Phase 3 Roadmap (New Priority Order)

---

## Phase 3A: Multimodal Image Input (🔴 HIGHEST PRIORITY)

**Goal**: Support images in multimodal messages  
**OpenAI Compatibility**: Accept `message.content` as array of text/image blocks  
**Client Capability**: Accept and encode local image files as Base64  
**Server Capability**: Accept and pass images to Qwen multimodal backend  
**Effort**: 38-43 hours (revised with capability management)  
**Done When**: User can ask questions about a single local image

### Includes: Model Capability Management System
- Track model capabilities in YAML config
- Server checks capabilities before processing
- Graceful rejection of unsupported features
- Support for future capabilities (image generation, video analysis, etc.)
- **Effort**: 4.5-5.5 hours (integrated with Phase 3A)

### Why Phase 3A is Priority 1

1. **High Business Value**: Multimodal is differentiator (e.g., analyze documents, images)
2. **Qwen Capability**: Qwen 3.8B natively supports multimodal in TensorRT-LLM
3. **Incremental**: Build on existing architecture (no major refactoring)
4. **Prerequisite**: Needed before web client (web will use same code paths)
5. **Market Demand**: Image understanding increasingly important for AI apps

### Key Deliverables

- OpenAI-compatible multimodal format support
- Base64 image encoding in client
- Database schema updates (backward compatible)
- Qwen integration for image processing
- CLI command: `//image <text> <image_path>`
- Batch prompt testing with images

### Implementation Timeline

| Week | Tasks | Hours |
|------|-------|-------|
| Week 1 | Capability schema (1.5h), server integration (3-4h), Qwen research (2h), DB migration (3h), client encoding (5h) | 14.5-16.5h |
| Week 2 | Server parsing (4h), prompt renderer (3h), Qwen integration (5-8h), storage (2h), testing (5h) | 19-22h |
| Week 3 | Documentation (2h), cleanup & final testing | 2h |
| **Total** | **Phase 3A Complete** | **35.5-40.5h** |

**Note**: Previous estimate was 25-35h; capability management adds 4.5-5.5h  
**New timeline: ~2.5 weeks (vs 1.5-2 weeks)**

### Acceptance Criteria

- ✅ Single image upload works from CLI
- ✅ Image questions answered correctly
- ✅ OpenAI format fully compatible
- ✅ Backward compatible with text-only
- ✅ Database properly stores image metadata
- ✅ Model capability management system working
- ✅ Requests for unsupported capabilities rejected gracefully
- ✅ All 66+ existing tests still pass
- ✅ 15+ new multimodal tests added (including capability tests)

---

## Phase 3B: Multiple Images (🟡 MEDIUM PRIORITY)

**Goal**: Compare images, multiple references  
**OpenAI Compatibility**: Multiple `image_url` blocks in one message  
**Client Capability**: Accept multiple image files  
**Server Capability**: Pass multiple images in single request  
**Effort**: 10-15 hours  
**Done When**: User can compare two or more images

### Key Deliverables

- Multi-image message support
- Image comparison prompts
- Conversation handling for multiple images
- Updated database tracking (image count)

### Implementation Timeline

| Phase | Duration |
|-------|----------|
| After Phase 3A complete | 10-15 hours |

### Acceptance Criteria

- ✅ Multiple images in single request
- ✅ Image comparison works correctly
- ✅ All Phase 3A tests still pass
- ✅ Database tracks image count properly

---

## Phase 3C: Web Client (🟢 MEDIUM PRIORITY - Previously 3A)

**Goal**: Browser-based chat interface with image upload  
**Effort**: 20-30 hours  
**Done When**: User can chat and upload images in browser

### Why Moved to Phase 3C

- Phase 3A multimodal is higher priority
- Same response_handler and tool_display modules reusable
- Web client benefits from solid multimodal foundation
- Can proceed in parallel after Phase 3A starts

### Key Deliverables

- Browser-based chat UI
- Image upload widget
- Real-time updates (WebSocket or polling)
- Full markdown/LaTeX rendering
- Reuses existing response_handler, tool_display modules

### Implementation Timeline

| Phase | Duration |
|-------|----------|
| After Phase 3A solid | 20-30 hours |

---

## 🏳️ Phase 4: Streaming (DEFERRED - 🟢 LOW PRIORITY)

**Status**: Deferred to Phase 4  
**Reason**: Core functionality complete without it; not critical for inference  
**Effort**: 10-12 hours (if business needs demand)  
**When**: Only implement if token-by-token streaming requested

### Why Deferred

- TensorRT-LLM generates full response before returning
- Requires significant async buffering architecture
- Not needed for single-turn or multi-turn inference
- Can be added anytime without breaking changes
- Lower business priority than multimodal

---

## 📋 Summary Table

| Phase | Feature | Priority | Hours | Status | Done When |
|-------|---------|----------|-------|--------|-----------|
| 1 | Dynamic Finish Reason | ✅ Done | 3-4 | Complete | - |
| 1 | Tool Role Support | ✅ Done | 3-4 | Complete | - |
| 2 | Tool Calling | ✅ Done | 7-9 | Complete | - |
| 2 | Rich Rendering | ✅ Done | 5-8 | Complete | - |
| **3A** | **Model Capabilities** | 🔴 | **4.5-5.5** | **Planning** | **Capability checking works** |
| **3A** | **Multimodal Images** | 🔴 | **35-40** | **Planning** | **Single image Q&A** |
| **3B** | **Multiple Images** | 🟡 | **10-15** | **Planned** | **Image comparison** |
| **3C** | **Web Client** | 🟡 | **20-30** | **Planned** | **Browser chat+images** |
| 4 | Streaming | 🏳️ | 10-12 | Deferred | If requested |

---

## 📚 Documentation

### Completed Documentation
- ✅ README.md - Project overview, quick start, usage examples
- ✅ OPENAI_COMPATIBILITY.md - Feature matrix (80% complete)
- ✅ ROADMAP.md - Project roadmap and next steps
- ✅ PHASE2_FINAL_STATUS.md - Phase 2 completion details
- ✅ ARCHITECTURE_RESPONSE_HANDLING.md - Response pipeline design
- ✅ TOOL_CALL_WORKFLOW.md - Tool calling concepts and examples

### New for Phase 3A
- 📄 MULTIMODAL_DESIGN.md - Comprehensive design document
  - Architecture overview
  - OpenAI format specification
  - Data model changes
  - Implementation details (client & server)
  - **Model Capability Management System** (NEW)
    - YAML capability flags
    - Server-side capability checking
    - OpenAI-compatible error responses
    - Extensible design for future capabilities
  - Testing strategy
  - Backward compatibility approach
  - Hermes integration strategy

- 📄 PHASE_3A_QUICK_START.md - 10-step implementation guide
  - Step 0A: Capability YAML schema (1.5h)
  - Step 0B: Server capability integration (3-4h)
  - Steps 1-10: Image support implementation
  - Revised timeline: 38.5-42.5h (includes capability management)

---

## 🎓 Key Questions Answered

### Q: Why multimodal instead of web client first?

**A: Strategic reasons:**
- Multimodal is unique value add (not just UI improvement)
- Qwen natively supports it in TRT-LLM
- Web client will benefit from solid multimodal foundation
- Can be done in parallel after multimodal starts
- Higher business impact
- Market demand for image understanding

### Q: What about models that don't support all capabilities?

**A: Model Capability Management System (Phase 3A):**
- Track capabilities in YAML config (tool_calling, multimodal, etc.)
- Server checks capabilities before processing requests
- Gracefully reject unsupported features with OpenAI-compatible error
- Extensible for future capabilities (image generation, video analysis, etc.)
- Example: Phi model marked as text-only → multimodal requests rejected

### Q: How does this affect Hermes integration?

**A: Hermes compatibility maintained:**
- Server accepts OpenAI multimodal format
- Hermes can send multimodal requests
- Server passes through to Qwen
- Response format unchanged
- Fully backward compatible

### Q: What about the web client?

**A: Still happening, just later:**
- Phase 3C (after multimodal solid)
- Will reuse response_handler and tool_display modules
- Benefits from multimodal foundation
- Can proceed in parallel after Phase 3A starts

### Q: Is streaming still planned?

**A: Deferred to Phase 4:**
- Low priority (core functionality complete)
- Only implement if business needs demand
- Requires significant architecture changes
- Can be added anytime without breaking changes

### Q: How is this different from streaming?

**A: Completely different priorities:**
- **Streaming**: Token-by-token display (cosmetic, complex)
- **Multimodal**: Image understanding (functional, high value)

---

## 🔄 Getting Started with Phase 3A

### Prerequisites
1. ✅ Understand OpenAI multimodal format (see MULTIMODAL_DESIGN.md)
2. ✅ Research Qwen 3.8B image input in TensorRT-LLM docs
3. ✅ Plan database migration strategy
4. ✅ Identify image storage approach

### First Steps
1. Review MULTIMODAL_DESIGN.md (all sections)
2. Research: How does Qwen 3.8B accept images in TensorRT-LLM?
3. Create implementation checklist
4. Set up test framework for multimodal
5. Begin Phase 3A implementation

### Key Files to Modify
- `clients/cli/client.py` - Add multimodal support
- `clients/cli/trtllm_client.py` - Add //image command
- `clients/cli/conversation.py` - Handle content blocks
- `server/openai_server.py` - Accept multimodal format
- `server/prompt_renderer.py` - Process content blocks
- `server/qwen_service.py` - Integrate image handling
- `server/sqlite_history.py` - Store multimodal content

### New Files to Create
- `clients/cli/image_utils.py` - Image encoding/utilities
- Database migration scripts
- Multimodal test suite

---

## 🚀 Why This Roadmap

| Previous | New | Reason |
|----------|-----|--------|
| 3A: Web Client | 3A: Multimodal | Higher business value, unique differentiator |
| 3B: Streaming | 3B: Multiple Images | Continuation of Phase 3A, build on foundation |
| 3C: Unclear | 3C: Web Client | Deferred but still happening; will benefit from multimodal |
| 4: TBD | 4: Streaming | Low priority; core functionality complete |

**Key Principle**: Phase 3A multimodal support is prerequisite for web client (web needs same multimodal code paths).

---

## ✨ What's Next


## ✨ What's Next

1. **Review MULTIMODAL_DESIGN.md** thoroughly
2. **Research Qwen 3.8B image support** in TensorRT-LLM
3. **Begin Phase 3A implementation** (25-35 hours)
4. **Parallel: Start planning web client** (Phase 3C)

---

## 📞 For Questions

See **MULTIMODAL_DESIGN.md** for:
- Complete architecture details
- OpenAI format specification
- Implementation code examples
- Testing strategy
- Backward compatibility approach
- Hermes integration strategy

---

## 📊 Current Metrics

| Metric | Phase 1 | Phase 2 | Current | Phase 3A Goal |
|--------|---------|---------|---------|---------------|
| OpenAI Compatibility | 70% | 80% | 80% | 85%+ |
| Test Cases | 10+ | 66+ | 66+ | 80+ |
| Features | 2 | 4 | 4 | 5+ |
| Code Quality | Good | Excellent | Excellent | Maintained |

---

**Happy coding! Phase 3A is the next exciting frontier. 🚀**
