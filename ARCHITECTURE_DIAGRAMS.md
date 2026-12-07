# Architecture Diagrams: Feature Implementation

## Current State

```
┌─────────────────────────────────────────────────────────────────┐
│                      CLIENT REQUEST                             │
│  POST /v1/chat/completions                                      │
│  {messages, model, temperature, ...}                            │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   OPENAI_SERVER.PY                              │
│  • ChatCompletionRequest validation                             │
│  • Message role check: "user" or "assistant" only               │
│  • NO stream parameter                                          │
│  • NO tools parameter                                           │
│  • NO finish_reason logic                                       │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                 PROMPT_RENDERER.PY                              │
│  • Formats messages into prompt string                          │
│  • Jinja template rendering                                     │
│  • tools=[],  ← Parameter ignored!                              │
│  • enable_thinking support ✓                                    │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   QWEN_SERVICE.PY                               │
│  • Runs TensorRT-LLM.generate()                                 │
│  • Returns: response_text (string only)                         │
│  • No token-level output                                        │
│  • No finish_reason info                                        │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
┌─────────────────────────────────────────────────────────────────┐
│                   RESPONSE ASSEMBLY                             │
│  {                                                              │
│    "choices": [{                                                │
│      "message": {"role": "assistant", "content": text},         │
│      "finish_reason": "stop"  ← HARDCODED!                      │
│    }]                                                           │
│  }                                                              │
└────────────────────────────┬────────────────────────────────────┘
                             │
                             ▼
                       CLIENT RECEIVES
```

---

## Target State (All Features)

```
┌────────────────────────────────────────────────────────────────────┐
│                      CLIENT REQUEST                                │
│  POST /v1/chat/completions                                         │
│  {                                                                 │
│    messages,                                                       │
│    stream: true,          ← NEW: Streaming support                 │
│    tools: [...],          ← NEW: Tool definitions                  │
│    tool_choice: "auto"    ← NEW: Tool selection                    │
│  }                                                                 │
└─────────────────────────────┬──────────────────────────────────────┘
                              │
                              ▼
┌────────────────────────────────────────────────────────────────────┐
│                   OPENAI_SERVER.PY                                 │
│  ┌────────────────────────────────────────────────────────────┐  │
│  │ ChatCompletionRequest Validation (UPDATED)                │  │
│  │  • messages: list[Message]                                │  │
│  │  • stream: bool = False          ← NEW                    │  │
│  │  • tools: list[Tool] = None      ← NEW                    │  │
│  │  • tool_choice: str = None       ← NEW                    │  │
│  │                                                            │  │
│  │ Message Model (UPDATED)                                   │  │
│  │  • role: Literal["user", "assistant", "tool"]  ← NEW      │  │
│  │  • content: str | None           ← NULLABLE (NEW)         │  │
│  │  • tool_call_id: str | None      ← NEW                    │  │
│  └────────────────────────────────────────────────────────────┘  │
│                              │                                     │
│                    ┌─────────┴─────────┐                           │
│                    │                   │                           │
│                    ▼                   ▼                           │
│            [STREAM=True]       [STREAM=False]                      │
│             (Branches)           (Default)                         │
└────────────────────────────────────────────────────────────────────┘
         │                              │
         ▼                              ▼
    ┌─────────────────┐    ┌────────────────────────┐
    │  STREAMING PATH │    │   SYNC PATH            │
    └────────┬────────┘    └───────┬────────────────┘
             │                     │
             ▼                     ▼
    ┌──────────────────────────────────────────┐
    │  PROMPT_RENDERER.PY (UPDATED)            │
    │  • Format messages                       │
    │  • NEW: Format tool definitions          │
    │    - Parse tools array                   │
    │    - Format as JSON in template          │
    │    - Add to prompt context               │
    │  • enable_thinking support ✓             │
    │                                          │
    │  Template: Jinja                         │
    │  New blocks:                             │
    │    - {% if tools %}                      │
    │    -   Tool definitions JSON             │
    │    - {% if message.role == "tool" %}     │
    │    -   <tool_response> wrapper           │
    └──────────────┬───────────────────────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────┐
    │  QWEN_SERVICE.PY (UPDATED)               │
    │  • NEW: Return dict instead of string    │
    │  {                                       │
    │    "text": response_text,                │
    │    "finish_reason": "stop|length|...",  │
    │    "token_ids": [...],                   │
    │    "length": 150                         │
    │  }                                       │
    │                                          │
    │  Option A: Real Streaming (if supported) │
    │    generate_streaming() → token generator│
    │                                          │
    │  Option B: Fake Streaming                │
    │    Split full response into chunks       │
    └──────────────┬───────────────────────────┘
                   │
         ┌─────────┴─────────┐
         │                   │
         ▼                   ▼
    ┌────────────┐  ┌──────────────────────────┐
    │  TOKEN     │  │  TOOL CALL PARSING       │
    │  STREAM    │  │  (NEW FUNCTION)          │
    │            │  │  parse_tool_calls()      │
    │  For each  │  │                          │
    │  token:    │  │  Regex: <tool_call>...</ │
    │            │  │  Extract JSON            │
    │  Format    │  │  Build tool_calls array  │
    │  OpenAI    │  │                          │
    │  SSE       │  │  Return:                 │
    │            │  │  [{                      │
    │  yield     │  │    "id": "call_0",       │
    │  "data:    │  │    "type": "function",   │
    │  {...}"    │  │    "function": {         │
    │            │  │      "name": "...",      │
    │            │  │      "arguments": "{...}"│
    │            │  │    }                     │
    │  yield     │  │  }]                      │
    │  "data:    │  │                          │
    │  [DONE]"   │  │  Content filtering:      │
    │            │  │  Strip <tool_call>...   │
    └────────────┘  └──────────────────────────┘
         │                   │
         └─────────┬─────────┘
                   │
                   ▼
    ┌──────────────────────────────────────────┐
    │  RESPONSE ASSEMBLY (UPDATED)             │
    │  • finish_reason: Dynamic!                │
    │    - "stop" (normal)                     │
    │    - "length" (max_tokens)               │
    │    - "tool_calls" (called tool)          │
    │  • content: Clean (no tool_calls tags)   │
    │  • tool_calls: Array or null             │
    │  • For streaming: Format as SSE          │
    └──────────────┬───────────────────────────┘
                   │
                   ▼
         ┌─────────────────────┐
         │  STREAMING RESPONSE │        SYNC RESPONSE
         │  "text/event-stream"│        "application/json"
         │  Line-by-line data  │
         │  [DONE] terminator  │
         └─────────────────────┘
```

---

## Feature 1: Accurate finish_reason

```
CURRENT                          AFTER IMPLEMENTATION
└─────────────────────────       ─────────────────────┘

response_text                    response_dict = {
    ↓                              "text": "...",
Result: "Hello"                    "finish_reason": "stop|length|tool_calls"
    ↓                            }
Return { ... }                        ↓
  finish_reason: "stop"          Determine from:
  (HARDCODED)                    • Token count vs max_tokens
                                 • Presence of tool_calls tags
                                 • TRT-LLM finish_reason (if available)
                                     ↓
                                 Return { ...
                                   finish_reason: "stop"
                                 }

Heuristic Logic:
┌─────────────────────────┐
│ finish_reason Decision  │
├─────────────────────────┤
│ Has <tool_call>?        │
│   YES → "tool_calls"    │
│   NO  → Continue        │
├─────────────────────────┤
│ tokens >= max_tokens?   │
│   YES → "length"        │
│   NO  → Continue        │
├─────────────────────────┤
│ Has stop token?         │
│   YES → "stop"          │
│   NO  → Continue        │
├─────────────────────────┤
│ DEFAULT → "stop"        │
└─────────────────────────┘
```

---

## Feature 2: Tool Role Support

```
BEFORE                                AFTER

Message model:                        Message model:
├─ role: str                          ├─ role: Literal["user"|"assistant"|"tool"]
└─ content: str                       ├─ content: str | None
                                      └─ tool_call_id: str | None
                                      
Request:                              Request:
{                                     {
  "role": "tool",          ✗           "role": "tool",          ✓
  "content": "75F, sunny"   ERR         "content": "75F, sunny"
}                                       "tool_call_id": "call_0"
                                      }

Template handling:                    Template handling:
{% if message.role == "user" %}      {% if message.role == "tool" %}
  ...                                  <|im_start|>tool
{% elif message.role ==               <tool_response>
         "assistant" %}                {{ message.content }}
  ...                                 </tool_response>
{% endif %}                           <|im_end|>
                                      {% elif message.role == "user" %}
                                        ...
                                      {% elif message.role == "assistant" %}
                                        ...
                                      {% endif %}
```

---

## Feature 3: Tool Calls (Function Calling)

```
REQUEST FLOW:

Client sends:
{
  "tools": [{
    "type": "function",
    "function": {
      "name": "get_weather",
      "description": "Get weather for location",
      "parameters": {
        "type": "object",
        "properties": {"location": {"type": "string"}},
        "required": ["location"]
      }
    }
  }]
}
    │
    ▼
prompt_renderer.render(
  messages,
  template,
  tools=tools  ← NOW USED!
)
    │
    ├─► Jinja template gets tools array
    │   {% if tools %}
    │   You have access to:
    │   {
    │     "type": "function",
    │     "function": {
    │       "name": "{{ tool.function.name }}",
    │       ...
    │     }
    │   }
    │   {% endif %}
    │
    ▼
Qwen model sees:
"You have access to get_weather(...). User: Get weather"
    │
    ▼
Model generates:
"I'll check the weather.
<tool_call>
{"name": "get_weather", "arguments": {"location": "SF"}}
</tool_call>"
    │
    ▼
Server parses response:
parse_tool_calls(response)
  │
  ├─► Regex: <tool_call>(.*?)</tool_call>
  │   │
  │   ▼
  │   JSON parse: {"name": "...", "arguments": {...}}
  │   │
  │   ▼
  │   Build tool_calls array:
  │   [{
  │     "id": "call_0",
  │     "type": "function",
  │     "function": {
  │       "name": "get_weather",
  │       "arguments": "{\"location\": \"SF\"}"
  │     }
  │   }]
  │
  ▼
Client receives:
{
  "choices": [{
    "message": {
      "content": "I'll check the weather.",
      "tool_calls": [...]
    },
    "finish_reason": "tool_calls"
  }]
}
    │
    ▼
Client:
  1. Extract tool calls
  2. Call get_weather("SF") → "75F, sunny"
  3. Send back to server:
     {
       "messages": [
         {"role": "user", "content": "Get weather"},
         {
           "role": "assistant",
           "content": "I'll check the weather.",
           "tool_calls": [...]
         },
         {
           "role": "tool",
           "tool_call_id": "call_0",
           "content": "75F, sunny"
         }
       ]
     }
    │
    ▼
Server processes tool message:
  Template formats it:
  <|im_start|>tool
  <tool_response>
  75F, sunny
  </tool_response>
  <|im_end|>
    │
    ▼
Model sees full context including tool result
  │
  ▼
Model responds:
"The weather in San Francisco is 75°F and sunny."
```

---

## Feature 4: SSE Streaming

```
REQUEST with stream=true:

Client:
  curl -N -X POST http://localhost:8000/v1/chat/completions \
    -H "Content-Type: application/json" \
    -d '{"stream": true, ...}'
    │
    ▼
Server checks: req.stream == True
    │
    ├─► YES:
    │   │
    │   ├─► TRT-LLM supports streaming?
    │   │   │
    │   │   ├─► YES (ideal):
    │   │   │   │
    │   │   │   ├─► tokens = svc.generate_streaming(prompt)
    │   │   │   │   (returns token generator)
    │   │   │   │
    │   │   │   ├─► for token in tokens:
    │   │   │   │     yield format_sse({
    │   │   │   │       "delta": {"content": token},
    │   │   │   │       "finish_reason": null
    │   │   │   │     })
    │   │   │   │
    │   │   │   └─► yield "data: [DONE]\n\n"
    │   │   │
    │   │   └─► NO (fallback):
    │   │       │
    │   │       ├─► text = svc.generate(prompt)
    │   │       │   (full generation)
    │   │       │
    │   │       ├─► chunks = text.split()  # or by sentences
    │   │       │
    │   │       ├─► for chunk in chunks:
    │   │       │     yield format_sse({
    │   │       │       "delta": {"content": chunk},
    │   │       │       "finish_reason": null
    │   │       │     })
    │   │       │
    │   │       └─► yield "data: [DONE]\n\n"
    │   │
    │   └─► Return StreamingResponse(generator, media_type="text/event-stream")
    │
    └─► NO:
        └─► Continue with synchronous response
            (existing code path)

Client receives stream:

data: {"choices":[{"index":0,"delta":{"role":"assistant","content":"Hello"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" world"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" from"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{"content":" TRT-LLM"},"finish_reason":null}]}

data: {"choices":[{"index":0,"delta":{},"finish_reason":"stop"}]}

data: [DONE]

Stream ends, client has streamed output
```

---

## Dependency Graph

```
     finish_reason (independent)
            │
            ▼
      (3-4 hours)
            │
            ▼
            ✓ IMPLEMENT
            │
            ▼
    
    Tool role (depends on nothing)
            │
            ▼
      (3-4 hours)
            │
            ▼
            ✓ IMPLEMENT
            │
            ▼
    
    Tool calls (depends on tool role)
            │
            └──────┬──────────┐
                   ▼          ▼
            (7-9 hours)   Must have
                           tool role
            │
            ▼
            ✓ IMPLEMENT
            │
            ▼
    
    Streaming (independent but complex)
            │
            └──────┬──────────────┐
                   ▼              ▼
            (2-8 hours)       Investigate
            Blocking on:       TRT-LLM
            TRT-LLM support    support
            
            │
            ▼
       IF available:
       ✓ IMPLEMENT
       
       IF NOT:
       ✗ FAKE STREAMING
         (simpler but not ideal)


RECOMMENDED ORDER:
1. finish_reason (independent, quick)
2. tool_role (independent, quick)
3. tool_calls (depends on 2, complex)
4. streaming (depends on investigation)

TIMELINE:
Week 1: finish_reason + tool_role (6-8h)
Week 2: tool_calls (7-9h)
Week 3+: streaming (pending investigation)
```

