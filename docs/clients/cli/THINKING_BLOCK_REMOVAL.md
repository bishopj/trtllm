# Thinking Block Removal Fix

## Problem

Previous implementation stored repaired thinking blocks in conversation history, which could confuse the LLM:
- The LLM would see its own previous internal reasoning when messages were fed back
- Malformed thinking blocks that were "repaired" with added tags could look unnatural
- The thinking process wasn't meant for the LLM to see again in subsequent requests

## Solution

Modified `Conversation.add_assistant()` to:
1. **Repair** malformed thinking blocks first (ensure complete tags)
2. **Remove** the entire thinking block from stored message
3. **Store** only the answer portion in conversation history

## Behavior Changes

### Before
```
LLM Response (raw):       "<think>reasoning</think>The answer is 42"
Stored in conversation:   "<think>reasoning</think>The answer is 42"
Sent back to LLM:         Includes thinking block
```

### After
```
LLM Response (raw):       "<think>reasoning</think>The answer is 42"
Repair step:              (verify tags are balanced)
Remove step:              Strip thinking block
Stored in conversation:   "The answer is 42"
Sent back to LLM:         No thinking block
```

## Edge Cases Handled

| Case | Raw Input | Stored |
|------|-----------|--------|
| Proper block | `<think>reasoning</think>Answer` | `Answer` |
| Truncated (no close) | `<think>reasoning\nAnswer` | `[No answer content]` |
| Malformed (no open) | `reasoning</think>\nAnswer` | `Answer` |
| Only thinking block | `<think>reasoning</think>` | `[No answer content]` |
| Multiple blocks | `<think>p1</think>text<think>p2</think>more` | `textmore` |

## Why Two-Step Process?

**Step 1 - Repair**: Ensures thinking blocks are complete with balanced tags
- Protects against incomplete removal
- Makes edge cases predictable
- Guarantees pattern matching will work

**Step 2 - Remove**: Strips out all thinking blocks using regex
- Cleans the content completely
- Uses pattern: `<think>.*?</think>` with DOTALL flag
- Works with multiline thinking content

## Code Flow

```
add_assistant(text)
    ↓
repair_thinking_block(text)  → Ensure tags balanced
    ↓
pattern.sub("", repaired_text)  → Remove all <think>...</think>
    ↓
strip() → Clean whitespace
    ↓
Store in conversation history
```

## Benefits

✓ **LLM won't see its own thinking** in subsequent requests  
✓ **Cleaner conversation history** without internal reasoning  
✓ **Prevents confusion** from malformed thinking blocks  
✓ **Graceful handling** of truncated responses  
✓ **Fallback message** `[No answer content]` when only thinking exists

## Impact on Testing

When using JSON test files:
- Conversation stored WITHOUT thinking blocks
- Subsequent prompts won't be polluted by previous thinking
- More predictable LLM responses
- Better for regression testing

## Related Files

- `conversation.py` - Modified `add_assistant()` method
- `renderer.py` - Displays thinking blocks to user (unchanged)
- `trtllm_client.py` - Calls both display and storage

## Verification

All test cases pass:
- ✓ Proper thinking blocks removed cleanly
- ✓ Truncated blocks handled gracefully
- ✓ Malformed blocks fixed and removed
- ✓ Multiple blocks all removed
- ✓ No thinking tags remain in stored messages
- ✓ Syntax validation passed
