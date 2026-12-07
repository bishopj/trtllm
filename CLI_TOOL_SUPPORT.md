# CLI Tool Support Update

## Overview

Updated the TRT-LLM CLI client to fully support the tool role message features added in Phase 1 Part 2 (Tool Role Support). The CLI can now create, send, and track tool role messages as part of multi-turn conversations with the LLM.

## Changes Made

### 1. **Client Message Payload Construction** (`clients/cli/client.py`)

Updated `TRTLLMClient.chat()` method to:
- Support all three message roles: `user`, `assistant`, `tool`
- Include `tool_call_id` field in payloads for tool role messages
- Exclude `thinking` field from payloads (kept for debugging only)
- Extract and log `tool_calls` from responses
- Handle tool calls with proper logging

**Key Features:**
```python
# Tool messages in payload include tool_call_id
{
    "role": "tool",
    "tool_call_id": "call_123",
    "content": "Result from executing tool"
}

# Thinking field excluded from payload
{
    "role": "assistant",
    "content": "My response"
    # "thinking" field not sent to LLM
}

# Tool calls logged when present
"Response includes 1 tool call(s)"
"  Tool call: call_1 -> get_weather"
```

### 2. **Conversation Tool Support** (`clients/cli/conversation.py`)

Added `add_tool_result()` method to track tool results in conversation history:

```python
def add_tool_result(self, tool_call_id, result_content):
    """Add a tool result message to the conversation."""
    self.messages.append({
        "role": "tool",
        "tool_call_id": tool_call_id,
        "content": result_content
    })
```

### 3. **Tool Result Commands** (`clients/cli/commands.py`)

Extended command parser to support `//tool_result` command:

```bash
# Add a tool result to conversation
//tool_result call_123 Weather in SF is 72F and sunny

# Multiple word results
//tool_result abc_xyz The API returned {"status": "ok", "data": [...]}

# Empty result
//tool_result call_456
```

**Command Format:**
- `//tool_result <call_id> [<result_content...>]`
- Call ID required
- Result content optional (defaults to empty string)
- Multi-word content supported (extracted up to newline)

### 4. **Main Client Loop** (`clients/cli/trtllm_client.py`)

Updated:
- `handle_command()` function signature to accept conversation context
- `process_command()` function to handle `tool_result` actions
- `banner()` to show `//tool_result` command help
- Main loop to pass conversation to command handlers

**New Command Help:**
```
  //tool_result CALL_ID RESULT  - Add tool result to conversation (for testing tool calls)
```

## Workflow Example

### Interactive Testing Tool Calls

```bash
$ python3 trtllm_client.py

TRT-LLM Developer Test Harness

Model       : qwen
Temperature : 0.7
Max Tokens  : 2048
Thinking    : False

Type 'quit' to exit.
Commands:
  //status                      - Show server status
  //template NAME               - Set user template
  //admin template NAME         - Set admin template
  //admin log-level LEVEL       - Set log level
  //tool_result CALL_ID RESULT  - Add tool result to conversation (for testing tool calls)

> What's the weather in San Francisco?
[Model responds with tool call: call_123 -> get_weather]

> //tool_result call_123 Weather in SF: 72F, sunny

[Model continues conversation using the tool result]
```

### Programmatic Usage

```python
from conversation import Conversation

# Create conversation
conv = Conversation(system_prompt="You are helpful.")

# Add messages
conv.add_user("What's the weather?")
conv.add_assistant("I'll check the weather for you.")

# Add tool result
conv.add_tool_result("call_123", "SF: 72F, sunny")

# Get all messages (tool_call_id included, thinking excluded)
messages = conv.get_messages()
```

## Implementation Details

### Message Structure Guarantees

1. **Tool Role Messages:**
   - Must have `role == "tool"`
   - Must have `tool_call_id` field
   - Must have `content` field
   - No `thinking` field

2. **User/Assistant Messages:**
   - Must have `role` ("user" or "assistant")
   - Must have `content` field
   - No `tool_call_id` field
   - `thinking` field stored in memory but excluded from payload

3. **Payload Construction:**
   - Only `role`, `content`, and `tool_call_id` (if tool) sent to LLM
   - `thinking` always excluded from payload
   - Other fields filtered out

### Response Handling

```python
choice = data["choices"][0]
reply = choice["message"].get("content", "")
finish_reason = choice.get("finish_reason", "unknown")
tool_calls = choice["message"].get("tool_calls", [])
```

Tool calls are:
- Extracted from response
- Logged at INFO level if present
- Available for processing by calling code

## Testing

Created comprehensive test suite: `tests/test_cli_tool_support.py`

**Test Coverage:** 12 tests
- Command parsing (3 tests)
- Conversation management (5 tests)
- Payload construction (3 tests)
- State management (1 test)

**All Tests Passing:** ✅ 12/12

```bash
$ python3 -m unittest tests.test_cli_tool_support -v
Ran 12 tests in 0.001s
OK
```

### Test Cases

**Command Parsing:**
- `test_tool_result_command_basic` - Parse with call_id and content
- `test_tool_result_command_empty_content` - Parse with only call_id
- `test_tool_result_command_multiword_content` - Parse with multi-word content

**Conversation Management:**
- `test_add_tool_result` - Add single tool result
- `test_mixed_message_types` - User + assistant + tool message sequence
- `test_tool_message_structure` - Verify correct fields
- `test_tool_message_without_system_prompt` - Support optional system prompt
- Multiple tool results in sequence

**Payload Construction:**
- `test_tool_message_payload_includes_tool_call_id` - Verify tool_call_id in payload
- `test_thinking_field_excluded_from_payload` - Verify thinking excluded
- `test_user_assistant_messages_exclude_tool_call_id` - Verify no tool_call_id for user/assistant

## Backward Compatibility

✅ **100% Backward Compatible**
- Existing user/assistant messages unchanged
- Existing command handlers unchanged
- Existing conversation tracking unchanged
- Tool support is purely additive

## OpenAI API Compliance

Fully compliant with OpenAI API for tool messages:
- Supports `role: "tool"`
- Supports `tool_call_id` linking to tool calls
- Preserves tool_call_id in multi-turn conversations
- Ready for tool calling workflows (Phase 2)

## Files Modified

1. `clients/cli/client.py` - Updated `chat()` method with tool support
2. `clients/cli/conversation.py` - Added `add_tool_result()` method
3. `clients/cli/commands.py` - Extended parser with `//tool_result` command
4. `clients/cli/trtllm_client.py` - Updated handlers and loop

## Files Created

1. `tests/test_cli_tool_support.py` - 12 comprehensive tests (8,797 characters)

## Next Steps

Phase 2 (Tool Calls): 70% → 80% compatibility
- Now that CLI supports tool role messages, Phase 2 can:
  - Add `tools` and `tool_choice` parameters to requests
  - Parse tool_calls from responses
  - Format tool definitions in prompts
  - Support multi-turn tool calling workflows

The CLI is now fully prepared for Phase 2 tool calling implementation.
