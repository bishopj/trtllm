# TRTLLM - OpenAI-Compatible TensorRT-LLM Service

A production-ready OpenAI-compatible API server for TensorRT-LLM inference with a conversational CLI client. Designed for efficient deployment on DGXOS/Spark machines with comprehensive tool calling support.

**Current OpenAI Compatibility:** 80% (Phases 1-2 Complete)  
**Last Updated:** 2026-12-12
**Phase 3A:** Multimodal image input implemented; [verification and follow-up](PHASE_3A_CURRENT_STATUS.md)

---

## 🎯 Project Overview

TRTLLM provides a robust, OpenAI-compatible inference server that:
- Runs instruction-tuned language models efficiently using TensorRT-LLM
- Exposes an OpenAI-compatible `/v1/chat/completions` API
- Supports advanced features like tool calling, role-based messages, and streaming
- Maintains conversation history with SQLite persistence
- Includes both CLI and programmatic clients for easy integration

### Quick Start

```bash
# Clone the repository
git clone https://github.com/bishopj/trtllm.git
cd trtllm

# Configure environment (see Setup section below)
export TRTLLM_SERVER_URL="http://localhost:8000"
export TRTLLM_MODEL="qwen-3.8b"

# Start the server (runs in Docker container)
./scripts/dev-start-server.sh

# In another terminal, run the CLI client
python3 client/trtllm_client.py
```

---

## 📋 Components

### Server (`server/`)
- **server.py** - Main OpenAI-compatible HTTP server (Flask-based)
- **openai_server.py** - OpenAI API endpoint implementation
- **prompt_renderer.py** - Converts OpenAI messages to LLM prompt format
- **trtllm_service.py** - TensorRT-LLM model inference wrapper
- **conversation.py** - Conversation history management and persistence

### Client (`client/`)
- **trtllm_client.py** - Interactive CLI conversational client
- **create_message.py** - Helper for constructing complex messages (including tool calls)
- **config.py** - Configuration management
- **chat.py** - OpenAI-compatible chat interface

### Infrastructure
- **container/** - Docker configuration for containerized deployment
- **scripts/** - Start/stop/log helper scripts (both dev and production variants)
- **configs/** - Configuration files and templates
- **data/** - SQLite database storage (automatically created)
- **tests/** - Comprehensive test suites for all features

### Documentation
- **PHASE1_COMPLETION_SUMMARY.md** - Phase 1 (60% → 70%) achievements
- **PHASE2_PROGRESS.md** - Phase 2 (70% → 80%) implementation details
- **OPENAI_COMPATIBILITY.md** - Full feature compatibility matrix

---

## 🚀 Current Features (80% OpenAI Compatible)

### Core API ✅
- `POST /v1/chat/completions` - Full OpenAI chat completion endpoint
- `GET /v1/models` - List available models
- OpenAI-compatible request/response format

### Message Handling ✅
- Multiple message roles: `user`, `assistant`, `system`, `tool`
- Message persistence across conversation turns
- Thinking block extraction and repair for deeper reasoning
- Special character sanitization in user input

### Advanced Features ✅

**Phase 1 (60% → 70%)**
- Dynamic `finish_reason` detection (`stop`, `length`)
- Tool role message support for multi-turn workflows
- Accurate response termination detection

**Phase 2 (70% → 80%) - Tool Calling**
- Tool definitions in requests (`tools` parameter)
- Tool context injection into LLM prompts
- Tool call parsing from LLM responses
- OpenAI-compatible `tool_calls` array format
- `finish_reason='tool_calls'` detection
- Multi-turn tool workflows (tool results in messages)
- Complex nested JSON parameter support
- Full backward compatibility with non-tool requests

### Not Yet Implemented
- SSE streaming (`stream: true` parameter) - **🏳️ DEFERRED to Phase 3** (requires significant architectural changes)
- Batch endpoints - Not required for core inference
- Embeddings - Separate model type requirement

---

## 🏗️ CLI Architecture (Modular Design)

The CLI client uses a modular, extensible architecture suitable for both CLI and future web clients:

**Response Pipeline:**
1. **client.py** - Sends requests, returns `LLMResponse` object
2. **response_handler.py** - Parses responses, dispatches by `finish_reason`
3. **tool_display.py** / **rich_tool_display.py** - Formats and displays tool calls (separate from rendering)
4. **renderer.py** / **rich_renderer.py** - Renders answers, thinking, truncated responses

**Rendering Modes:**
- **Plain Text (Default)** - `renderer.py` and `tool_display.py` - Clean, simple output for scripts
- **Rich (Enhanced)** - `rich_renderer.py` and `rich_tool_display.py` - Styled panels, colors, markdown
  - Set `TRTLLM_USE_RICH=true` (default) to enable Rich rendering
  - Set `TRTLLM_USE_RICH=false` to use plain text
  - Automatic fallback to plain text if Rich unavailable

**Key Design Patterns:**
- Separation of concerns: parsing, handling, displaying are distinct
- Extensible: Register handlers for new finish_reason types
- Reusable: Web server can use same response_handler and tool_display modules
- Testable: Each module can be tested independently
- Swappable renderers: Both plain text and Rich versions available

**Example: Tool Call Display (Rich Mode)**

When `finish_reason = "tool_calls"`, the Rich pipeline produces:

```
╭────────────────── 🤔 LLM THINKING ───────────────────╮
│ The user is asking about the weather. I have a       │
│ get_weather tool that can provide this information. │
╰───────────────────────────────────────────────────────╯

🔧 TOOL CALLS REQUESTED
════════════════════════════════════════

 [1] get_weather
 Call ID: call_0
 Arguments:
   {
     "location": "San Francisco, CA",
     "unit": "fahrenheit"
   }

📝 NEXT STEPS
════════════════════════════════════════

To provide a result for get_weather(call_0):
//tool_result call_0 <result>
```

See **PHASE_2_IMPROVEMENTS.md** for detailed architecture and **ARCHITECTURE_RESPONSE_HANDLING.md** for design documentation.

---

## 🔧 Setup & Installation

### Prerequisites
- Python 3.8+
- Docker (for containerized deployment)
- TensorRT-LLM 0.5.0+ (included in container)
- SQLite3

### Installation Steps

1. **Clone the Repository**
   ```bash
   git clone https://github.com/bishopj/trtllm.git
   cd trtllm
   ```

2. **Configure Environment**
   ```bash
   # Create or edit .env file
   cat > .env << 'EOF'
   # Server Configuration
   TRTLLM_SERVER_URL=http://localhost:8000
   TRTLLM_MODEL=qwen-3.8b
   TRTLLM_MAX_TOKENS=4096
   TRTLLM_TEMPERATURE=0.7
   
   # API Configuration
   TRTLLM_API_KEY=optional-api-key
   TRTLLM_PORT=8000
   
   # Conversation Management
   TRTLLM_PERSIST_CONVERSATIONS=true
   TRTLLM_DB_PATH=./data/conversations.db
   EOF
   ```

3. **Build Docker Container**
   ```bash
   cd container
   docker build -t trtllm:latest .
   cd ..
   ```

4. **Start the Server**
   ```bash
   # Development mode (interactive, debuggable)
   ./scripts/dev-start-server.sh
   
   # Production mode (background)
   ./scripts/start-server.sh
   ```

5. **Verify Server is Running**
   ```bash
   curl http://localhost:8000/v1/models
   # Should return: {"data": [{"id": "qwen-3.8b", ...}]}
   ```

6. **Run the CLI Client**
   ```bash
   # In a new terminal
   python3 client/trtllm_client.py
   ```

### Database Initialization
- SQLite database automatically creates tables on first server run
- Conversation history stored in `data/conversations.db`
- No manual migrations required

---

## 📚 Usage Examples

### Basic CLI Chat
```bash
$ python3 client/trtllm_client.py
Server: qwen-3.8b ready
You: What is the capital of France?
Assistant: The capital of France is Paris, known for the Eiffel Tower...
```

### CLI images and conversations

From the project root, start the interactive client:

```bash
cd clients/cli
python3 trtllm_client.py
```

```text
> //image What is in this picture? photo2.jpeg
> What color was its tail?
> //history-images on
> //history-images off
> //new-chat
```

`//image` sends a local image with the question; the last space-separated
argument is the image path. Supported extensions are `.jpg`, `.jpeg`, `.png`,
`.gif`, and `.webp`; the client limit is 20 MB.

By default, when the next user message is added, the client replaces earlier
image blocks in its in-memory conversation with text such as
`[image: photo2.jpeg]`. The text of the question and the assistant's answer
remain in the history. The model cannot re-examine a replaced image; send it
again if it needs to inspect new details.

Use `//history-images on` to retain and resend earlier images in subsequent
requests, or `//history-images off` to replace them when the next user message
is added. An image already replaced by a placeholder cannot be restored by
turning the option on. Set `TRTLLM_KEEP_HISTORY_IMAGES=true` before starting
the client to enable resending by default; it defaults to false. Resending
increases processing and context usage, and the configured server limit counts
images across the entire request history (currently 8 in `configs/qwen38.yaml`).

`//new-chat` starts a new server conversation and clears the client's current
message history without restarting the client. It preserves any configured
system prompt and the image-history setting; it does not delete the previous
server conversation.

The placeholder policy applies to the **client's in-memory history**, not to
server persistence: the server records the messages sent in each successful
conversation request, including image data sent on the original turn. See
[Data Storage Guide](DATA_STORAGE_GUIDE.md) for storage details.

### Chat with Tool Definitions
```python
from client.trtllm_client import TRTLLMClient

client = TRTLLMClient()
response = client.chat(
    messages=[{"role": "user", "content": "What's the weather?"}],
    tools=[
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get weather for a location",
                "parameters": {
                    "type": "object",
                    "properties": {"location": {"type": "string"}},
                    "required": ["location"]
                }
            }
        }
    ]
)

# If LLM decides to use the tool:
if response.choices[0].finish_reason == "tool_calls":
    for tool_call in response.choices[0].message.tool_calls:
        print(f"Tool: {tool_call.function.name}")
        print(f"Args: {tool_call.function.arguments}")
```

### Multi-Turn Tool Workflow
```python
# Turn 1: Request with tool definitions
response1 = client.chat(
    messages=[{"role": "user", "content": "Get weather for SF"}],
    tools=[weather_tool]
)

# Turn 2: Add tool result
messages = [
    {"role": "user", "content": "Get weather for SF"},
    response1.choices[0].message,
    {
        "role": "tool",
        "tool_call_id": response1.choices[0].message.tool_calls[0].id,
        "content": "72°F, sunny"
    }
]

# Turn 3: Continue conversation with tool result
response2 = client.chat(messages=messages)
```

### CLI Client with Tool Definitions
```bash
# Interactive mode (keyboard input)
$ python3 client/trtllm_client.py

> What's the weather in San Francisco?
[with 1 tool(s)]

(Server responds with tool call)

> //tool_result call_0 72°F and sunny
(Next turn includes tool result, LLM generates answer)
```

### Batch Mode: Testing with Prompts File
```bash
# Run pre-defined prompts with tool definitions
$ python3 client/trtllm_client.py --prompts client/prompts/test_prompts_example2.json

Loaded 7 prompts from client/prompts/test_prompts_example2.json

> Solve for x in the equation x + 5 = 10
Assistant: x = 5

> What is the weather like in San Francisco?
[with 1 tool(s)]
Response ended with finish_reason: tool_calls
Response includes 1 tool call(s)

(No answer shown - waiting for tool result)

> Search for information about machine learning...
[with 2 tool(s)]
Response ended with finish_reason: tool_calls
Response includes 2 tool call(s)
```

**Prompts File Format** - supports tool definitions and testing:
```json
[
  {"prompt": "What is 2+2?"},
  {
    "prompt": "What is the weather in San Francisco?",
    "tools": [
      {
        "type": "function",
        "function": {
          "name": "get_weather",
          "description": "Get current weather for a location",
          "parameters": {
            "type": "object",
            "properties": {"location": {"type": "string"}},
            "required": ["location"]
          }
        }
      }
    ]
  }
]
```

For detailed tool calling workflow explanation, see **TOOL_CALL_WORKFLOW.md** and **TOOL_CALLING_TESTS.md**.

### Create Complex Messages
```bash
# Using the CLI tool helper
python3 client/create_message.py --role tool --tool-call-id call_1 --content "72°F"
```

---

## 🧪 Testing

### Run All Tests
```bash
# Unit tests (quick)
python3 -m pytest tests/test_tool_calls_unittest.py -v

# Integration tests
python3 -m pytest tests/test_tool_calls_integration.py -v

# All tests
python3 -m pytest tests/ -v
```

### Test Coverage
- **Unit Tests:** 10+ quick-pass validation tests
- **Integration Tests:** 6 comprehensive scenarios
- **Total:** 66+ test cases covering:
  - Tool definition parsing
  - Tool call parsing and formatting
  - Multi-turn workflows
  - Edge cases (unicode, whitespace, empty params)
  - Backward compatibility
  - Error handling

---

## 📊 Architecture

### Server Flow
```
Client Request
    ↓
Flask Endpoint (/v1/chat/completions)
    ↓
Request Validation & Tool Processing
    ├─ Parse tool definitions
    └─ Inject into system prompt
    ↓
Prompt Rendering (OpenAI to TensorRT format)
    ↓
TensorRT-LLM Inference
    ↓
Response Parsing
    ├─ Extract thinking blocks (if present)
    ├─ Parse tool calls (if present)
    └─ Set finish_reason
    ↓
Conversation Persistence
    ├─ Store messages
    ├─ Store tool calls
    └─ Store thinking blocks
    ↓
OpenAI-Compatible Response
    ↓
Client
```

### Database Schema
```
conversations
├── id (integer, primary key)
├── user_id (string, default: "anonymous")
├── timestamp (datetime)
├── messages (json)
└── metadata (json)

Message Structure:
{
    "role": "user|assistant|system|tool",
    "content": "message text",
    "tool_calls": [...],      // Only for assistant role
    "tool_call_id": "...",    // Only for tool role
    "thinking": "..."         // Only for assistant with thinking
}
```

---

## 🔄 Development Workflow

### For Development with VS Code
```bash
# Start dev container (keeps context between server restarts)
./scripts/dev-start-server.sh

# In VS Code, attach debugger to container
# Server restarts keep your dev session context

# Stop server (keeps container running)
./scripts/dev-stop-server.sh

# View logs
./scripts/dev-logs-server.sh
```

### For Production Deployment
```bash
# Start server in background
./scripts/start-server.sh

# View logs
tail -f logs/server.log

# Stop server
./scripts/stop-server.sh
```

### Code Structure
- **server/** - Main server implementation (do not modify container)
- **client/** - CLI client (can be run on any machine)
- **tests/** - Test suites (run locally before deployment)
- **container/** - Docker configuration (rebuild after Dockerfile changes)

---

## 🐛 Troubleshooting

### Server Won't Start
```bash
# Check if port 8000 is in use
lsof -i :8000

# Check server logs
./scripts/dev-logs-server.sh

# Verify Docker image exists
docker images | grep trtllm
```

### Client Can't Connect
```bash
# Check server is running
curl http://localhost:8000/v1/models

# Verify TRTLLM_SERVER_URL is set
echo $TRTLLM_SERVER_URL

# Check firewall/network connectivity
ping localhost
```

### Database Issues
```bash
# Database is auto-created, but to reset:
rm data/conversations.db

# Restart server to recreate
./scripts/dev-start-server.sh
```

---

## 📈 Compatibility Matrix

| Feature | Status | Phase | Notes |
|---------|--------|-------|-------|
| POST /v1/chat/completions | ✅ | - | Full OpenAI format |
| GET /v1/models | ✅ | - | Lists available models |
| Accurate finish_reason | ✅ | - | stop, length, tool_calls |
| Tool role support | ✅ | 1 | Multi-turn workflows |
| Tool definitions | ✅ | 2 | tools parameter support |
| Tool call parsing | ✅ | 2 | Extracts from responses |
| tool_calls format | ✅ | 2 | OpenAI-compatible array |
| Rich/Markdown CLI | ✅ | 2 | Enhanced terminal display |
| SSE Streaming | 🏳️ | 3 | Deferred - not critical |
| Batch Endpoints | 🏳️ | - | Not required |
| Embeddings | 🏳️ | - | Different model type |

**Overall Compatibility: 80%**

---

## 📝 Recent Changes (Phase 1 & 2)

### Phase 1: Finish Reason & Tool Roles (60% → 70%)
- Implemented dynamic `finish_reason` detection
- Added support for `tool` role in messages
- Full backward compatibility verified
- 10+ unit tests added

### Phase 2: Tool Calling (70% → 80%)
- Tool definitions parsing and validation
- Tool context injection into prompts
- Tool call parsing from LLM responses
- OpenAI-compatible `tool_calls` array
- Multi-turn tool workflow support
- 66+ test cases (100% passing)

---

## 🚀 Next Steps / Roadmap

### Phase 3A: Multimodal Image Input
- CLI `//image` command and OpenAI-compatible content blocks
- Server capability validation and prompt rendering
- TensorRT-LLM Qwen `multi_modal_data` image inputs
- SQLite stores message content, including image blocks; separate image metadata
  fields are not populated by the HTTP server
- Live text and single-image API smoke tests passed; further verification remains

### Web Client (Optional Future Work)
- Browser-based chat interface with real-time updates
- Reuse existing response handling and tool display modules

### Phase 3: SSE Streaming (Alternative - 🏳️ DEFERRED)
- Implement `stream: true` parameter support
- Server-Sent Events response format
- Streaming tool calls parsing
- Streaming finish_reason detection
- **Why deferred:** Requires significant architectural changes (async buffering, event streaming). Core functionality complete without it. Prioritize based on business needs.

### Future Enhancements
- Actual tool execution backend (currently shows requests only)
- API key authentication and rate limiting
- Multi-model support
- Cost tracking for tool calls
- Batch operations (asynchronous job queue)

For detailed roadmap, see **ROADMAP.md**

---

## 📚 Documentation Index

- **OPENAI_COMPATIBILITY.md** - Full OpenAI API compatibility details
- **TOOL_CALL_WORKFLOW.md** - Understanding tool call flows and expected behavior
- **ARCHITECTURE_RESPONSE_HANDLING.md** - Modular response handling pipeline design
- **PHASE1_COMPLETION_SUMMARY.md** - Phase 1 (60% → 70%) completion details
- **PHASE2_PROGRESS.md** - Phase 2 (70% → 80%) implementation notes
- **CLI_TOOL_SUPPORT.md** - CLI client tool calling examples
- **TOOL_CALLING_TESTS.md** - Testing tool calling with batch prompts
- **DATA_STORAGE_GUIDE.md** - Database schema and conversation persistence
- **ARCHITECTURE_DIAGRAMS.md** - System architecture visuals

---

## 🤝 Contributing

When cloning and setting up this repository:

1. Install dependencies (server runs in Docker, client needs Python)
2. Set environment variables (see Configuration above)
3. Build the Docker image with updated Dockerfile
4. Run tests before committing changes
5. Update documentation for new features
6. All code changes must pass 100% of existing tests

---

## 📄 License

MIT License

Copyright (c) 2026 Jonathan Bishop

---

## 📞 Support

For issues, questions, or feature requests, please open an issue on GitHub.

## Ackowledgement

Parts of this project have been built with the assistance of a variety of AI tools including:
Copilot, Claude (various models), Open AI GPT (various models), Qwen3.8 and others.

