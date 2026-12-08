# Phase 2: CLI Improvements and Enhanced Response Display

## Phase 2A: Modular Tool Call Response Display ✅ COMPLETE
**Status**: Done (commits: b6da5b7, 0c165b1)
**Improvements**:
- Refactored response handling into separate modules
- Created `response_handler.py` for structured response parsing
- Created `tool_display.py` for tool-aware formatting
- Updated `renderer.py` with type-specific renderers
- Thinking blocks now extracted and displayed separately

## Phase 2B: Enhanced Tool Call Display ✅ COMPLETE
**Status**: Done (latest changes)
**Improvements**:
1. **Display LLM thinking blocks with tool calls**
   - When LLM decides to call tools, show why (the thinking)
   - Format: `LLM THINKING` section before tool request
   - Helps debug and understand tool selection logic

2. **Show tool arguments instead of just call_id**
   - Before: `Tools: get_weather(call_0), search(call_1)`
   - After: Shows full arguments inline:
     ```
     [1] get_weather
         Arguments: {"location": "San Francisco, CA", "unit": "fahrenheit"}
     ```
   - Much more informative for understanding what the LLM will do

## Phase 2C: Rich Markdown Rendering (PLANNED)
**Purpose**: Enhance CLI readability with styled markdown
**What to add**:
- Use Rich library for syntax-highlighted output
- Render markdown headers with colors
- Render tables with borders
- Render code blocks with syntax highlighting
- Render lists with bullets/icons

**Files to update**:
- `tool_display.py`: Use `rich.markdown.Markdown` for content display
- `renderer.py`: Use Rich for thinking/answer sections
- `requirements.txt`: Add `rich` dependency

**Expected benefits**:
- Better visual hierarchy for sections
- Easier to scan long responses
- Tables render properly formatted
- Code blocks highlighted

## Phase 2D: Web Client Foundation (PLANNED)
**Purpose**: Create web API layer for browser access
**What to add**:
- FastAPI server wrapping the CLI client
- JSON endpoints for chat, tools, status
- WebSocket for streaming responses
- Use same `response_handler` and `tool_display` modules
- Format responses as JSON instead of text

**Files to create**:
- `web_server.py`: FastAPI application
- `api_routes.py`: Chat/tools/status endpoints
- `websocket_handlers.py`: Streaming support
- `static/index.html`: Basic web UI

**Integration**:
- CLI client becomes a library (move core logic to `llm_client.py`)
- Web server imports and uses same modules
- Both share response parsing/display logic

## Implementation Priority

1. **Phase 2B** (DONE) - Improves debugging visibility immediately
2. **Phase 2C** (NEXT) - Makes CLI output visually appealing
3. **Phase 2D** (AFTER C) - Enables web browser access

## Technical Notes

### Tool Call Response Format
When `finish_reason="tool_calls"`:
- Extract thinking from `<think>...</think>` blocks
- Display LLM's reasoning to user
- Show all tool arguments (not just call_id)
- Provide instructions for tool result input
- Store thinking block in conversation for context

### Markdown Rendering Strategy
Phase 2C will add Rich:
```python
from rich.markdown import Markdown
from rich.console import Console

console = Console()
response_text = "## Heading\n\nSome *bold* text"
console.print(Markdown(response_text))
```

### Reusability Across Clients
Both CLI and web benefit from modular design:
- `response_handler.py` - Used by both
- `tool_display.py` - Used by both
- `renderer.py` - CLI specific (has text formatting)
- Web would have `web_renderer.py` (JSON output)

## Testing Checklist

- [x] Tool calls display with arguments
- [x] Thinking blocks shown with tool calls
- [x] Normal responses work (extract thinking)
- [x] Batch mode shows compact summary
- [x] Interactive mode shows full details
- [ ] Rich markdown rendering (Phase 2C)
- [ ] Web server endpoints (Phase 2D)
