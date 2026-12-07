# Implementation Roadmap: TRT-LLM Server Feature Enhancements

This document outlines the architecture, code changes, and effort required to implement 4 currently-unsupported features.

---

## 1. 🌊 SSE Streaming

### Current State
- **Location**: `openai_server.py:220-234` - Response is built as single dict
- **Issue**: Synchronous endpoint returns complete response in one shot
- **Framework**: FastAPI (which supports streaming via `StreamingResponse`)

### What Needs to Change

#### A. Response Architecture (Medium Effort ⭐⭐⭐)

**Current flow**:
```python
response_text = svc.generate(prompt, sampling_settings=sampling_settings)
# Returns: "Complete text"

return {
    "id": "chatcmpl-local",
    "choices": [{
        "message": {"role": "assistant", "content": response_text}
    }],
    "finish_reason": "stop"
}
```

**Streaming flow needed**:
```python
# Option 1: Token-by-token streaming (requires decoder support)
def stream_response():
    tokens = svc.generate_streaming(prompt, sampling_settings)  # Generator
    for token in tokens:
        # Format as OpenAI SSE event
        yield f'data: {{"choices":[{{"delta":{{"content":"{token}"}}}}]}}\n\n'
    yield 'data: [DONE]\n\n'

return StreamingResponse(stream_response(), media_type="text/event-stream")
```

**Option 2: Sentence-by-sentence streaming** (simpler, needs sentence splitter):
```python
def stream_response():
    text = svc.generate(prompt, sampling_settings)
    for sentence in text.split('.'):
        yield format_sse_choice(sentence + '.')
    yield 'data: [DONE]\n\n'
```

#### B. TensorRT-LLM Integration Issue ⚠️ **BLOCKER**

**Problem**: TensorRT-LLM's `llm.generate()` method returns complete text, not a token stream.

```python
# In qwen_service.py:50
result = self.llm.generate(prompt, sampling_params=params)
# Returns: OutputSequence object with complete text
return result.outputs[0].text
```

**Solutions**:
1. **Use TRT-LLM's lower-level API** (if available)
   - Check if `tensorrt_llm.runtime` has streaming support
   - Requires accessing token-level outputs before full sequence completes
   
2. **Implement token splitting** (hacky)
   - After full generation, split into chunks
   - Fake streaming by emitting chunks with delays
   - **Pros**: No engine changes
   - **Cons**: Not true streaming, adds latency

3. **Wait for token-level output** (ideal but requires engine support)
   - TensorRT-LLM would need to expose token callbacks
   - Contact NVIDIA for SDK updates if not available

#### C. Response Format Changes

**OpenAI Streaming Format**:
```
data: {"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" world"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]
```

**Code changes in `openai_server.py`**:
```python
from fastapi.responses import StreamingResponse
import json

def format_sse_choice(content: str, finish_reason: str | None = None) -> str:
    choice = {"index": 0, "delta": {"content": content}, "finish_reason": finish_reason}
    return f'data: {json.dumps({"choices": [choice]})}\n\n'

@app.post("/v1/chat/completions")
async def chat_completions(req: ChatCompletionRequest):
    # ... validation code ...
    
    if req.stream:  # NEW: Check stream parameter
        return StreamingResponse(stream_tokens(), media_type="text/event-stream")
    else:
        # ... existing synchronous code ...
```

#### D. Configuration Updates

**Changes to `config_loader.py`**:
```python
class ChatCompletionRequest(SamplingOverrides):
    stream: bool = False  # NEW PARAMETER
    # ... existing fields ...
```

### Implementation Steps
1. ✅ Add `stream: bool` parameter to `ChatCompletionRequest`
2. ⚠️ **Determine TRT-LLM streaming capability** (blockers here)
3. If available: Modify `QwenService.generate()` to return token generator
4. Add `StreamingResponse` logic to chat endpoint
5. Format OpenAI SSE events correctly
6. Test with `curl -N` (no buffering)

### Effort Estimate
- **Without TRT-LLM token support**: 2-4 hours (fake streaming)
- **With TRT-LLM token support**: 4-8 hours (real streaming)
- **Blocker investigation**: 1-2 hours

### Testing Commands
```bash
# Without streaming (baseline)
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen","messages":[{"role":"user","content":"Hi"}]}'

# With streaming
curl -N -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen","messages":[{"role":"user","content":"Hi"}],"stream":true}'
```

---

## 2. 🛠️ OpenAI Tool Calls (Function Calling)

### Current State
- **Location**: `prompt_renderer.py:36` - `tools` parameter accepted but ignored
- **Issue**: Parameter silently ignored, no tool definitions sent to model
- **Missing**: Function parsing, tool_calls assembly, tool result handling

### What Needs to Change

#### A. Data Model Enhancements (Small Effort ⭐)

**Update `openai_server.py` ChatCompletionRequest**:
```python
class Tool(BaseModel):
    type: str = "function"
    function: dict  # name, description, parameters

class ChatCompletionRequest(SamplingOverrides):
    tools: list[Tool] | None = None  # NEW
    tool_choice: str | dict | None = None  # NEW: "auto", "required", specific tool name
```

#### B. Template Integration (Medium Effort ⭐⭐⭐)

**Problem**: Chat template needs to format tools into prompt.

**What Qwen expects**:
```
<|im_start|>user
You have access to the following tools:
{
  "type": "function",
  "function": {
    "name": "get_weather",
    "description": "Get weather for a location",
    "parameters": {
      "type": "object",
      "properties": {
        "location": {"type": "string"}
      },
      "required": ["location"]
    }
  }
}

User question here
<|im_end|>
<|im_start|>assistant
<think>
I need to call get_weather
</think>
I'll check the weather for you.

<tool_call>
{"name": "get_weather", "arguments": {"location": "San Francisco"}}
</tool_call>
<|im_end|>
```

**Changes needed**:

1. **In `prompt_renderer.py` - pass tools to template**:
```python
def render(self, messages, template_name, ..., tools=None):
    # Currently: tools=[],  → keep but actually use
    context['tools'] = tools or []
    # ... render template ...
```

2. **In Jinja template** (e.g., `qwen_template.jinja`):
```jinja
{% if tools %}
You have access to the following tools:
{% for tool in tools %}
{
  "type": "{{ tool.type }}",
  "function": {
    "name": "{{ tool.function.name }}",
    "description": "{{ tool.function.description }}",
    "parameters": {{ tool.function.parameters | tojson }}
  }
}
{% endfor %}

{% endif %}
```

#### C. Response Parsing (Medium Effort ⭐⭐⭐)

**Problem**: Extract tool calls from model output.

**Location**: New function in `openai_server.py`
```python
import re
import json

def parse_tool_calls(response_text: str) -> list[dict]:
    """Extract tool_call blocks from Qwen output."""
    # Qwen format: <tool_call>{"name": "...", "arguments": {...}}</tool_call>
    pattern = r'<tool_call>(.*?)</tool_call>'
    matches = re.findall(pattern, response_text, re.DOTALL)
    
    tool_calls = []
    for idx, match in enumerate(matches):
        try:
            parsed = json.loads(match)
            tool_calls.append({
                "id": f"call_{idx}",
                "type": "function",
                "function": {
                    "name": parsed.get("name"),
                    "arguments": json.dumps(parsed.get("arguments", {}))
                }
            })
        except json.JSONDecodeError:
            # Malformed tool call, skip
            pass
    
    return tool_calls
```

#### D. Response Assembly (Small Effort ⭐)

**Location**: Modify chat endpoint response (line 220)
```python
response_text = svc.generate(prompt, sampling_settings=sampling_settings)

# NEW: Extract tool calls
tool_calls = parse_tool_calls(response_text)

# NEW: Strip tool_call blocks from content (like thinking blocks)
clean_content = re.sub(r'<tool_call>.*?</tool_call>', '', response_text, flags=re.DOTALL).strip()

# Determine finish_reason based on content
finish_reason = "tool_calls" if tool_calls else "stop"

return {
    "id": "chatcmpl-local",
    "object": "chat.completion",
    "choices": [{
        "index": 0,
        "message": {
            "role": "assistant",
            "content": clean_content,
            "tool_calls": tool_calls if tool_calls else None  # Only if present
        },
        "finish_reason": finish_reason
    }]
}
```

#### E. Tool Result Handling (Medium Effort ⭐⭐⭐)

**Problem**: Client sends tool results as new message, need to handle "tool" role.

**Update Message model**:
```python
class Message(BaseModel):
    role: str  # "user", "assistant", "tool"
    content: str | None = None  # Content (can be null for tool role)
    tool_call_id: str | None = None  # For tool role messages
```

**Update template to handle tool messages**:
```jinja
{% for message in messages %}
  {% if message.role == "tool" %}
    <|im_start|>tool
    <tool_response>
    {{ message.content }}
    </tool_response>
    <|im_end|>
  {% elif message.role == "assistant" and message.tool_calls %}
    <!-- Already formatted assistant message with tool calls -->
  {% endif %}
{% endfor %}
```

### Implementation Steps
1. ✅ Add `Tool`, `tool_choice` to `ChatCompletionRequest`
2. ✅ Update `prompt_renderer.py` to pass tools to template
3. ✅ Create Jinja template block for tools
4. ✅ Implement `parse_tool_calls()` function
5. ✅ Update response assembly to include `tool_calls`
6. ✅ Update `Message` model to support "tool" role
7. ✅ Update template to handle tool messages
8. ✅ Test with multi-turn tool calls

### Effort Estimate
- **Data model**: 1 hour
- **Template integration**: 2-3 hours (Jinja template authoring)
- **Response parsing**: 1-2 hours
- **Tool message handling**: 2 hours
- **Testing**: 1-2 hours
- **Total**: ~7-9 hours

### Testing Commands
```bash
# Single tool call
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen",
    "messages": [{"role": "user", "content": "Get weather"}],
    "tools": [{
      "type": "function",
      "function": {
        "name": "get_weather",
        "description": "Get weather",
        "parameters": {
          "type": "object",
          "properties": {"location": {"type": "string"}},
          "required": ["location"]
        }
      }
    }]
  }'

# Tool response in next turn
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen",
    "messages": [
      {"role": "user", "content": "Get weather"},
      {"role": "assistant", "content": "", "tool_calls": [{"id": "call_0", "function": {"name": "get_weather", "arguments": "{\"location\": \"SF\"}"}}]},
      {"role": "tool", "tool_call_id": "call_0", "content": "75F, sunny"}
    ]
  }'
```

---

## 3. 🔧 OpenAI Tool Results (Tool Role Support)

### Current State
- **Location**: `openai_server.py:36` - Message model only accepts "user" and "assistant"
- **Issue**: "tool" role rejected by Pydantic validation
- **Impact**: Cannot send tool results back to model

### What Needs to Change

#### A. Message Model Update (Trivial ⭐)

**Current**:
```python
class Message(BaseModel):
    role: str  # Accepts any string in Pydantic, but template expects specific roles
    content: str
```

**Updated**:
```python
from typing import Literal

class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]  # NEW: Explicit tool role
    content: str | None = None  # Content can be null for some tool responses
    tool_call_id: str | None = None  # Required when role="tool"
    
    # Optional validator
    @field_validator('content', 'tool_call_id', mode='after')
    def validate_tool_message(self):
        if self.role == "tool":
            if not self.tool_call_id:
                raise ValueError("tool_call_id required when role='tool'")
        return self
```

#### B. Template Update (Medium Effort ⭐⭐)

**Update Jinja template** to handle tool role:
```jinja
{% for message in messages %}
    {% if message.role == "tool" %}
    <|im_start|>tool
    <tool_response>
    {{ message.content }}
    </tool_response>
    <|im_end|>
    {% elif message.role == "user" %}
    <|im_start|>user
    {{ message.content }}
    <|im_end|>
    {% elif message.role == "assistant" %}
    <|im_start|>assistant
    {{ message.content }}
    <|im_end|>
    {% endif %}
{% endfor %}
```

#### C. Conversation History Update (Small Effort ⭐)

**Location**: `sqlite_history.py` and `history_repository.py`

**Changes needed**:
```python
# In add_interaction() method
def add_interaction(self, user_id: str, conversation_id: UUID, 
                   messages: list[dict], response_text: str, metadata: dict):
    # Currently saves: messages (user+assistant only)
    # Need to: preserve all messages including tool roles
    
    # Likely already works since messages are stored as JSON
    # Just validate that tool role is preserved
    for msg in messages:
        if msg.get("role") == "tool":
            # Ensure tool_call_id is saved
            assert "tool_call_id" in msg
```

### Implementation Steps
1. ✅ Update `Message` model with `role: Literal[...]` and tool_call_id
2. ✅ Add Pydantic validator for tool message validation
3. ✅ Update Jinja template to format tool messages
4. ✅ Verify conversation history preserves tool messages
5. ✅ Test multi-turn tool interactions

### Effort Estimate
- **Model update**: 30 minutes
- **Template update**: 1 hour
- **History validation**: 1 hour
- **Testing**: 1 hour
- **Total**: ~3-4 hours

### Testing Commands
```bash
# Send a tool message
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen",
    "messages": [
      {"role": "user", "content": "Get weather for SF"},
      {"role": "assistant", "tool_calls": [{"id": "call_0", "function": {"name": "get_weather", "arguments": "{\"location\": \"SF\"}"}}]},
      {"role": "tool", "tool_call_id": "call_0", "content": "75F, sunny"}
    ]
  }'
```

---

## 4. ✅ Accurate finish_reason

### Current State
- **Location**: `openai_server.py:189` - Hardcoded to `"stop"`
- **Issue**: Cannot distinguish between:
  - `"stop"` - Model generated stop token
  - `"length"` - Max tokens reached
  - `"tool_calls"` - Model called a tool
  - `"content_filter"` - Blocked by content filter

### What Needs to Change

#### A. TensorRT-LLM Output Analysis (Small Effort ⭐⭐)

**Current code in `qwen_service.py`**:
```python
def generate(self, prompt: str, sampling_settings: Mapping) -> str:
    # ... setup params ...
    result = self.llm.generate(prompt, sampling_params=params)
    if isinstance(result, list):
        result = result[0]
    return result.outputs[0].text  # Only returns TEXT
```

**Problem**: `result.outputs[0]` object likely contains more info than just `.text`

**Investigation needed**:
```python
# Check what's available
print(dir(result.outputs[0]))  # What attributes exist?
print(result.outputs[0].__dict__)  # What fields?
```

**Likely available**:
- `.text` - Generated text
- `.finish_reason` - Termination reason (might already exist!)
- `.token_ids` - Length info
- `.log_probs` - For debugging

**Updated `qwen_service.py`**:
```python
def generate(self, prompt: str, sampling_settings) -> dict:
    """Return full output info, not just text."""
    # ... setup ...
    result = self.llm.generate(prompt, sampling_params=params)
    
    if isinstance(result, list):
        result = result[0]
    
    output = result.outputs[0]
    
    # Try to get finish_reason from TRT-LLM
    finish_reason = getattr(output, 'finish_reason', None)
    if not finish_reason:
        # Fallback logic
        if len(output.token_ids) >= sampling_settings.get('max_tokens', 100):
            finish_reason = 'length'
        else:
            finish_reason = 'stop'
    
    return {
        "text": output.text,
        "finish_reason": finish_reason,
        "token_ids": output.token_ids,
        "length": len(output.token_ids)
    }
```

#### B. Determine finish_reason Heuristics (Small Effort ⭐)

If TRT-LLM doesn't expose `finish_reason`, use heuristics:

```python
def determine_finish_reason(response_text: str, token_count: int, max_tokens: int) -> str:
    """Infer finish_reason from output characteristics."""
    
    # 1. Check for tool calls
    if '<tool_call>' in response_text:
        return 'tool_calls'
    
    # 2. Check for max_tokens
    if token_count >= max_tokens:
        return 'length'
    
    # 3. Check for explicit stop tokens
    if any(stop_token in response_text for stop_token in ['<|im_end|>', '[END]']):
        return 'stop'
    
    # 4. Default
    return 'stop'
```

#### C. Response Assembly (Trivial ⭐)

**Update chat endpoint**:
```python
response_text = svc.generate(prompt, sampling_settings=sampling_settings)

# If generate() returns dict:
if isinstance(response_text, dict):
    finish_reason = response_text['finish_reason']
    content = response_text['text']
else:
    # Fallback for legacy code
    content = response_text
    finish_reason = determine_finish_reason(content, len(content.split()), 
                                           sampling_settings.get('max_tokens', 2048))

return {
    "id": "chatcmpl-local",
    "object": "chat.completion",
    "choices": [{
        "index": 0,
        "message": {"role": "assistant", "content": content},
        "finish_reason": finish_reason  # NOW ACCURATE!
    }]
}
```

### Implementation Steps
1. 🔍 **Investigate** `tensorrt_llm.OutputSequence` to see if `finish_reason` available
2. ✅ Modify `qwen_service.generate()` to return dict with finish_reason
3. ✅ Implement heuristic fallback if TRT-LLM doesn't expose it
4. ✅ Update chat endpoint to use dynamic finish_reason
5. ✅ Test various termination scenarios

### Effort Estimate
- **Investigation**: 1 hour
- **Implementation**: 1-2 hours
- **Testing**: 1 hour
- **Total**: ~3-4 hours

### Testing Commands
```bash
# Normal completion (finish_reason: "stop")
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen","messages":[{"role":"user","content":"Hi"}]}'

# Max tokens (finish_reason: "length")
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{"model":"qwen","messages":[{"role":"user","content":"Tell me everything"}],"max_tokens":5}'

# Tool call (finish_reason: "tool_calls")
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model":"qwen",
    "messages":[{"role":"user","content":"Get weather"}],
    "tools":[{"type":"function","function":{"name":"get_weather"...}}]
  }'

# Parse responses
jq '.choices[0].finish_reason' response.json
```

---

## Summary: Implementation Priority & Effort

| Feature | Priority | Effort | Blocker? | Difficulty |
|---------|----------|--------|----------|------------|
| **Accurate finish_reason** | 🟢 Low | 3-4h | ❌ No | Easy |
| **Tool Results (tool role)** | 🟡 Medium | 3-4h | ❌ No | Easy |
| **Tool Calls** | 🟠 High | 7-9h | ❌ No | Medium |
| **SSE Streaming** | 🔴 Very High | 2-8h | ⚠️ **YES** | Hard |

### Recommended Order
1. **finish_reason** (quick win, no dependencies)
2. **Tool role support** (prerequisite for tool calls)
3. **Tool calls** (most complex chat feature)
4. **Streaming** (requires investigation, potential redesign)

### Quick Wins (Weekend)
- Accurate finish_reason: 3-4 hours
- Tool role support: 3-4 hours
- **Total: 6-8 hours** → 2 new features with ~60% more compatibility!

### Full Implementation (2-3 weeks)
- All 4 features: 15-25 hours
- Final compatibility: **90%+ OpenAI-compatible**

---

## Code Locations Quick Reference

| Feature | File | Lines | Current Code |
|---------|------|-------|--------------|
| Streaming | `openai_server.py` | 220-234 | Response dict assembly |
| Tool Calls | `prompt_renderer.py` | 36, 68 | `tools=[]` ignored |
| Tool Role | `openai_server.py` | 36-38 | `Message` model |
| finish_reason | `openai_server.py` | 189 | Hardcoded `"stop"` |
| Generation | `qwen_service.py` | 50-56 | Returns text only |
| Templates | `config["chat_templates"]` | model path | Jinja templates |
| History | `sqlite_history.py` | TBD | Message persistence |

