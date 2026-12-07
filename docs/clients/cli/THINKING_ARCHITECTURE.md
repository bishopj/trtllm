# Architecture: Thinking Block Flow

## System Flow Diagram

```
┌─────────────────────────────────────────────────────────────────────┐
│                      TRT-LLM Client Architecture                    │
└─────────────────────────────────────────────────────────────────────┘

USER INPUT
    ↓
    │ input(">>> ").strip()
    ↓
SANITIZE_INPUT
    │ Remove control characters
    │ Normalize whitespace
    ↓
CONVERSATION.ADD_USER()
    │ Store: {"role": "user", "content": "..."}
    ↓
CLIENT.CHAT()
    │ Filter: Extract only role + content (no thinking)
    │ Build payload with clean messages
    ↓
LLM SERVICE
    │ Process clean conversation
    │ Return response with/without thinking blocks
    ↓
LLM RESPONSE (raw)
    │ May contain: "<think>reasoning</think>Answer"
    ↓
RENDER_RESPONSE()
    │ Display thinking + answer to user
    ├─→ EXTRACT_THINKING()
    │   ├─ Proper blocks: Extract cleanly
    │   ├─ Truncated: Extract anyway
    │   └─ Malformed: Handle gracefully
    │
    ├─→ PRINT thinking section
    └─→ PRINT answer section
    
CONVERSATION.ADD_ASSISTANT()
    │ Repair: Balance malformed tags
    │ Extract: Get all thinking blocks
    │ Remove: Strip thinking from content
    │ Store: {"role": "assistant", "content": "...", "thinking": "..."}
    ↓
CONVERSATION HISTORY
    │ ├─ {"role": "user", "content": "Q1"}
    │ ├─ {"role": "assistant", "content": "A1", "thinking": "T1"}
    │ ├─ {"role": "user", "content": "Q2"}
    │ └─ {"role": "assistant", "content": "A2", "thinking": "T2"}
    ↓
NEXT ITERATION
    │ CLIENT.CHAT(conversation.get_messages())
    │ → Filters out "thinking" fields
    │ → LLM receives clean messages only
    └─→ [LOOP]
```

## Message Transformation Pipeline

```
Step 1: LLM Response (Raw)
┌────────────────────────────────────┐
│ <think>Calculate 2+2</think>       │
│ The answer is 4                    │
└────────────────────────────────────┘

Step 2: Repair (renderer.py + conversation.py)
┌────────────────────────────────────┐
│ <think>Calculate 2+2</think>       │  (already balanced)
│ The answer is 4                    │
└────────────────────────────────────┘

Step 3: Extract & Split (conversation.py)
┌─────────────────────┬──────────────────┐
│ Thinking Block:     │ Content:         │
│ ┌─────────────────┐ │ ┌──────────────┐ │
│ │ Calculate 2+2   │ │ │ The answer   │ │
│ │                 │ │ │ is 4         │ │
│ └─────────────────┘ │ └──────────────┘ │
└─────────────────────┴──────────────────┘

Step 4: Store in Message (conversation.py)
┌──────────────────────────────────────────────┐
│ {                                            │
│   "role": "assistant",                       │
│   "content": "The answer is 4",              │
│   "thinking": "Calculate 2+2"                │
│ }                                            │
└──────────────────────────────────────────────┘

Step 5: Filter for LLM (client.py)
┌──────────────────────────────────────────────┐
│ {                                            │
│   "role": "assistant",                       │
│   "content": "The answer is 4"               │
│   ↓ (thinking field removed)                 │
│ }                                            │
└──────────────────────────────────────────────┘

Step 6: Send to LLM
┌──────────────────────────────────────────────┐
│ POST /api/chat                               │
│ {                                            │
│   "messages": [                              │
│     {"role": "user", "content": "Q"},        │
│     {"role": "assistant", "content": "A"}    │
│   ]                                          │
│ }                                            │
└──────────────────────────────────────────────┘
```

## Three Perspectives

### 1. What User Sees (render_response)
```
┌───────────────────────────────────────────┐
│          DISPLAYED OUTPUT                 │
├───────────────────────────────────────────┤
│ ======== THINKING ========                │
│ Let me think about this problem            │
│ 2 + 2 = 4                                 │
│                                            │
│ ======== ANSWER ========                  │
│ The answer is 4                            │
└───────────────────────────────────────────┘
```

### 2. What We Store (conversation history)
```
┌───────────────────────────────────────────┐
│       INTERNAL STORAGE                    │
├───────────────────────────────────────────┤
│ {                                         │
│   "role": "assistant",                    │
│   "content": "The answer is 4",           │
│   "thinking": "Let me think...\n2+2=4"    │
│ }                                         │
└───────────────────────────────────────────┘
```

### 3. What LLM Receives (filtered payload)
```
┌───────────────────────────────────────────┐
│       LLM PAYLOAD (filtered)              │
├───────────────────────────────────────────┤
│ {                                         │
│   "role": "assistant",                    │
│   "content": "The answer is 4"            │
│   (thinking field NOT sent)               │
│ }                                         │
└───────────────────────────────────────────┘
```

## Code Execution Path

```
trtllm_client.py:main()
  │
  ├─→ input(">> ")  [Get user input]
  │     │
  │     └─→ sanitize_input()  [Clean input]
  │
  ├─→ conversation.add_user()  [Store user message]
  │
  ├─→ client.chat(conversation.get_messages())
  │     │
  │     ├─→ Filter messages (remove thinking)
  │     ├─→ Build payload with filtered messages
  │     └─→ POST to LLM server
  │
  ├─→ render_response(reply)  [Display to user]
  │     │
  │     └─→ extract_thinking()
  │           ├─ Parse thinking blocks
  │           └─ Parse answer content
  │               └─ Display both
  │
  └─→ conversation.add_assistant(reply)  [Store response]
        │
        ├─→ repair_thinking_block()  [Ensure balanced tags]
        │
        ├─→ Extract thinking blocks
        │   └─ Join multiple with separator
        │
        ├─→ Remove thinking from content
        │
        └─→ Store both content + thinking fields
```

## Multiple Blocks Example

```
Input Response:
"<think>Step 1: Calculate</think>Answer part 1"
"<think>Step 2: Verify</think>Answer part 2"

Extracted Thinking:
"Step 1: Calculate\n---\nStep 2: Verify"
         ↑ separator

Extracted Content:
"Answer part 1Answer part 2"

Stored Message:
{
  "role": "assistant",
  "content": "Answer part 1Answer part 2",
  "thinking": "Step 1: Calculate\n---\nStep 2: Verify"
}

Sent to LLM:
{
  "role": "assistant",
  "content": "Answer part 1Answer part 2"
  (no thinking field)
}
```

## State During Conversation

### After First Exchange
```
Messages in Memory:
[
  {"role": "user", "content": "What is 2+2?"},
  {"role": "assistant", "content": "4", "thinking": "2+2=4"}
]

Payload Built for Next Request:
[
  {"role": "user", "content": "What is 2+2?"},
  {"role": "assistant", "content": "4"}
  ↑ thinking excluded
]
```

### After Second Exchange
```
Messages in Memory:
[
  {"role": "user", "content": "What is 2+2?"},
  {"role": "assistant", "content": "4", "thinking": "2+2=4"},
  {"role": "user", "content": "What is 5+5?"},
  {"role": "assistant", "content": "10", "thinking": "5+5=10"}
]

Payload Built for Next Request:
[
  {"role": "user", "content": "What is 2+2?"},
  {"role": "assistant", "content": "4"},
  {"role": "user", "content": "What is 5+5?"},
  {"role": "assistant", "content": "10"}
  ↑ No thinking blocks in payload
]
```

## Key Design Points

1. **Separation of Concerns**
   - Display: What user sees (thinking + answer)
   - Storage: What we keep for analysis (thinking + content)
   - Transmission: What LLM receives (content only)

2. **Non-Destructive**
   - Thinking blocks preserved in storage
   - Can be accessed for debugging
   - Extractable for logging

3. **Transparent**
   - User always sees thinking blocks
   - LLM never sees thinking blocks
   - Both benefits, no downsides

4. **Efficient**
   - Single extraction/filtering pass
   - No redundant processing
   - Minimal performance impact
