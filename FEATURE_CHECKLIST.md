# Quick Feature Implementation Checklist

## 1. Accurate finish_reason (3-4 hours) ⭐ EASIEST

**Changes Required**:
- [ ] Investigate `tensorrt_llm.OutputSequence` for finish_reason field
- [ ] Modify `qwen_service.py:generate()` to return dict with finish_reason
- [ ] Add heuristic logic for inferring finish_reason
- [ ] Update `openai_server.py:220` response assembly
- [ ] Test with max_tokens scenarios

**Files to change**:
- `server/qwen_service.py` (3-5 lines)
- `server/openai_server.py` (8-10 lines)

**OpenAI values to implement**:
```python
{
    "stop": "normal completion",
    "length": "max_tokens reached",
    "tool_calls": "model called tool",
    "content_filter": "blocked (optional)"
}
```

---

## 2. OpenAI Tool Results / Tool Role (3-4 hours) ⭐⭐ EASY

**Changes Required**:
- [ ] Update `Message` model: add `tool_call_id: str | None` field
- [ ] Update `Message` role validation to allow "tool"
- [ ] Update Jinja template to format tool messages
- [ ] Verify conversation history preserves tool messages

**Files to change**:
- `server/openai_server.py` (8-10 lines - Message model)
- `config/templates/*.jinja` (5-10 lines - tool message block)
- `server/sqlite_history.py` (validation only, likely no changes)

**OpenAI format to support**:
```python
Message(
    role="tool",
    tool_call_id="call_1",
    content="Result text here"
)
```

---

## 3. OpenAI Tool Calls (7-9 hours) ⭐⭐⭐ MEDIUM

**Changes Required**:
- [ ] Add `tools` and `tool_choice` fields to `ChatCompletionRequest`
- [ ] Update Jinja template to format tool definitions into prompt
- [ ] Implement `parse_tool_calls()` function (extract from response)
- [ ] Update response assembly to include `tool_calls` field
- [ ] Update response content filtering (strip `<tool_call>` blocks)
- [ ] Test multi-turn tool interactions

**Files to change**:
- `server/openai_server.py` (20-30 lines - request model, parsing, response)
- `server/prompt_renderer.py` (2-3 lines - pass tools to template)
- `config/templates/*.jinja` (10-15 lines - tool definitions block)

**OpenAI format to support**:
```python
# Request
ChatCompletionRequest(
    tools=[{
        "type": "function",
        "function": {
            "name": "get_weather",
            "description": "...",
            "parameters": {...}
        }
    }],
    tool_choice="auto"  # or specific name
)

# Response
{
    "choices": [{
        "message": {
            "content": "I'll get the weather",
            "tool_calls": [{
                "id": "call_0",
                "type": "function",
                "function": {
                    "name": "get_weather",
                    "arguments": "{\"location\": \"SF\"}"
                }
            }]
        },
        "finish_reason": "tool_calls"
    }]
}
```

---

## 4. SSE Streaming (2-8 hours) ⭐⭐⭐⭐ HARDEST

**Changes Required**:
- [ ] 🔍 **INVESTIGATE**: Does `tensorrt_llm` support token-level output?
  - Check if `llm.generate()` has streaming variant
  - Check if `OutputSequence` has token iterator
  - Check NVIDIA TRT-LLM docs for streaming API
- [ ] Add `stream: bool` parameter to `ChatCompletionRequest`
- [ ] Implement token streaming if TRT-LLM supports it
- [ ] Implement fake streaming if not (token splitting)
- [ ] Format OpenAI SSE events correctly
- [ ] Update response content filtering (handle tool_calls in stream)
- [ ] Test with curl -N (no buffering)

**Files to change**:
- `server/openai_server.py` (15-25 lines - stream handling, SSE formatting)
- `server/qwen_service.py` (5-15 lines - return generator if available)
- `server/prompt_renderer.py` (no changes needed)

**OpenAI SSE format to implement**:
```
data: {"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" world"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]
```

**KEY BLOCKER**: TensorRT-LLM streaming support
- If available: 4-8 hours
- If not available: 2-4 hours (fake streaming) or redesign needed

---

## Implementation Path: Maximum Impact, Minimum Time

### Phase 1: Quick Wins (1 weekend, +2 features)
1. **finish_reason** (3-4h)
   - Compatibility: 60% → 65%
   - Effort: Minimal
   
2. **Tool role** (3-4h)
   - Compatibility: 65% → 70%
   - Effort: Minimal
   - Prerequisite for tool calls

**Total Phase 1**: 6-8 hours, **+5% compatibility**

### Phase 2: Primary Feature (1 week, +1 feature)
3. **Tool Calls** (7-9h)
   - Compatibility: 70% → 80%
   - Effort: Medium
   - Requires Phase 1

**Total Phase 2**: 7-9 hours, **+10% compatibility**

### Phase 3: Advanced (Optional, 1-2 weeks, +1 feature)
4. **Streaming** (2-8h + investigation)
   - Compatibility: 80% → 90%+
   - Effort: Hard
   - Requires TRT-LLM investigation
   - Can do fake streaming quickly

**Total Phase 3**: 2-8 hours, **+10% compatibility**

---

## Testing Matrix

| Feature | Test Command | Expected Output |
|---------|--------------|-----------------|
| **finish_reason** | `jq '.choices[0].finish_reason'` | `"stop"` / `"length"` / `"tool_calls"` |
| **Tool role** | POST with `role: "tool"` msg | No error, msg preserved in history |
| **Tool calls** | POST with `tools` param | `tool_calls` array in response |
| **Streaming** | `curl -N ... stream:true` | Line-by-line `data:` events |

---

## Code Diff Preview

### finish_reason (smallest diff)
```diff
# qwen_service.py
-return result.outputs[0].text
+return {
+    "text": result.outputs[0].text,
+    "finish_reason": get_finish_reason(result, settings)
+}

# openai_server.py
-"finish_reason": "stop"
+"finish_reason": response["finish_reason"]
```

### Tool role (medium diff)
```diff
# openai_server.py
-class Message(BaseModel):
-    role: str
-    content: str
+class Message(BaseModel):
+    role: Literal["user", "assistant", "tool"]
+    content: str | None = None
+    tool_call_id: str | None = None

# template
+{% if message.role == "tool" %}
+<|im_start|>tool
+<tool_response>{{ message.content }}</tool_response>
+<|im_end|>
+{% endif %}
```

### Tool calls (large diff)
```diff
# openai_server.py
+def parse_tool_calls(text: str) -> list[dict]:
+    # Extract <tool_call>...</tool_call> blocks
+
 class ChatCompletionRequest:
+    tools: list[Tool] | None = None
+    tool_choice: str | None = None

 @app.post("/v1/chat/completions")
+    tool_calls = parse_tool_calls(response_text)
+    clean_content = strip_tool_calls(response_text)
     return {
         "choices": [{
+            "tool_calls": tool_calls or None,
         }]
     }
```

### Streaming (largest diff)
```diff
# openai_server.py
+from fastapi.responses import StreamingResponse
+
+async def stream_tokens():
+    for token in svc.generate_streaming(...):
+        yield format_sse(token)
+    yield "data: [DONE]\n\n"

 @app.post("/v1/chat/completions")
+    if req.stream:
+        return StreamingResponse(stream_tokens(), media_type="text/event-stream")
     else:
         # existing code
```

---

## Decision Tree: Which to Implement First?

**Question 1: Do you need streaming?**
- No → Start with finish_reason (quick win)
- Yes → Investigate TRT-LLM streaming first

**Question 2: Do you need tool calling?**
- No → Stop after finish_reason + tool role (65-70% compatibility)
- Yes → Continue to tool calls (80% compatibility)

**Question 3: Do you need streaming + tools?**
- Streaming + tools together is complex (tool_calls in stream)
- Recommend: Implement tools first, then streaming

---

## Recommendation

**For maximum value in minimum time:**

1. **This week**: implement `finish_reason` (3-4h) → unlock accurate response termination
2. **This week**: implement `tool_role` (3-4h) → unlock tool infrastructure
3. **Next week**: implement `tool_calls` (7-9h) → full OpenAI tool support
4. **Future**: investigate `streaming` (depends on TRT-LLM support)

**Result after 1-2 weeks**: 80% OpenAI compatibility ✅

---

## Useful References

- OpenAI API Docs: https://platform.openai.com/docs/api-reference/chat/create
- Qwen Template Format: Check `/workspace/trtllm/configs/templates/`
- TensorRT-LLM Docs: https://github.com/NVIDIA/TensorRT-LLM
- FastAPI Streaming: https://fastapi.tiangolo.com/advanced/response-streaming/

