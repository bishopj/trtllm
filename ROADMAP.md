# TRTLLM Project Roadmap

**Current Status**: Phase 2 Complete (80% OpenAI Compatible)  
**Last Updated**: 2026-12-08  
**Next Phase**: Phase 3 - Streaming Support (optional)

---

## 🎯 Current State (80% Compatible)

### ✅ Completed Phases

**Phase 1: Finish Reason & Tool Roles (60% → 70%)**
- Dynamic `finish_reason` detection (`stop`, `length`)
- `tool` role message support for multi-turn workflows
- Full backward compatibility with non-tool requests

**Phase 2: Tool Calling (70% → 80%)**
- Tool definitions parsing and validation (`tools` parameter)
- Tool context injection into LLM prompts
- Tool call parsing from LLM responses
- OpenAI-compatible `tool_calls` array format
- Multi-turn tool workflows with tool results
- Rich/Markdown CLI rendering for all response types
- Thinking block extraction and display (including malformed blocks)
- Python 3.10+ compatibility fixes

### Core Functionality
- ✅ POST `/v1/chat/completions` - Full OpenAI format
- ✅ GET `/v1/models` - Lists available models
- ✅ Message handling (user, assistant, system, tool roles)
- ✅ Thinking block extraction and repair
- ✅ Tool definitions and tool call detection
- ✅ Multi-turn conversations with persistence
- ✅ Special character sanitization in user input
- ✅ Interactive and batch modes in CLI

### CLI Features
- ✅ Interactive mode (single prompts)
- ✅ Batch mode (`--prompts` flag for reproducible testing)
- ✅ Thinking block extraction with blue box display
- ✅ Tool call detection with parameter display
- ✅ Markdown rendering with Rich library
- ✅ Pretty-print mode toggle (`//pp on|off`)
- ✅ Tool result submission (`//tool_result CALL_ID RESULT`)

---

## 🔄 Planned Phases

### Phase 3: SSE Streaming Support (80% → 85%) - 🏳️ DEFERRED

**Rationale for Deferral:**
- Currently all endpoints are synchronous
- Streaming requires significant architectural changes
- Server-side: Implement SSE event streaming
- Client-side: Stream token collection and display
- TensorRT-LLM supports streaming but requires response buffering
- Not critical for core functionality; can be added later
- Deferred until business requirements justify the effort

**What Would Be Included:**
- Implement `stream: true` parameter support
- Server-Sent Events (SSE) response format
- Token-by-token streaming
- Streaming tool call detection
- Streaming finish_reason in delta objects
- Client-side stream aggregation and display

**Estimated Effort**: 10-12 hours if prioritized

---

### Phase 3A: Web Client (Alternative Priority)

**What This Delivers:**
- Browser-based UI for chat
- Uses same response_handler and tool_display modules as CLI
- RESTful proxy between browser and inference server
- Real-time WebSocket or polling updates
- Tool calling UI with parameter visualization

**Current Status:**
- Architecture designed (modular, reusable components)
- CLI client serves as reference implementation
- Backend infrastructure ready

**Timeline**: 20-30 hours estimated

---

## 📊 OpenAI Compatibility Matrix

### Fully Compatible (✅)
- Basic chat completions
- Messages format (user/assistant/system)
- Sampling parameters (temperature, top_p, max_tokens)
- Model parameter
- Thinking/reasoning features
- Tool definitions and tool call responses
- Conversation headers (X-User-Id, X-Conversation-Id)

### Partially Compatible (⚠️)
- System role (supported in rendering, not structured in messages)
- finish_reason (can distinguish stop/length/tool_calls)
- response_format (accepted but ignored)

### Not Compatible (❌)
- **SSE Streaming** (`stream: true`) - Deferred to Phase 3
- **Batch Endpoints** - Separate batch processing endpoint (not planned)
- **Embeddings** - Embedding generation service (not planned)
- Token usage statistics (available on request, not in standard response)
- Response format specifications (JSON mode)
- Seed for reproducibility
- Frequency/presence penalty (use repetition_penalty instead)

### What "Batch Endpoints" and "Embeddings" Mean

**Batch Endpoints:**
- OpenAI's `/v1/batch` API for asynchronous batch processing
- Accepts a file of multiple requests
- Returns results when processing completes (can take hours)
- Lower cost than synchronous requests
- Use case: Processing hundreds of prompts overnight
- **Status**: Not required for inference; deferred indefinitely

**Embeddings:**
- `/v1/embeddings` endpoint for text vectorization
- Converts text to fixed-size vector representation
- Used for semantic search, clustering, similarity
- Requires separate embedding model
- Use case: Vector databases, retrieval-augmented generation (RAG)
- **Status**: Out of scope; different model type (encoder, not decoder)

---

## 🛠️ Implementation Quality

### Testing
- 66+ unit tests (100% passing)
- 7 manual functional tests (100% passing)
- Comprehensive tool calling scenarios
- Edge case coverage (unicode, whitespace, empty params)
- Backward compatibility verified

### Documentation
- API compatibility matrix
- Architecture documentation (response handling pipeline)
- Tool calling workflow guide
- Database schema documentation
- Setup and deployment guides
- CLI usage examples

### Code Quality
- Modular architecture (separation of concerns)
- Reusable components (CLI and future web client)
- Type annotations (Python 3.10+ compatible)
- Error handling and validation
- Comprehensive logging

### Git History
- 50+ commits with clear messages
- Phase-based organization
- Detailed changelogs
- Technical documentation for each phase

---

## 🚀 Next Steps (Recommended Priority)

### High Priority (If needed immediately)
1. **Phase 3A: Web Client** (20-30 hours)
   - Browser-based UI for inference
   - WebSocket or polling for real-time updates
   - Reuses existing response_handler and tool_display modules
   - Recommended if you need a web interface

### Medium Priority (If requested)
1. **Tool Execution Backend** (15-20 hours)
   - Actually invoke tools instead of just showing requests
   - Requires decision: who executes? (client vs. server vs. middle-tier)
   - Important for autonomous agent workflows

2. **API Authentication** (5-10 hours)
   - API key validation
   - Rate limiting per key
   - Usage tracking

3. **Multi-Model Support** (10-15 hours)
   - Support multiple models simultaneously
   - Model selection in requests
   - Resource allocation between models

### Low Priority (Future enhancements)
1. **Phase 3: SSE Streaming** (10-12 hours)
   - Token-by-token streaming
   - Requires client UI changes
   - Beneficial for UX but not critical

2. **Cost Tracking** (5-8 hours)
   - Per-request cost calculation
   - Per-user billing
   - Usage analytics

3. **LaTeX Rendering** (5-10 hours)
   - Terminal LaTeX display (challenging)
   - Or export to LaTeX for separate rendering
   - Low priority for inference server

4. **Batch Endpoints** (Indefinite)
   - Not required for core functionality
   - Would require async job queue
   - Deferred indefinitely

---

## 📋 Known Limitations & Workarounds

### Limitation: Streaming Not Supported
**Workaround:** Use synchronous requests, collect full response
**Timeline:** Available in Phase 3 if prioritized

### Limitation: Batch Endpoints Not Available
**Workaround:** Loop over requests, make parallel calls
**Timeline:** Not planned; use external job queue if needed

### Limitation: No Embeddings Endpoint
**Workaround:** Use separate embedding service or model
**Timeline:** Out of scope; different model requirement

### Limitation: Token Usage Not Returned
**Workaround:** Use TensorRT-LLM's internal token counts if available
**Timeline:** Can be added to response if needed

---

## 🔍 Architecture Notes

### Modular Design
The CLI and future web client share:
- `response_handler.py` - Parse and dispatch responses
- `tool_display.py` - Format tool calls
- `renderer.py` - Render markdown and thinking blocks

This separation enables:
- Multiple UI implementations (CLI, web, mobile)
- Easy testing of parsing logic
- Reusable components for different clients

### Thinking Block Handling
- Properly extracts complete `<think>...</think>` blocks
- Handles malformed blocks (missing opening or closing tags)
- Repairs blocks before storing in conversation history
- Server-side jinja template sometimes emits only closing tag

### Tool Call Workflow
1. Client sends tool definitions
2. Server injects into system prompt
3. LLM generates tool calls in response
4. Server parses and formats tool_calls array
5. Client displays tool request to user
6. User provides tool result
7. Client submits result as message
8. LLM generates final response

---

## 📚 Documentation Index

### Getting Started
- **README.md** - Project overview and quick start
- **PHASE2_FINAL_STATUS.md** - Current completion status

### Architecture & Design
- **ARCHITECTURE_RESPONSE_HANDLING.md** - Response pipeline design
- **TOOL_CALL_WORKFLOW.md** - Understanding tool call flows
- **PYTHON_312_SYNTAX_FIX.md** - Type hint compatibility

### Implementation Details
- **OPENAI_COMPATIBILITY.md** - Full OpenAI API compatibility
- **DATA_STORAGE_GUIDE.md** - Database schema
- **CLI_TOOL_SUPPORT.md** - CLI tool calling examples

### Deployment & Operations
- **Setup sections in README.md** - Installation instructions
- **scripts/** - Automation for dev and production

---

## 🤝 Contributing

When working on new features:
1. Update relevant documentation first
2. Write tests before implementation
3. Ensure backward compatibility
4. Run full test suite before commit
5. Update ROADMAP.md with new priorities
6. Document architectural decisions

---

## 📞 Questions?

- **Architecture questions?** See ARCHITECTURE_RESPONSE_HANDLING.md
- **Tool calling confusion?** See TOOL_CALL_WORKFLOW.md
- **OpenAI compatibility?** See OPENAI_COMPATIBILITY.md
- **Setup issues?** See README.md Setup section
- **Code questions?** Check source code comments and docstrings
