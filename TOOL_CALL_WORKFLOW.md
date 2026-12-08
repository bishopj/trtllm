# Tool Call Workflow Analysis

## Current Issue

When running test prompts with tool definitions, the client correctly sends the tools to the server, the server correctly identifies that it should use tools (finish_reason = "tool_calls"), and the tool_calls are present in the response. **However, nothing is displayed in the ANSWER section**.

This is **actually correct behavior**, not a bug!

## Understanding the Tool Call Flow

### OpenAI Chat Completions API Workflow

1. **User sends prompt with tool definitions**
   - Client sends: `POST /v1/chat/completions` with `tools` array
   - Each tool has: `type`, `function.name`, `function.description`, `function.parameters`

2. **LLM decides to use a tool**
   - LLM returns `finish_reason = "tool_calls"`
   - LLM returns `tool_calls` array with:
     - `id`: unique identifier (e.g., "call_0")
     - `type`: "function"
     - `function.name`: which tool to call
     - `function.arguments`: JSON string of parameters
   - LLM may also return partial `content` with thinking/reasoning

3. **Client executes the tool (simulated or real)**
   - Client calls the actual tool function
   - Gets back result/output
   - Formats as a "tool" role message

4. **Client sends tool result back to LLM**
   - Sends new message with:
     - `role`: "tool"
     - `tool_call_id`: matches the tool call ID from step 2
     - `content`: the result/output from executing the tool
   - Repeats from step 1 until `finish_reason = "stop"`

5. **LLM generates final response**
   - After processing tool results
   - Returns `finish_reason = "stop"`
   - Returns actual answer in `content`

## Example Flow

```
1. User: "What is the weather in San Francisco?"
   Client sends: messages=[...], tools=[get_weather]
   
2. Server responds:
   finish_reason: "tool_calls"
   tool_calls: [
     {id: "call_0", function: {name: "get_weather", arguments: "{\"location\": \"San Francisco\"}"}}
   ]
   content: "[No answer content]" or empty

3. Client recognizes finish_reason="tool_calls"
   >> SHOULD display: "LLM wants to call tool: get_weather(location='San Francisco')"
   >> SHOULD wait for tool result input OR simulate tool call

4. User provides tool result:
   "//tool_result call_0 72 degrees and sunny"
   
5. Client sends:
   messages=[..., 
     {role: "assistant", content: "", tool_calls: [...]},
     {role: "tool", tool_call_id: "call_0", content: "72 degrees and sunny"}
   ]
   
6. Server responds:
   finish_reason: "stop"
   content: "The weather in San Francisco is 72 degrees and sunny..."

7. Client displays ANSWER section
```

## Current Implementation Status

### ✅ Working
- Server correctly detects when tools should be called
- Server returns correct `finish_reason = "tool_calls"`
- Server includes valid `tool_calls` array in response
- Client logs all this correctly to debug logs
- Client can accept `//tool_result` command to send tool results

### ⚠️ Needs Improvement
- `client.chat()` returns only the text content, not tool_calls or finish_reason
- Conversation stores "[No answer content]" as the assistant message when tool_calls happen
- Renderer doesn't know about tool_calls, so displays nothing (which is correct, but not explained)
- No user feedback indicating that tools were called and what they're waiting for
- No way to automatically provide tool results in --prompts mode

## What Needs to Be Fixed

### Phase 2A: Display Tool Calls to User

The client should:
1. Return tool_calls and finish_reason from `client.chat()`
2. When finish_reason="tool_calls", display:
   ```
   TOOL CALLS REQUESTED:
   
   Tool: get_weather
   Arguments: {"location": "San Francisco, CA"}
   Call ID: call_0
   
   Waiting for tool result...
   Enter: //tool_result call_0 <result>
   ```

3. Store tool_calls in conversation for the next turn

### Phase 2B: Support Tool Results in Prompts File

Extend the prompts JSON format to support tool call responses:

```json
[
  {
    "prompt": "What is the weather in San Francisco?",
    "tools": [...],
    "tool_result": {
      "call_id": "call_0",
      "result": "72 degrees and sunny"
    }
  }
]
```

Or support multi-turn tool sequences:

```json
[
  {
    "prompt": "What is the weather in San Francisco?",
    "tools": [...],
    "expect_tool_calls": true,
    "tool_responses": [
      {"call_id": "call_0", "result": "72 degrees and sunny"}
    ]
  }
]
```

### Phase 2C: Proper Conversation Storage

The `add_assistant()` method should:
1. Accept tool_calls and finish_reason
2. Store tool_calls in the message
3. Properly format for next chat() call

```python
def add_assistant(self, text, finish_reason="stop", tool_calls=None):
    # ... existing code ...
    
    message = {
        "role": "assistant",
        "content": clean_content if clean_content else "[No answer content]",
        "thinking": thinking_content if thinking_content else None,
    }
    
    # Add tool_calls if present
    if tool_calls:
        message["tool_calls"] = tool_calls
    
    self.messages.append(message)
```

## Testing the Current Implementation

### Interactive Mode
```bash
$ python3 clients/cli/trtllm_client.py

> What is the weather in San Francisco?
[with 1 tool(s)]

(Nothing displays because there's no answer content)

> //tool_result call_0 72 degrees and sunny

(Tool result added to conversation)

(Next prompt will include the tool result)
```

### Batch Mode (Requires Phase 2B Changes)
```bash
$ python3 clients/cli/trtllm_client.py --prompts test_prompts_example2.json
```

Currently, prompts 6 and 7 will show no answer because there's no tool result provided.

## Why This is Actually Correct

According to the OpenAI API specification, when `finish_reason = "tool_calls"`:
- The response does NOT contain a user-facing answer yet
- The LLM is **requesting** that tools be called
- The calling application must:
  1. Identify which tools to call from tool_calls array
  2. Execute those tools
  3. Send results back to the LLM
  4. Wait for the LLM's final response

So showing "[No answer content]" or empty answer is **correct** - the LLM hasn't generated the final answer yet!

## Next Steps

1. **Phase 2A** (Current Priority): Modify client to return and display tool calls
   - Update `client.chat()` to return dict with content, finish_reason, tool_calls
   - Update `render_response()` to handle tool_calls
   - Display clear message about which tools were called

2. **Phase 2B**: Support tool results in prompts file
   - Extend JSON format to include tool responses
   - Automatically send tool results after tool call responses

3. **Phase 2C**: Full conversation management
   - Properly store tool_calls in conversation
   - Ensure they're included in next chat() payload

## References

- [OpenAI Tool Use Guide](https://platform.openai.com/docs/guides/function-calling)
- [OpenAI Chat Completions API](https://platform.openai.com/docs/api-reference/chat/create)
- OpenAI Specification: When finish_reason="tool_calls", the content field may be empty or contain reasoning
