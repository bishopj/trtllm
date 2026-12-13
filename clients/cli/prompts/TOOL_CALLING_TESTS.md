# Tool Calling Test Prompts

This document describes the tool calling test prompts included in `test_prompts_example2.json`.

## Overview

The test prompts file includes examples that demonstrate tool calling functionality for reproducible testing. When you run the client with the `--prompts` option, it will execute each prompt in sequence, including those with tool definitions.

Prompt-file entries also support the interactive `//` commands. For example,
`{"prompt": "//image Describe this picture? ./photo1.webp"}` sends the image
with the question; an optional `tools` field applies to that request as well.
Image paths are relative to the client's working directory. To send text
starting with `//` literally, start it with `////` instead. Commands in prompt
files execute just as they do interactively, including administrative commands.
For multiple images, separate the question from space-separated paths with
`--`, for example `//image Compare these -- "./photo1.webp" "./photo2.jpeg"`.
In JSON strings, escape the quotation marks around the paths. Earlier images
are replaced by placeholders by default, so repeat a path when an image must be
examined again.

## Usage

```bash
# Run the test prompts with tool calling examples
python3 trtllm_client.py --prompts prompts/test_prompts_example2.json
```

## Prompt Structure

The prompts file supports three formats:

### 1. Simple String Format
```json
["What is 2+2?", "Solve x + 5 = 10"]
```

### 2. Object Format (with metadata)
```json
[
  {"prompt": "What is 2+2?", "category": "math"},
  {"prompt": "What is AI?", "category": "general"}
]
```

### 3. Object Format with Tools (NEW)
```json
[
  {
    "prompt": "What is the weather?",
    "category": "tool_calling",
    "tools": [
      {
        "type": "function",
        "function": {
          "name": "get_weather",
          "description": "Get current weather for a location",
          "parameters": {
            "type": "object",
            "properties": {
              "location": {"type": "string"}
            },
            "required": ["location"]
          }
        }
      }
    ]
  }
]
```

## Test Prompts in test_prompts_example2.json

### Basic Prompts (No Tools)
1. **Solve for x** - Basic math problem
   - No tools
   - Should respond with normal text

2. **What is 2+2?** - Simple arithmetic
   - No tools
   - Should respond with normal text

3. **What is artificial intelligence?** - General knowledge
   - No tools
   - Should respond with normal text

4. **Explain quantum computing** - Complex concept
   - No tools
   - Should respond with normal text

5. **Top 3 programming languages** - Opinion/knowledge
   - No tools
   - Should respond with normal text

### Tool Calling Prompts

#### 6. Weather Query with Single Tool
**Prompt:** "What is the weather like in San Francisco?"

**Tool:** `get_weather`
- Accepts location and optional temperature unit
- Tests single tool definition and calling

**Expected Behavior:**
- Server receives tool definition
- LLM may choose to call the tool
- If `finish_reason == "tool_calls"`, tool was invoked
- Response includes `tool_calls` array with:
  - `id`: Unique call identifier
  - `function.name`: "get_weather"
  - `function.arguments`: JSON string with location

**Verification Checklist:**
- ✅ Tool definition accepted by server
- ✅ Tool injected into LLM prompt
- ✅ If tool called: `finish_reason == "tool_calls"`
- ✅ Tool calls returned in proper OpenAI format
- ✅ Tool parameters correctly parsed

#### 7. Multi-Tool Query with Search and Calculator
**Prompt:** "Search for information about machine learning and also find articles about deep learning"

**Tools:** 
1. `search` - Search the web for information
   - Accepts query and optional max_results
2. `calculator` - Perform mathematical calculations
   - Accepts mathematical expression

**Expected Behavior:**
- Server receives two tool definitions
- LLM may choose to call one or both tools
- If multiple tools: `tool_calls` array contains multiple entries
- Each tool call has unique ID, name, and arguments

**Verification Checklist:**
- ✅ Multiple tool definitions accepted
- ✅ Tools properly formatted in prompt
- ✅ LLM can choose multiple tools
- ✅ Each tool call has unique ID
- ✅ Correct tool names in responses
- ✅ Parameters correctly extracted

## Running the Tests

### Quick Test (All Prompts)
```bash
python3 trtllm_client.py --prompts prompts/test_prompts_example2.json
```

### Expected Output
```
Loaded 7 prompts from prompts/test_prompts_example2.json

> Solve for x in the equation x + 5 = 10
Assistant: x = 5
...

> What is the weather like in San Francisco?
[with 1 tool(s)]
Assistant used tool: get_weather
  Arguments: {"location": "San Francisco"}
...

> Search for information about machine learning and also find articles about deep learning
[with 2 tool(s)]
Assistant used tools: search, calculator
  Search: {"query": "machine learning"}
  Search: {"query": "deep learning"}
...

All prompts processed.
```

## Verification Workflow

After making changes to tool calling implementation:

1. **Run the test prompts:**
   ```bash
   python3 trtllm_client.py --prompts prompts/test_prompts_example2.json
   ```

2. **Verify basic prompts (1-5):**
   - Non-tool prompts still work normally
   - Responses are coherent and relevant
   - No unexpected tool calls

3. **Verify single tool (6):**
   - Tool definition accepted
   - If tool is called, check:
     - `finish_reason == "tool_calls"`
     - `tool_calls` array present
     - Tool name is "get_weather"
     - Parameters include location

4. **Verify multi-tool (7):**
   - Two tool definitions accepted
   - If tools are called, check:
     - Multiple entries in `tool_calls` array
     - Each has unique ID
     - Tool names are "search" and/or "calculator"
     - Each has correct parameters

## Backward Compatibility

The new tool-calling feature is fully backward compatible:

- ✅ Old prompt files (simple strings) still work
- ✅ Prompts without tools ignored gracefully
- ✅ Interactive mode unchanged
- ✅ Non-tool responses unaffected

## Example: Custom Tool Calling Prompts

To create your own tool calling tests, use this template:

```json
[
  {
    "prompt": "Your question that might use a tool?",
    "category": "tool_calling",
    "tools": [
      {
        "type": "function",
        "function": {
          "name": "tool_name",
          "description": "What this tool does",
          "parameters": {
            "type": "object",
            "properties": {
              "param1": {
                "type": "string",
                "description": "First parameter"
              },
              "param2": {
                "type": "integer",
                "description": "Second parameter"
              }
            },
            "required": ["param1"]
          }
        }
      }
    ]
  }
]
```

## Logging and Debugging

Enable debug logging to see tool calling details:

```bash
# View tool call details in logs
export DEBUG=1
python3 trtllm_client.py --prompts prompts/test_prompts_example2.json
```

Log output will show:
- Payloads sent to server (including tools)
- Raw responses from server
- Tool calls parsed from response
- Finish reason for each response

## Integration with CI/CD

These prompts can be used in automated testing:

```bash
#!/bin/bash
# test_tool_calling.sh

# Start server
./scripts/dev-start-server.sh

# Run tool calling tests
python3 clients/cli/trtllm_client.py --prompts clients/cli/prompts/test_prompts_example2.json

if [ $? -eq 0 ]; then
  echo "✅ Tool calling tests passed"
else
  echo "❌ Tool calling tests failed"
  exit 1
fi
```

## Troubleshooting

### "Tool definition not accepted"
- Check tool format matches OpenAI specification
- Verify required fields: type, function, name, description, parameters

### "Tool not called when expected"
- LLM may choose not to use tools (especially if prompt doesn't require them)
- Check server logs for prompt injection
- Verify tools are present in payload

### "Invalid tool call in response"
- Check tool call format in raw response
- Verify finish_reason is "tool_calls"
- Check tool names match definitions

### "AttributeError in test"
- Ensure prompts are dicts, not strings
- Check JSON file is valid (use `python3 -m json.tool`)
- Verify tools field is optional (gracefully ignored if missing)

## See Also

- [README.md](../../../README.md) - Project overview
- [CLI_TOOL_SUPPORT.md](../../../CLI_TOOL_SUPPORT.md) - Tool support documentation
- [PHASE2_PROGRESS.md](../../../PHASE2_PROGRESS.md) - Tool calling implementation
