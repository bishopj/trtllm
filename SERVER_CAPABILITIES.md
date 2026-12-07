# TRT-LLM Server Capabilities Reference

**Last Updated**: 2026-12-07  
**Server Version**: OpenAI-compatible (non-streaming)

---

## Quick Answer

| Feature | Supported | Notes |
|---------|-----------|-------|
| `POST /v1/chat/completions` | ✅ Yes | Fully implemented |
| `GET /v1/models` | ✅ Yes | Returns model list |
| SSE Streaming | ❌ No | Returns complete response only |
| OpenAI Tool Calls | ❌ No | Not implemented |
| OpenAI Tool Results | ❌ No | No "tool" role support |
| Accurate finish_reason | ❌ No | Hardcoded to "stop" |

---

## Detailed Capabilities

### ✅ POST /v1/chat/completions

**Supported Request Parameters:**
- `model` (string, optional) - Model identifier
- `messages` (array, required) - Chat message history
  - `role` (string): "user" or "assistant"
  - `content` (string): Message text
- `template` (string, optional) - Chat template name
- `enable_thinking` (boolean, optional) - Enable reasoning blocks
- `reasoning_effort` (string, optional) - Reasoning level
  - Values: "none", "low", "medium", "high", "xhigh"
- `max_tokens` (integer, optional)
- `temperature` (float, optional)
- `top_p` (float, optional)
- `repetition_penalty` (float, optional)

**Supported Request Headers:**
- `X-User-Id` (string, optional) - User identifier for history tracking
- `X-Conversation-Id` (string, optional) - Conversation UUID for persistence

**Response Format:**
```json
{
  "id": "chatcmpl-local",
  "object": "chat.completion",
  "choices": [
    {
      "index": 0,
      "message": {
        "role": "assistant",
        "content": "Response text with <think>...</think> blocks if enabled"
      },
      "finish_reason": "stop"
    }
  ]
}
```

**Thinking/Reasoning:**
- When `enable_thinking: true` or `reasoning_effort` is set:
  - Response includes `<think>...</think>` blocks
  - Internal reasoning from the model
  - Useful for debugging model decisions
  - You can extract with regex or parser

**Conversation History:**
- With `X-Conversation-Id`: Server persists conversation
- With `X-User-Id`: Server tracks user preferences (templates)
- Conversation stored in SQLite database

---

### ✅ GET /v1/models

**Purpose:** List available models

**Response Format:**
```json
{
  "object": "list",
  "data": [
    {
      "id": "qwen2-57b-instruct",
      "object": "model",
      "owned_by": "local"
    }
  ]
}
```

**Use in client:**
- Call to verify server availability
- Check model name for requests
- Minimal but functional

---

### ❌ SSE Streaming

**Status:** NOT SUPPORTED

**What This Means:**
- Cannot use `stream: true` parameter
- Server returns complete response immediately
- No chunked transfer encoding
- No real-time token streaming
- Entire completion returned at once

**Why It Matters:**
- User sees full response instantly (no progressive display)
- Larger memory footprint for long responses
- Cannot show partial results to user

**Client Impact:**
- Must wait for full response before displaying
- Cannot show thinking blocks progressively
- No intermediate feedback possible

---

### ❌ OpenAI Tool Calls

**Status:** NOT SUPPORTED

**What This Means:**
- Cannot pass `tools` parameter with function definitions
- Server ignores tools parameter
- Response will NOT include `tool_calls` field
- Cannot invoke functions through the API

**What You CANNOT Do:**
```python
# This will NOT work:
response = client.chat.completions.create(
    model="qwen",
    messages=[...],
    tools=[
        {
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get weather for a city",
                "parameters": {...}
            }
        }
    ]
)
# No tool_calls in response
```

**Workarounds:**
1. **In-Prompt Approach** (Recommended):
   ```python
   # Format tools in user message
   messages = [
       {"role": "user", "content": "Get weather for NYC. Available: get_weather(city)"}
   ]
   # Parse response for function calls
   response_text = response.choices[0].message.content
   if "get_weather(" in response_text:
       # Extract and execute function
   ```

2. **Post-Processing**:
   - Send request without tools
   - Parse response for structured output
   - Execute functions client-side
   - Feed results back as new message

3. **Function Calling Pattern** (Custom):
   - Use specific XML or markdown format
   - Train/prompt model to use that format
   - Client parses and executes
   - Return results in next message

---

### ❌ OpenAI Tool Results / Tool Role

**Status:** NOT SUPPORTED

**What This Means:**
- Cannot send `{"role": "tool", ...}` messages
- No `tool_call_id` field support
- Cannot close tool call loops in conversation

**What You CANNOT Do:**
```python
# This will NOT work:
messages = [
    {"role": "user", "content": "Get weather for NYC"},
    {"role": "assistant", "content": "", "tool_calls": [...]},
    {"role": "tool", "content": "Weather: 72°F", "tool_call_id": "call_123"}
]
response = client.chat.completions.create(
    model="qwen",
    messages=messages
)
```

**Workaround:**
- Format tool results as user messages:
  ```python
  messages = [
      {"role": "user", "content": "Get weather for NYC"},
      {"role": "assistant", "content": "I'll get that for you..."},
      {"role": "user", "content": "Weather result: 72°F, sunny"}
  ]
  ```

---

### ⚠️ Finish Reason - Hardcoded to "stop"

**Status:** Always returns `"finish_reason": "stop"`

**What This Means:**
- Cannot determine WHY generation ended
- Server doesn't distinguish between:
  - Normal completion (model decided to stop) ✗
  - Token limit hit (max_tokens reached) ✗
  - Safety filter triggered ✗
  - Function call initiated ✗

**Current Behavior:**
```python
# Always returns this:
"finish_reason": "stop"  # For ALL completions
```

**OpenAI Values (Not Supported):**
- `"stop"` - Model stopped naturally ✗ (hardcoded)
- `"length"` - Reached max_tokens ✗
- `"content_filter"` - Safety filter ✗
- `"tool_calls"` - Function called ✗

**Workarounds:**
1. **Infer from response length**:
   ```python
   response_text = response.choices[0].message.content
   if len(response_text.split()) >= max_tokens * 0.9:
       # Likely hit token limit
   ```

2. **Check for incomplete patterns**:
   ```python
   if "<think>" in response_text and "</think>" not in response_text:
       # Likely incomplete thinking block (truncated)
   ```

3. **Track response characteristics**:
   ```python
   # Monitor for patterns that indicate truncation
   # E.g., sentences ending abruptly, unmatched quotes, etc.
   ```

---

## For Your TRT-LLM Client

### What Works Now ✅
- Send messages to server
- Extract and store thinking blocks
- Thinking/reasoning control via parameters
- Conversation persistence with X-Conversation-Id
- Multiple sampling parameters
- User identity tracking

### What Won't Work ❌
- Streaming responses (no SSE)
- Function calling (no tool_calls)
- Tool results (no tool role)
- Accurate finish_reason detection

### Implementation Notes

**Message Handling:**
Your current client correctly handles:
- Extracting thinking blocks from responses
- Storing thinking separately from content
- Filtering thinking from subsequent requests
- This aligns perfectly with the server's capabilities

**Recommended Client Behavior:**
```python
def chat(messages, enable_thinking=True, **kwargs):
    # Build request
    request = {
        "messages": messages,  # role, content fields
        "enable_thinking": enable_thinking,
        # Optional:
        "reasoning_effort": "high",  # if want deep thinking
        "max_tokens": 2048,
        "temperature": 0.7,
    }
    
    # Call server
    response = post("/v1/chat/completions", json=request)
    
    # Handle response
    assistant_message = response["choices"][0]["message"]
    content = assistant_message["content"]
    
    # Extract thinking blocks (if present)
    thinking = extract_thinking_blocks(content)
    
    # Clean content (remove thinking tags)
    clean_content = remove_thinking_tags(content)
    
    # Store both
    return {
        "role": "assistant",
        "content": clean_content,
        "thinking": thinking,  # For debugging
        "finish_reason": "stop"  # Always this value
    }
```

---

## Configuration

**Server Config File:** `/workspace/trtllm/configs/qwen38.yaml`

**Key Settings:**
```yaml
generation:
  expose_thinking: true        # Enable thinking blocks in response
  reasoning_effort: "medium"   # Default reasoning level
  max_tokens: 2048
  temperature: 0.7
  top_p: 0.95
  repetition_penalty: 1.0
```

**Thinking Levels:**
- `"none"` - No thinking blocks
- `"low"` - Minimal reasoning
- `"medium"` - Standard reasoning (default)
- `"high"` - Deep reasoning
- `"xhigh"` - Maximum reasoning effort

---

## Known Limitations

| Limitation | Impact | Workaround |
|-----------|--------|-----------|
| No streaming | Can't show progressive responses | Buffer and display complete response |
| No tool calling | Can't invoke functions via API | In-prompt instructions + parsing |
| No tool role | Can't do tool result messages | Use user role for results |
| Hardcoded finish_reason | Can't detect truncation | Heuristics on response length/patterns |
| No token usage stats | Can't track consumption | Estimate from response text |
| Synchronous only | Blocks until response | Use async wrappers in client |

---

## Testing the Server

**Check Availability:**
```bash
curl http://localhost:8000/v1/models
```

**Simple Chat:**
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{"role": "user", "content": "Hello"}],
    "max_tokens": 100
  }'
```

**With Thinking:**
```bash
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "messages": [{"role": "user", "content": "What is 2+2?"}],
    "enable_thinking": true,
    "reasoning_effort": "high",
    "max_tokens": 1000
  }'
```

---

## Summary for Developers

✅ **Build On This:**
- Complete chat completion endpoint
- Thinking/reasoning blocks
- Conversation persistence
- Multiple templates
- Sampling parameter control

⚠️ **Work Around These Gaps:**
- No streaming (get full response, then process)
- No tool calling (use in-prompt instructions)
- No tool results (use user role)
- No finish_reason accuracy (assume "stop", use heuristics)

✅ **Your Client Architecture Fits Well:**
- Extract thinking from responses
- Store separately for debugging
- Filter from subsequent requests
- This maximizes model quality without confusion

---

## Related Files

- Server: `/workspace/trtllm/server/openai_server.py`
- Config: `/workspace/trtllm/configs/qwen38.yaml`
- Prompt Rendering: `/workspace/trtllm/server/prompt_renderer.py`
- Client: `/workspace/trtllm/client/`

---

## See Also

- [IMPLEMENTATION_SUMMARY.md](/workspace/trtllm/client/IMPLEMENTATION_SUMMARY.md)
- [THINKING_ARCHITECTURE.md](/workspace/trtllm/client/THINKING_ARCHITECTURE.md)
- [QUICK_REFERENCE.md](/workspace/trtllm/client/QUICK_REFERENCE.md)
