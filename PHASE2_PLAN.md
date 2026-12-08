# Phase 2: Tool Calls Implementation Plan

**Goal:** Increase OpenAI compatibility from **70% → 80%** (+10%)  
**Timeline:** 7-9 hours estimated  
**Start Date:** December 8, 2026  
**Prerequisites:** Phase 1 complete (finish_reason, tool role support) ✅

---

## Overview

Phase 2 adds OpenAI-compatible tool calling support. The server will:
1. Accept tool definitions in requests
2. Format them into the LLM prompt
3. Parse tool calls from responses
4. Return properly formatted tool_calls array

This is the foundation for multi-turn tool-use workflows.

---

## Feature 1: Tool Calls Parameter Support (3-4 hours)

### What This Does

Allows clients to send tool definitions to the server:

```python
{
    "tools": [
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
    ],
    "tool_choice": "auto"  # or "none" or specific name
}
```

### Implementation Steps

#### Step 1: Extend ChatCompletionRequest Model

**File:** `server/openai_server.py`

Add fields to ChatCompletionRequest:

```python
from typing import Optional, Any, Literal

class ToolDefinition(BaseModel):
    type: Literal["function"]
    function: dict[str, Any]  # Function schema

class ChatCompletionRequest(BaseModel):
    # ... existing fields ...
    tools: Optional[list[ToolDefinition]] = None
    tool_choice: Optional[Literal["auto", "none"] | str] = None
```

**Testing:**
- Valid tool definitions parse correctly
- Invalid definitions rejected with error
- None/empty tools don't break anything
- tool_choice values validated

#### Step 2: Update Prompt Renderer

**File:** `server/prompt_renderer.py`

Modify to pass tools to template:

```python
def render_prompt(
    messages: list[Message],
    template: str,
    tools: Optional[list[ToolDefinition]] = None,
    tool_choice: Optional[str] = None
) -> str:
    env = Environment(loader=FileSystemLoader(...))
    tmpl = env.from_string(template)
    return tmpl.render(
        messages=messages,
        tools=tools or [],
        tool_choice=tool_choice or "auto"
    )
```

**Testing:**
- Templates receive tools parameter
- Empty tools list handled
- Tool formatting validated

#### Step 3: Update Jinja Template

**File:** `config/templates/qwen.jinja`

Add tool definitions block (before system message or at end):

```jinja
{% if tools %}
<tools>
{% for tool in tools %}
<tool_call>
<tool_name>{{ tool.function.name }}</tool_name>
<tool_description>{{ tool.function.description }}</tool_description>
<tool_parameters>
{{ tool.function.parameters | tojson }}
</tool_parameters>
</tool_call>
{% endfor %}
</tools>
{% endif %}
```

**Testing:**
- Tools formatted correctly in prompt
- JSON parameters preserved
- Multiple tools handled
- Empty tools list produces no output

#### Step 4: Update Chat Endpoint

**File:** `server/openai_server.py` - chat() method

```python
async def chat(request: ChatCompletionRequest) -> dict[str, Any]:
    # ... existing code ...
    
    prompt = prompt_renderer.render_prompt(
        messages=request.messages,
        template=qwen_template,
        tools=request.tools,
        tool_choice=request.tool_choice
    )
    
    response = qwen_service.generate(prompt, settings)
    
    # ... rest of response assembly ...
```

**Testing:**
- Tools passed to renderer
- Prompt includes tool definitions
- Response generated with tools context

### Success Criteria

✅ ChatCompletionRequest accepts tools and tool_choice  
✅ Tools formatted into prompt template  
✅ Request validates tool structure  
✅ 5+ unit tests passing

---

## Feature 2: Parse Tool Calls from Response (2-3 hours)

### What This Does

Extracts tool call blocks from LLM response and converts to OpenAI format:

**Input (from LLM):**
```
I'll check the weather for you.
<tool_call>
<tool_name>get_weather</tool_name>
<tool_arguments>{"location": "San Francisco"}</tool_arguments>
</tool_call>
```

**Output (to client):**
```python
{
    "tool_calls": [
        {
            "id": "call_1",
            "type": "function",
            "function": {
                "name": "get_weather",
                "arguments": '{"location": "San Francisco"}'
            }
        }
    ]
}
```

### Implementation Steps

#### Step 1: Implement parse_tool_calls() Function

**File:** `server/qwen_service.py` or new file `server/tool_parser.py`

```python
import re
import json
from dataclasses import dataclass

@dataclass
class ToolCall:
    id: str
    name: str
    arguments: dict[str, Any]

def parse_tool_calls(response_text: str) -> list[ToolCall]:
    """
    Extract tool calls from response text.
    
    Format:
    <tool_call>
    <tool_name>function_name</tool_name>
    <tool_arguments>{"key": "value"}</tool_arguments>
    </tool_call>
    """
    tool_calls = []
    
    # Pattern to match tool call blocks
    pattern = r'<tool_call>\s*<tool_name>(.*?)</tool_name>\s*<tool_arguments>(.*?)</tool_arguments>\s*</tool_call>'
    
    matches = re.finditer(pattern, response_text, re.DOTALL)
    
    for i, match in enumerate(matches):
        tool_name = match.group(1).strip()
        try:
            arguments = json.loads(match.group(2).strip())
        except json.JSONDecodeError:
            arguments = {}
        
        tool_calls.append(ToolCall(
            id=f"call_{i}",
            name=tool_name,
            arguments=arguments
        ))
    
    return tool_calls
```

**Testing:**
- Single tool call parsed correctly
- Multiple tool calls in one response
- Malformed arguments handled
- No tool calls → empty list
- Nested JSON parsed correctly

#### Step 2: Extract Content Without Tool Calls

**File:** `server/qwen_service.py` or `server/tool_parser.py`

```python
def extract_content_without_tool_calls(response_text: str) -> str:
    """Remove tool call blocks from response text."""
    pattern = r'<tool_call>.*?</tool_call>'
    return re.sub(pattern, '', response_text, flags=re.DOTALL).strip()
```

**Testing:**
- Tool calls removed
- Surrounding content preserved
- Multiple tool calls all removed
- No tool calls → content unchanged

#### Step 3: Update Response Assembly

**File:** `server/openai_server.py` - OpenAIResponse class

```python
class OpenAIResponse:
    @staticmethod
    def from_qwen(
        response: dict[str, Any],
        model: str,
        tools: Optional[list[ToolDefinition]] = None
    ) -> dict[str, Any]:
        """Assemble response with optional tool_calls."""
        
        # Parse tool calls if any
        tool_calls_list = parse_tool_calls(response["text"])
        
        # Extract content without tool calls
        content = extract_content_without_tool_calls(response["text"])
        
        # Determine finish_reason
        finish_reason = response.get("finish_reason", "stop")
        if tool_calls_list:
            finish_reason = "tool_calls"
        
        # Build message
        message = {
            "role": "assistant",
            "content": content if content else None
        }
        
        # Add tool_calls if present
        if tool_calls_list:
            message["tool_calls"] = [
                {
                    "id": tc.id,
                    "type": "function",
                    "function": {
                        "name": tc.name,
                        "arguments": json.dumps(tc.arguments)
                    }
                }
                for tc in tool_calls_list
            ]
        
        return {
            "id": f"chatcmpl-{uuid4()}",
            "object": "chat.completion",
            "created": int(time.time()),
            "model": model,
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": finish_reason
                }
            ],
            "usage": {
                "prompt_tokens": response.get("prompt_tokens", 0),
                "completion_tokens": response.get("completion_tokens", 0),
                "total_tokens": response.get("total_tokens", 0)
            }
        }
```

**Testing:**
- Tool calls extracted and formatted
- Content cleaned of tool blocks
- finish_reason set to "tool_calls" when present
- Empty content allowed when only tool_calls
- Both content and tool_calls can be present

### Success Criteria

✅ Tool calls parsed from response  
✅ Content extracted without tool call markers  
✅ OpenAI format tool_calls array assembled  
✅ finish_reason set to "tool_calls" when needed  
✅ 8+ unit tests passing

---

## Implementation Order

1. **Day 1 (3-4 hours): Tool Parameter Support**
   - Extend ChatCompletionRequest
   - Update prompt renderer
   - Update Jinja template
   - Add validation tests

2. **Day 2 (2-3 hours): Tool Call Parsing**
   - Implement parse_tool_calls()
   - Implement content extraction
   - Update response assembly
   - Add parsing tests

3. **Day 2-3 (1-2 hours): Integration Testing**
   - Multi-turn tool interactions
   - Edge cases
   - CLI updates (if needed)
   - Comprehensive test suite

---

## Testing Strategy

### Unit Tests (15+ tests)

**Tool Parameter Validation (3 tests)**
```python
def test_valid_tool_definition():
    # Single tool accepted
    
def test_invalid_tool_structure():
    # Missing required fields rejected
    
def test_tool_choice_validation():
    # Valid values: "auto", "none", function name
```

**Tool Call Parsing (5 tests)**
```python
def test_parse_single_tool_call():
    # Correct extraction of name and arguments
    
def test_parse_multiple_tool_calls():
    # Multiple calls in one response
    
def test_parse_malformed_arguments():
    # Invalid JSON handled gracefully
    
def test_parse_no_tool_calls():
    # Empty list when no tool calls
    
def test_parse_nested_json():
    # Complex arguments preserved
```

**Content Extraction (3 tests)**
```python
def test_extract_content_with_tools():
    # Tool blocks removed
    
def test_extract_content_no_tools():
    # Content unchanged when no tools
    
def test_extract_multiple_tool_calls():
    # All tool blocks removed
```

**Response Assembly (4 tests)**
```python
def test_response_with_tool_calls():
    # tool_calls array in response
    
def test_response_without_tool_calls():
    # tool_calls absent when no calls
    
def test_finish_reason_tool_calls():
    # finish_reason set to "tool_calls"
    
def test_response_content_and_tools():
    # Both content and tool_calls present
```

### Integration Tests (5+ tests)

**Full Request-Response Cycle**
```python
def test_send_tools_receive_tool_calls():
    # End-to-end workflow
    
def test_multi_turn_tool_interaction():
    # User → Assistant with tool_call → User with result → Assistant response
    
def test_tool_call_with_complex_params():
    # Nested objects, arrays, etc.
```

---

## Files to Modify

| File | Changes | Lines |
|------|---------|-------|
| `server/openai_server.py` | Add tools/tool_choice to request, update response assembly | 30-40 |
| `server/prompt_renderer.py` | Add tools parameter | 5-10 |
| `config/templates/qwen.jinja` | Add tool definitions block | 10-15 |
| `server/qwen_service.py` or new file | parse_tool_calls(), extract_content() | 40-60 |
| `tests/test_tool_calls_unittest.py` | 15+ unit tests | 300+ |

---

## Success Criteria

✅ ChatCompletionRequest accepts tools parameter  
✅ Tools formatted into prompt  
✅ Tool calls parsed from response  
✅ OpenAI-compatible tool_calls array in response  
✅ finish_reason = "tool_calls" when needed  
✅ 15+ unit tests (100% passing)  
✅ Integration tests demonstrate full workflow  
✅ Zero breaking changes  
✅ Full backward compatibility  

---

## Expected Outcome

**Compatibility Score:** 70% → 80% (+10%)

**New Capabilities:**
- Clients can send tool definitions
- Server formats tools into prompt
- Server parses tool calls from response
- OpenAI-compatible tool_calls array in response
- Multi-turn tool interactions supported

**What Still Missing (Phase 3):**
- Streaming responses (SSE)
- Advanced tool_choice options
- Tool execution monitoring

---

## Git Commit Plan

```
Phase 2 Part 1:
  Implement tool parameter support and prompt formatting
  - Add tools/tool_choice to ChatCompletionRequest
  - Update prompt renderer and template
  - Add validation tests
  Commit: "Implement tool parameter support and prompt formatting"

Phase 2 Part 2:
  Implement tool call parsing and response assembly
  - Add parse_tool_calls() function
  - Update response assembly with tool_calls array
  - Add parsing and integration tests
  Commit: "Implement tool call parsing and response assembly"

Phase 2 Part 3:
  Add comprehensive testing and documentation
  - Full test suite for tool calling
  - Multi-turn integration tests
  - User documentation
  Commit: "Add tool calling test suite and documentation"

Final:
  70% → 80% compatibility achieved
  Commit: "Phase 2 complete: Tool Calls support (70% → 80%)"
```

---

## Blockers & Risks

### Low Risk
- ✅ No new external dependencies
- ✅ No breaking changes
- ✅ Template changes are additive
- ✅ Parser is straightforward regex

### Medium Risk
- ⚠️ Tool definition format validation (must be strict)
- ⚠️ JSON argument parsing (must handle malformed gracefully)
- ⚠️ Regex for tool call extraction (must handle edge cases)

### Mitigation
- Comprehensive validation in request model
- Try/except for JSON parsing
- Thorough regex testing with fuzzing

---

## References

- OpenAI Tool Calling Docs: https://platform.openai.com/docs/guides/function-calling
- Qwen Template Support: Existing template handles tool roles
- TensorRT-LLM: Tool support via template prompting

---

**Ready to start Phase 2 implementation!**
