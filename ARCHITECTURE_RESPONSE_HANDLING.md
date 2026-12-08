# Response Handling Architecture

## Overview

The CLI client now has a modular, extensible response handling pipeline designed to be reusable by both the CLI and future web client. Each concern is separated into its own module, making the system testable, maintainable, and extensible.

## Module Structure

```
┌─────────────────────────────────────────────────────────────┐
│                    client.py (HTTP Client)                   │
│         Sends requests, receives raw API responses           │
│            Returns: LLMResponse (structured)                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
                       ▼
┌─────────────────────────────────────────────────────────────┐
│            response_handler.py (Parsing & Routing)           │
│                                                               │
│  - LLMResponse: Structured response from API                 │
│  - ToolCall: Individual tool call data                       │
│  - ResponseDispatcher: Routes by finish_reason               │
│  - parse_response(): Parse API → LLMResponse                │
│  - dispatch_response(): Route to handler                     │
│                                                               │
│            Returns: Dispatched dict with:                     │
│            {                                                  │
│              "type": "answer|tool_call_request|...",         │
│              "content": "...",                                │
│              "tool_calls": [...],                             │
│              ...                                              │
│            }                                                  │
└──────────────────────┬──────────────────────────────────────┘
                       │
           ┌───────────┴───────────┐
           ▼                       ▼
     ┌──────────────┐    ┌────────────────────┐
     │ renderer.py  │    │ tool_display.py    │
     │              │    │                    │
     │ Renders:     │    │ Formats tool calls:│
     │ - Answers    │    │ - Request display  │
     │ - Thinking   │    │ - Results summary  │
     │ - Truncated  │    │ - User prompts     │
     │ - Unknown    │    │                    │
     └──────────────┘    └────────────────────┘
           │                      │
           └──────────┬───────────┘
                      ▼
           ┌──────────────────────┐
           │  CLI Output / User    │
           └──────────────────────┘
```

## Key Components

### response_handler.py

**Core responsibility:** Parse API responses and dispatch to handlers.

**Main Classes:**

#### `ToolCall`
Represents a single tool call from the LLM.

```python
@dataclass
class ToolCall:
    id: str                    # Unique call identifier
    name: str                  # Tool/function name
    arguments: Dict[str, Any]  # Parsed parameters
    
    @classmethod
    def from_api_response(cls, tool_call_dict) -> "ToolCall"
    
    def to_dict(self) -> Dict  # For storing in conversation
```

#### `LLMResponse`
Structured representation of an LLM response.

```python
@dataclass
class LLMResponse:
    content: str                       # Text response
    finish_reason: str                 # "stop", "tool_calls", "length", etc.
    tool_calls: List[ToolCall]        # Tool calls if finish_reason="tool_calls"
    raw_response: Optional[Dict]       # Original API response
    
    @classmethod
    def from_api_response(cls, api_response: Dict) -> "LLMResponse"
    
    def is_tool_call_response(self) -> bool
    def is_complete_response(self) -> bool
    def has_thinking(self) -> bool
```

#### `ResponseDispatcher`
Routes responses to handlers based on finish_reason.

```python
class ResponseDispatcher:
    def register_handler(finish_reason: str, handler: callable)
    def dispatch(response: LLMResponse) -> Dict[str, Any]
```

Registered handlers:
- `"stop"` → `_handle_stop()` → returns `{"type": "answer", ...}`
- `"tool_calls"` → `_handle_tool_calls()` → returns `{"type": "tool_call_request", ...}`
- `"length"` → `_handle_length()` → returns `{"type": "truncated", ...}`
- Unknown → `_handle_unknown()` → returns `{"type": "unknown", ...}`

**Entry Points:**

```python
def parse_response(api_response: Dict) -> LLMResponse
def dispatch_response(response: LLMResponse) -> Dict[str, Any]
def register_handler(finish_reason: str, handler: callable)
```

### tool_display.py

**Core responsibility:** Format and display tool call information.

**Main Functions:**

```python
def format_tool_call_request(
    tool_calls: List[ToolCall], 
    content: Optional[str] = None
) -> str
    # Returns formatted string for display showing:
    # - LLM reasoning (if present)
    # - Which tools are being requested
    # - What parameters they need
    # - How to provide results

def format_tool_results_summary(tool_calls: List[ToolCall]) -> str
    # Returns compact summary: "Tools: get_weather(call_0), search(call_1)"

def show_tool_call_request(tool_calls: List[ToolCall], content: Optional[str] = None)
    # CLI display function - prints formatted tool request

def show_tool_call_summary(tool_calls: List[ToolCall])
    # Batch mode - shows compact summary

def get_tool_result_input(tool_id: str) -> str
    # CLI input function - prompts for tool result
```

### renderer.py

**Core responsibility:** Display responses to users.

**New Functions:**

```python
def render_dispatched_response(dispatched: Dict[str, Any])
    # Main entry point - routes to type-specific renderer

def render_answer_response(dispatched: Dict[str, Any])
    # Displays answer, thinking blocks

def render_truncated_response(dispatched: Dict[str, Any])
    # Displays partial answer with truncation notice

def render_unknown_response(dispatched: Dict[str, Any])
    # Displays response with unknown finish_reason
```

Old function still works:
```python
def render_response(text: str)
    # Legacy text-based rendering
```

## Data Flow

### Normal Response (finish_reason = "stop")

```
API Response
   ↓
LLMResponse.from_api_response()
   ↓ 
LLMResponse(
    content="2 + 2 = 4",
    finish_reason="stop",
    tool_calls=[]
)
   ↓
dispatch_response()
   ↓
{
    "type": "answer",
    "content": "2 + 2 = 4",
    "has_thinking": False,
    "finish_reason": "stop"
}
   ↓
render_dispatched_response()
   ↓
"======= ANSWER ======= 
   2 + 2 = 4"
```

### Tool Call Response (finish_reason = "tool_calls")

```
API Response
   ↓
LLMResponse.from_api_response()
   ↓
LLMResponse(
    content="I need to get the weather...",
    finish_reason="tool_calls",
    tool_calls=[
        ToolCall(
            id="call_0",
            name="get_weather",
            arguments={"location": "San Francisco"}
        )
    ]
)
   ↓
dispatch_response()
   ↓
{
    "type": "tool_call_request",
    "content": "I need to get the weather...",
    "tool_calls": [ToolCall(...)],
    "finish_reason": "tool_calls"
}
   ↓
show_tool_call_request()  # Instead of render_dispatched_response()
   ↓
"======= TOOL CALLS REQUESTED =======
   [1] get_weather
       Call ID: call_0
       Arguments: {"location": "San Francisco"}
   
   NEXT STEPS
   To provide a result:
     //tool_result call_0 <result>"
```

## Conversation Integration

The `Conversation` class now stores full response metadata:

```python
# When assistant response is received
llm_response = client.chat(messages, tools=tools)
conversation.add_assistant(llm_response)

# Stored in conversation for next turn:
# If finish_reason = "stop":
{
    "role": "assistant",
    "content": "2 + 2 = 4",
    "thinking": "...",  # Extracted thinking block
}

# If finish_reason = "tool_calls":
{
    "role": "assistant",
    "content": "I need to get the weather...",
    "tool_calls": [{...}],
    "finish_reason": "tool_calls",
}

# When tool result is provided:
{
    "role": "tool",
    "tool_call_id": "call_0",
    "content": "72°F and sunny"
}
```

## Extensibility

### Adding New Finish Reason

```python
# In your code
def handle_my_finish_reason(response: LLMResponse) -> Dict[str, Any]:
    return {
        "type": "my_type",
        "content": response.content,
        # ... custom fields
    }

register_handler("my_finish_reason", handle_my_finish_reason)
```

### Adding Custom Response Renderer

```python
# In renderer.py or your own module
def render_my_type(dispatched: Dict[str, Any]):
    # Custom rendering logic
    pass

# In CLI
dispatched = dispatch_response(llm_response)
if dispatched["type"] == "my_type":
    render_my_type(dispatched)
else:
    render_dispatched_response(dispatched)
```

## Web Client Integration

This architecture is designed to be used by a web client:

```python
# Web server receives request with messages and tools
llm_response = client.chat(messages, tools=tools)

# Parse and dispatch
dispatched = dispatch_response(llm_response)

# Return JSON to browser
return json.dumps({
    "type": dispatched["type"],
    "content": dispatched["content"],
    "tool_calls": [tc.__dict__ for tc in llm_response.tool_calls],
    "finish_reason": llm_response.finish_reason
})
```

Browser receives:
- `type: "answer"` → Display answer, extract and show thinking
- `type: "tool_call_request"` → Display tool request, show UI for providing result
- `type: "truncated"` → Show partial answer, suggest increasing max_tokens
- etc.

No need to duplicate parsing/dispatching logic - same modules used by CLI and web.

## Testing

Each module can be tested independently:

```python
# Test response_handler
def test_parse_tool_call_response():
    api_response = {...}
    llm_response = parse_response(api_response)
    assert llm_response.finish_reason == "tool_calls"
    assert len(llm_response.tool_calls) == 1

# Test tool_display
def test_format_tool_call_request():
    tool_calls = [ToolCall(...)]
    output = format_tool_call_request(tool_calls)
    assert "TOOL CALLS REQUESTED" in output
    assert tool_calls[0].name in output

# Test CLI flow
def test_cli_tool_call_response():
    # CLI logic can be tested without rendering to stdout
```

## Comparison: Old vs New Architecture

### OLD
```python
# client.py returns text
reply = client.chat(messages)  # Returns: str

# CLI has to pass text to renderer
render_response(reply)  # Renders text

# Conversation stores text
conversation.add_assistant(reply)  # Stores: str

# No structure for tool_calls - lost information
```

### NEW
```python
# client.py returns structured response
llm_response = client.chat(messages)  # Returns: LLMResponse

# CLI can analyze response type and route appropriately
dispatched = dispatch_response(llm_response)
if dispatched["type"] == "tool_call_request":
    show_tool_call_request(llm_response.tool_calls)
else:
    render_dispatched_response(dispatched)

# Conversation stores full metadata
conversation.add_assistant(llm_response)  # Stores: full context

# Tool calls preserved for multi-turn workflows
```

## Benefits

1. **Modularity** - Each module has single responsibility
2. **Testability** - Each module can be tested in isolation
3. **Reusability** - Web client uses same modules
4. **Extensibility** - New finish_reason types via handler registration
5. **Maintainability** - Clear data flow, easy to understand
6. **Future-proof** - Ready for actual tool execution
7. **Type safety** - Dataclasses with clear schemas
8. **User feedback** - Clear indication of tool calls and next steps

## Next Steps (Phase 2B)

### Tool Result Automation in Prompts

Extend prompts file format:

```json
[
  {
    "prompt": "What's the weather?",
    "tools": [...],
    "tool_responses": [
      {"call_id": "call_0", "result": "72°F and sunny"}
    ]
  }
]
```

Then in CLI:
```python
# After receiving tool_calls response
if dispatched["type"] == "tool_call_request":
    if prompt.get("tool_responses"):
        # Automatically provide results from prompts file
        for tool_result in prompt["tool_responses"]:
            conversation.add_tool_result(
                tool_result["call_id"],
                tool_result["result"]
            )
        # Continue to next turn
```

### Actual Tool Execution

Create tool_executor.py:

```python
class ToolExecutor:
    def register_tool(name, callable)
    def execute(tool_call: ToolCall) -> str
```

Then in CLI:
```python
if dispatched["type"] == "tool_call_request":
    # Actually execute the tools
    executor = ToolExecutor()
    for tool_call in llm_response.tool_calls:
        result = executor.execute(tool_call)
        conversation.add_tool_result(tool_call.id, result)
    # Continue conversation
```

## References

- [OpenAI Tool Calling API](https://platform.openai.com/docs/guides/function-calling)
- [TOOL_CALL_WORKFLOW.md](./TOOL_CALL_WORKFLOW.md) - User-facing workflow
- [response_handler.py](/workspace/trtllm/clients/cli/response_handler.py) - Implementation
- [tool_display.py](/workspace/trtllm/clients/cli/tool_display.py) - Display utilities
