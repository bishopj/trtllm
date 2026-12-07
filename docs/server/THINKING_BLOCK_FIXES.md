# Thinking Block Sanitization Fixes

## Problem
The TRT-LLM client was not properly handling malformed `<think>...</think>` blocks from LLM responses:

1. **Missing opening tag**: `text</think>` - block starts without `<think>`
2. **Missing closing tag**: `<think>text` - truncated response before `</think>`
3. **Orphaned tags**: `</think>` with no corresponding opening tag
4. **Conversation poisoning**: Malformed blocks were stored in conversation history and fed back to the LLM, potentially causing confusion or errors

## Solution

### 1. Enhanced `extract_thinking()` in `renderer.py`

Improved to handle all malformed block cases:
- **Case 1**: Opening tag + no closing tag (truncated) → extract as thinking
- **Case 2**: Closing tag + no opening tag (malformed start) → extract as thinking  
- **Proper blocks**: Extract thinking and answer separately

**Key change**: Removed redundant Case 3 (it was identical to Case 2)

### 2. New `repair_thinking_block()` in `conversation.py`

Repairs malformed blocks by **inserting missing tags** before storing:
- Counts opening and closing tags
- If unbalanced, adds missing tags to balance them
- More opening tags → adds `</think>` at end
- More closing tags → adds `<think>` at start
- If already balanced → returns as-is

**Key behavior**: Ensures all thinking blocks have both opening and closing tags before they're stored in conversation history and fed back to the LLM.

### 3. Updated `Conversation.add_assistant()` in `conversation.py`

Calls `repair_thinking_block()` before storing response:
```python
def add_assistant(self, text):
    repaired_text = repair_thinking_block(text)
    self.messages.append({
        "role": "assistant",
        "content": repaired_text
    })
```

## Flow

```
LLM Response (possibly malformed)
    ↓
render_response() → extract_thinking() → Display thinking/answer to user
                                              ↓
                                    conversation.add_assistant()
                                              ↓
                                    repair_thinking_block() → Fix tags
                                              ↓
                                    Store in conversation history
                                              ↓
                              Feed back to LLM in next request (balanced)
```

## Test Cases Handled

| Input | Output | Status |
|-------|--------|--------|
| `<think>text</think>answer` | Proper blocks, extracted cleanly | ✓ |
| `<think>text` (truncated) | Thinking extracted, missing close tag added | ✓ |
| `text</think>answer` | Thinking extracted, missing open tag added | ✓ |
| `</think>answer` | Orphaned tag handled, missing open added | ✓ |
| `<think>p1</think><think>p2` | Multiple blocks with missing close, all fixed | ✓ |

## Impact

- **No more conversation poisoning** from malformed thinking blocks
- **LLM receives well-formed blocks** in every request
- **Graceful degradation** of truncated responses
- **Display remains unaffected** (extract still works on raw response)
- **Backward compatible** (balanced blocks pass through unchanged)
