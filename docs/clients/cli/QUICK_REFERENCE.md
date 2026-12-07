# Quick Reference: Thinking Block Storage & Filtering

## What Changed?

### Before
```
LLM Response
  ↓
Stored in conversation with thinking blocks
  ↓
Next request: Thinking blocks re-sent to LLM
  ↓
❌ Thinking accumulates and confuses LLM
```

### After
```
LLM Response
  ↓
Extract thinking blocks → Store in "thinking" field
Remove from content → Store clean text
  ↓
Next request: Filter to send only content
  ↓
✅ LLM receives clean context
✅ Thinking preserved for debugging
```

---

## Message Format

### What Gets Stored
```python
{
    "role": "assistant",
    "content": "Clean answer without thinking tags",
    "thinking": "Internal reasoning or None"
}
```

### What Gets Sent to LLM
```python
{
    "role": "assistant",
    "content": "Clean answer without thinking tags"
}
# thinking field is filtered out before transmission
```

---

## Key Features

| Feature | Status | Details |
|---------|--------|---------|
| Thinking extraction | ✅ | Automatic via regex in add_assistant() |
| Thinking storage | ✅ | Separate field for debugging/analysis |
| Thinking filtering | ✅ | Removed before sending to LLM |
| Multiple blocks | ✅ | Joined with `\n---\n` separator |
| Malformed blocks | ✅ | Repaired before extraction |
| Content cleaning | ✅ | All thinking tags removed |
| Backward compatible | ✅ | User messages unchanged |

---

## Code Locations

### conversation.py
**Lines 11-43**: `repair_thinking_block()` function
- Fixes missing open/close tags
- Ensures balanced thinking tags

**Lines 71-100**: `add_assistant()` method
- Repairs malformed blocks
- Extracts thinking blocks
- Removes from content
- Stores both separately

### client.py
**Lines 15-40**: `chat()` method
- Filters messages before creating payload
- Extracts only "role" and "content"
- Excludes "thinking" field

---

## Usage Examples

### Access Stored Thinking
```python
conversation = Conversation()
# ... chat happens ...

for msg in conversation.get_messages():
    if msg["role"] == "assistant":
        if msg.get("thinking"):
            print(f"💭 Thinking: {msg['thinking']}")
        print(f"📝 Answer: {msg['content']}")
```

### Run Interactive Mode
```bash
python trtllm_client.py
```

### Run Batch Test Mode
```bash
python trtllm_client.py --prompts test_prompts.json
```

---

## Data Flow

```
Step 1: LLM Response Received
├─ "The answer is <think>2+2=4</think> 4"

Step 2: Repair
├─ Balanced tags (if needed)
└─ "<think>2+2=4</think> The answer is 4"

Step 3: Extract & Store
├─ thinking: "2+2=4"
├─ content: "The answer is 4"
└─ Stored in message dict

Step 4: Next Request (Automatic Filtering)
├─ Read message with "thinking" field
├─ Create payload with only "role" & "content"
├─ Exclude "thinking" field
└─ Send to LLM

Result: LLM never sees thinking blocks!
```

---

## Testing

### Quick Test
```python
from conversation import Conversation

conv = Conversation()
conv.add_user("What is 2+2?")
conv.add_assistant("The answer is <think>2 + 2 = 4</think> 4.")

msg = conv.get_messages()[1]
print(f"Content: {msg['content']}")      # "The answer is  4."
print(f"Thinking: {msg['thinking']}")    # "2 + 2 = 4"
print(f"<think> in content: {'<think>' in msg['content']}")  # False
```

### Verify Filtering
```python
from client import TRTLLMClient

client = TRTLLMClient(config)
messages = [
    {"role": "user", "content": "Hi"},
    {"role": "assistant", "content": "Hello", "thinking": "Greeting response"}
]

# client.chat(messages) automatically filters out "thinking"
# LLM receives only: [{"role": "user", "content": "Hi"}, 
#                     {"role": "assistant", "content": "Hello"}]
```

---

## Edge Cases Handled

| Case | Input | Output |
|------|-------|--------|
| Normal | `"Answer: <think>reasoning</think> 42"` | content: "Answer: 42", thinking: "reasoning" |
| No thinking | `"Answer: 42"` | content: "Answer: 42", thinking: None |
| Multiple | `"<think>A</think> mid <think>B</think> end"` | content: "mid end", thinking: "A\n---\nB" |
| Missing open | `"text</think>"` | Repaired, then extracted |
| Missing close | `"<think>text"` | Repaired, then extracted |
| Only thinking | `"<think>reasoning only</think>"` | content: "[No answer content]", thinking: "reasoning only" |

---

## Files Modified

| File | Lines | Change |
|------|-------|--------|
| conversation.py | 71-100 | add_assistant() with extraction/storage |
| client.py | 15-40 | chat() with filtering |
| (prior) renderer.py | 40-73 | extract_thinking() for malformed blocks |
| (prior) trtllm_client.py | 44-168 | Input sanitization & JSON loading |

---

## Verification Status

✅ All imports work  
✅ Conversation class verified  
✅ Message structure correct  
✅ Multiple blocks handled  
✅ Client filtering ready  
✅ Repair function working  
✅ Edge cases tested  
✅ Syntax validated  

**Status: PRODUCTION READY**

---

## Common Commands

```bash
# Interactive mode (keyboard input)
python trtllm_client.py

# Batch test mode (JSON file input)
python trtllm_client.py --prompts test_prompts.json

# Check Python syntax
python3 -m py_compile conversation.py client.py
```

---

## Support

For issues, check:
1. **Thinking not extracted?** → Verify `<think>` tags are present
2. **Content has thinking?** → Run repair_thinking_block() first
3. **Thinking in LLM?** → Verify client.chat() is filtering messages
4. **Multiple blocks?** → Check for `\n---\n` separator

For questions, see:
- `IMPLEMENTATION_SUMMARY.md` - Technical details
- `THINKING_STORAGE_FILTERING.md` - Full documentation
- `THINKING_ARCHITECTURE.md` - Visual diagrams
- `STATUS_REPORT.md` - Comprehensive report
