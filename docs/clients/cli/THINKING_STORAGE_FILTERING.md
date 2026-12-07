# Thinking Block Storage and Filtering

## Overview

Enhanced the thinking block handling to:
1. **Store** thinking blocks in a separate "thinking" field for debugging/logging
2. **Filter** thinking blocks from LLM payload to prevent confusion

This provides the best of both worlds:
- Keep thinking blocks for analysis and debugging
- Prevent thinking blocks from confusing the LLM in future requests

## Changes Made

### 1. conversation.py - `add_assistant()` Method

**Before:**
```python
# Removed thinking blocks entirely, couldn't retrieve them later
clean_content = pattern.sub("", repaired_text).strip()
self.messages.append({
    "role": "assistant",
    "content": clean_content,
    "thinking": None
})
```

**After:**
```python
# Extract thinking blocks before removal
pattern = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
thinking_matches = pattern.findall(repaired_text)
thinking_content = "\n---\n".join(match.strip() for match in thinking_matches)

# Remove thinking blocks from content
clean_content = pattern.sub("", repaired_text).strip()

# Store both content and thinking
self.messages.append({
    "role": "assistant",
    "content": clean_content,
    "thinking": thinking_content if thinking_content else None
})
```

### 2. client.py - `chat()` Method

**Before:**
```python
payload = {
    "model": self.config.model,
    "messages": messages,  # Sent all fields including thinking
    "temperature": self.config.temperature,
    "max_tokens": self.config.max_tokens
}
```

**After:**
```python
# Filter out thinking field when building payload
payload_messages = []
for msg in messages:
    payload_msg = {
        "role": msg["role"],
        "content": msg["content"]
        # thinking field excluded
    }
    payload_messages.append(payload_msg)

payload = {
    "model": self.config.model,
    "messages": payload_messages,  # Only role and content sent
    "temperature": self.config.temperature,
    "max_tokens": self.config.max_tokens
}
```

## Data Flow

```
LLM Response (raw):
"<think>Calculate 2+2</think>The answer is 4"
        ↓
Repair:
(verify tags balanced)
        ↓
Extract & Store:
{
  "role": "assistant",
  "content": "The answer is 4",
  "thinking": "Calculate 2+2"
}
        ↓
Build Payload (filter out thinking):
{
  "role": "assistant",
  "content": "The answer is 4"
}
        ↓
Send to LLM:
(clean, no thinking blocks)
```

## Message Structure

### Stored in Conversation History
```python
{
    "role": "assistant",
    "content": "The answer is 4",
    "thinking": "Let me calculate\n2 + 2 = 4"
}
```

### Sent to LLM
```python
{
    "role": "assistant",
    "content": "The answer is 4"
}
```

## Edge Cases

### Single Thinking Block
```
Input:   "<think>reasoning</think>Answer"
Stored:  thinking="reasoning", content="Answer"
Sent:    content="Answer"
```

### Multiple Thinking Blocks
```
Input:   "<think>T1</think>A<think>T2</think>B"
Stored:  thinking="T1\n---\nT2", content="AB"
Sent:    content="AB"
```

### No Answer Content
```
Input:   "<think>reasoning</think>"
Stored:  thinking="reasoning", content="[No answer content]"
Sent:    content="[No answer content]"
```

### Mixed Content and Thinking
```
Input:   "Before<think>T1</think>Middle<think>T2</think>After"
Stored:  thinking="T1\n---\nT2", content="BeforeMiddleAfter"
Sent:    content="BeforeMiddleAfter"
```

## Benefits

✓ **Debugging**: Can inspect thinking blocks after the fact  
✓ **Logging**: Thinking blocks preserved for analysis  
✓ **LLM Clarity**: No internal reasoning fed back  
✓ **No Confusion**: LLM only sees clean answers  
✓ **Cleaner Context**: Each LLM request has pure content  

## Usage

### Accessing Stored Thinking
```python
conversation = Conversation()
# ... add messages ...

for msg in conversation.get_messages():
    if msg["role"] == "assistant":
        print("Content:", msg["content"])
        print("Thinking:", msg["thinking"])
```

### What LLM Receives
```python
client = TRTLLMClient(config)
# client.chat() automatically filters out thinking field
reply = client.chat(conversation.get_messages())
```

## Implementation Details

### Multiple Thinking Blocks Separator
When multiple thinking blocks exist in one response, they're joined with `\n---\n`:

```python
thinking_content = "\n---\n".join(match.strip() for match in thinking_matches)
```

This makes it clear where one thinking block ends and another begins.

### Null Handling
If no thinking blocks exist, the thinking field is set to `None`:

```python
"thinking": thinking_content if thinking_content else None
```

### Content Fallback
If only thinking exists and content is empty:

```python
"content": clean_content if clean_content else "[No answer content]"
```

## Testing

All scenarios verified:
- ✓ Single thinking blocks stored and filtered
- ✓ Multiple thinking blocks joined correctly
- ✓ Thinking excluded from payload
- ✓ Content extracted correctly
- ✓ Multiple conversations don't cross-contaminate
- ✓ Thinking field not sent to LLM

## Backward Compatibility

User messages (role="user") are unaffected:
```python
{
    "role": "user",
    "content": "question text"
}
```

They don't have a thinking field and pass through unchanged.

## Related Files

- **conversation.py** - Stores thinking in messages
- **client.py** - Filters thinking before sending to LLM
- **renderer.py** - Still displays thinking to user (unchanged)
- **trtllm_client.py** - Uses both for display and storage

## Example Flow

```
User:      "What is 2+2?"
           ↓
LLM Response: "<think>2+2=4</think>The answer is 4"
           ↓
Display:   THINKING: 2+2=4
           ANSWER: The answer is 4
           ↓
Store:     content="The answer is 4", thinking="2+2=4"
           ↓
Next Request: Send only content to LLM
           ↓
LLM sees: User: "What is 2+2?"
          Assistant: "The answer is 4"
          (no thinking block)
```
