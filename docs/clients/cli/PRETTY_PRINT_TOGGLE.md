# Pretty-Print Toggle (//pp command)

## Overview

The CLI client now supports toggling between Rich-formatted output and plain text via the `//pp` command.

**Motivation**: While Rich formatting makes responses beautiful, the side borders can interfere with copying text. The top/bottom-only borders maintain readability while allowing easy copying.

## Commands

### `//pp on`

Enable Rich formatting with enhanced styling:
- Markdown syntax highlighting
- Code block formatting
- Colored panels with top/bottom borders only
- Emoji indicators (🤔 for thinking, 💬 for answers)

```
> //pp on
pretty print enabled
```

### `//pp off`

Disable Rich formatting and show raw plain text:
- No formatting, colors, or borders
- Pure text output (useful for piping/logging)
- Same content, cleaner for copying

```
> //pp off
pretty print disabled
```

## Default Behavior

By default, pretty-print is **enabled** (use_rich=True).

You can override at startup via environment variable:
```bash
export TRTLLM_USE_RICH=false
python3 trtllm_client.py
```

## Box Styling

When pretty-print is enabled, response panels use a **TopBottomBox** style:

```
════════════════════════════════════════════════════════════════
🤔 LLM THINKING
════════════════════════════════════════════════════════════════
I need to call the weather tool to get the temperature...
════════════════════════════════════════════════════════════════
```

**Key Features:**
- **No side borders** (│ characters removed) → easy text selection and copying
- **Top and bottom borders** (═══) → visual separation and readability
- **Titles with emojis** → clear section identification
- **Colored text** → visual hierarchy (blue for thinking, green for answers)

## Thinking Blocks

Thinking blocks are now **always displayed** (when present):

**With pretty-print ON:**
```
════════════════════════════════════════════════════════════════
🤔 LLM THINKING
════════════════════════════════════════════════════════════════
Let me break this problem down...
════════════════════════════════════════════════════════════════

════════════════════════════════════════════════════════════════
💬 ANSWER
════════════════════════════════════════════════════════════════
Here's the solution...
════════════════════════════════════════════════════════════════
```

**With pretty-print OFF:**
```
<think>
Let me break this problem down...
</think>

Here's the solution...
```

## Tool Calling Display

Tool calls also display thinking when pretty-print is enabled:

```
════════════════════════════════════════════════════════════════
🤔 LLM THINKING
════════════════════════════════════════════════════════════════
The user asked for weather in San Francisco.
I should use the get_weather tool.
════════════════════════════════════════════════════════════════

🔧 TOOL CALLS REQUESTED
════════════════════════════════════════════════════════════════

[1] get_weather
Call ID: call_0
Arguments:
  {
    "location": "San Francisco"
  }

📝 NEXT STEPS
════════════════════════════════════════════════════════════════
To provide a result for get_weather(call_0):
//tool_result call_0 <result>

Example:
//tool_result call_0 {"temperature": 72}
```

## Use Cases

### For Interactive Use
- **pp on** (default): Best for readability and debugging
- Rich formatting helps distinguish sections
- Thinking blocks show LLM reasoning

### For Testing/Logging
- **pp off**: Better for reproducible tests
- Easy to compare outputs
- No ANSI color codes in logs

### For Automated Processing
- **pp off**: Easy to parse and grep
- Clean output for piping
- No formatting surprises

## Implementation Details

### Configuration
- `Config.use_rich` - Boolean flag (default: True)
- Can be toggled with `//pp on/off` commands
- Affects all subsequent responses
- Does not affect server communication

### Rendering Modules
- **rich_renderer.py** - Uses TopBottomBox for responses
- **rich_tool_display.py** - Uses TopBottomBox for tool calls
- **renderer.py** - Plain text fallback (unchanged)
- **tool_display.py** - Plain text tool calls (unchanged)

### TopBottomBox Implementation
```python
class TopBottomBox(Box):
    """Custom box with only top/bottom borders for easy copying."""
    def __init__(self):
        super().__init__(
            "    \n"      # top (spaces only - no border)
            "    \n"      # mid (spaces only - no border)
            "════\n"      # bottom (═ line)
            "    "        # vert (spaces only - no border)
        )
```

## Examples

### Session 1: Interactive Debugging
```
> What's the capital of France?
════════════════════════════════════════════════════════════════
💬 ANSWER
════════════════════════════════════════════════════════════════
The capital of France is Paris.
════════════════════════════════════════════════════════════════

> //pp off
pretty print disabled

> Name 5 European capitals
The European capitals are:
1. Paris (France)
2. London (United Kingdom)
3. Berlin (Germany)
4. Rome (Italy)
5. Madrid (Spain)

> //pp on
pretty print enabled
```

### Session 2: Testing Tool Calls
```
$ TRTLLM_USE_RICH=false python3 trtllm_client.py --prompts test_prompts.json

> What's the weather?
<think>
I should call get_weather with location parameter
</think>

[Tools: get_weather(call_0, location="New York")]
```

## See Also

- [Response Modularization](./RESPONSE_MODULARIZATION.md)
- [Tool Calling Workflow](./TOOL_CALLING_WORKFLOW.md)
- [Rich Rendering](./RICH_RENDERING.md)
