# Phase 1, Feature 2: Tool Role Support Implementation

**Date**: 2026-12-08  
**Feature**: OpenAI Tool Results / Tool Role Support  
**Status**: 🟡 IN PROGRESS  
**Complexity**: Easy  
**Time Estimate**: 3-4 hours  

---

## 🎯 Objective

Implement support for the OpenAI `"tool"` role in messages, enabling models to receive tool execution results in conversation history.

This feature allows:
1. Models to call tools and receive results in multi-turn conversations
2. Tool execution results to be properly formatted and stored in conversation history
3. Full OpenAI API compatibility for tool result handling

---

## 📊 Compatibility Impact

| Component | Before | After |
|-----------|--------|-------|
| OpenAI Tool Role Support | ❌ No | ✅ Yes |
| Tool Message Formatting | ❌ No | ✅ Yes |
| Multi-turn Tool Interactions | ❌ No | ✅ Yes |
| **Overall Compatibility** | **65%** | **70%** ✓ |

---

## 📋 Implementation Steps

### Step 1: Update Message Model (5 minutes)
**File**: `server/openai_server.py`

**Current Code**:
```python
class Message(BaseModel):
    role: str
    content: str
```

**Changes**:
- Add `Literal` type validation for role (allow "user", "assistant", "tool")
- Add optional `tool_call_id: str | None = None` field
- Make `content` optional for tool role (since tool_calls instead of content)

**New Code**:
```python
from typing import Literal

class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None
    
    @model_validator(mode="after")
    def validate_tool_message(self):
        if self.role == "tool":
            if self.tool_call_id is None:
                raise ValueError("tool_call_id is required when role is 'tool'.")
            if self.content is None:
                raise ValueError("content is required for tool messages.")
        return self
```

**Why**:
- Aligns with OpenAI API specification
- Enforces tool message structure at the model level
- Prevents invalid tool messages from being sent to the template

---

### Step 2: Verify Template Support (5 minutes)
**Files**: 
- `/workspace/models/base/qwen3.8-27b_vnvfp4-1.0/qwen-3.8-chromix+froggerick.v2-medium-default.jinja`
- `/workspace/models/base/qwen3.8-27b_vnvfp4-1.0/chat_template.jinja`

**Current State**: ✅ ALREADY SUPPORTED
- Template already handles `role == "tool"` messages (line 428, 733-751)
- Formats tool responses using `<tool_response>` tags
- Properly integrates with conversation flow

**No changes needed** - templates are production-ready

---

### Step 3: Test Message Validation (1 hour)
**Create**: `tests/test_tool_role.py`

**Test Cases**:
1. Valid tool message (role, tool_call_id, content)
2. Invalid tool message (missing tool_call_id)
3. Invalid tool message (missing content)
4. Valid user message (unchanged)
5. Valid assistant message (unchanged)
6. Tool message in conversation flow
7. Multiple tool messages in conversation
8. Tool message with special characters in content

**Example**:
```python
def test_valid_tool_message():
    msg = Message(
        role="tool",
        tool_call_id="call_123",
        content="Result of tool execution"
    )
    assert msg.role == "tool"
    assert msg.tool_call_id == "call_123"
    assert msg.content == "Result of tool execution"

def test_invalid_tool_message_missing_call_id():
    with pytest.raises(ValueError, match="tool_call_id is required"):
        Message(role="tool", content="Result")
```

---

### Step 4: Integration Testing (1 hour)
**Test Scenarios**:

1. **Single turn with tool message**:
   ```python
   messages = [
       {"role": "user", "content": "Get the weather"},
       {"role": "assistant", "content": "I'll check the weather for you"},
       {"role": "tool", "tool_call_id": "call_1", "content": "Weather: Sunny, 25°C"}
   ]
   # Should render correctly and generate response
   ```

2. **Multi-turn tool conversation**:
   ```python
   messages = [
       {"role": "user", "content": "Get weather for SF and NYC"},
       {"role": "tool", "tool_call_id": "call_1", "content": "SF: Sunny"},
       {"role": "tool", "tool_call_id": "call_2", "content": "NYC: Rainy"},
       {"role": "assistant", "content": "Here's the weather..."}
   ]
   ```

3. **Tool message preservation in history**:
   - Send request with tool message
   - Verify message stored in SQLite conversation history
   - Retrieve conversation and verify message unchanged

---

### Step 5: CLI Client Updates (30 minutes)
**File**: `clients/cli/client.py`

**Changes**:
- Handle tool messages in conversation display
- Format tool messages for user visibility
- Support reading tool messages from JSON input

**Example Display**:
```
User: Get the weather
Assistant: I'll check the weather for you
Tool [call_1]: Weather: Sunny, 25°C
Assistant: Based on the weather, here's what I recommend...
```

---

## 🔄 Data Flow

```
Client Request
  │
  ├─→ Parse messages (including tool messages)
  │
  ├─→ Message model validation
  │   └─→ Enforce tool message constraints
  │       (tool_call_id required, content required)
  │
  ├─→ Render prompt with template
  │   └─→ Template handles role="tool"
  │       └─→ Formats with <tool_response> tags
  │
  ├─→ Generate response from TRT-LLM
  │
  ├─→ Store interaction in SQLite
  │   └─→ Messages preserved as-is (including tool)
  │
  └─→ Return OpenAI-compatible response
```

---

## 📝 OpenAI Format Reference

### Tool Message Structure (OpenAI Spec)
```python
{
    "role": "tool",
    "tool_call_id": "call_abc123def456",  # From assistant's tool_calls[].id
    "content": "Result of tool execution"
}
```

### Example Multi-turn Conversation
```python
messages = [
    # User asks a question
    {"role": "user", "content": "What's the weather in San Francisco?"},
    
    # Assistant responds that it will call a tool
    {"role": "assistant", "content": "Let me check the weather for you."},
    
    # Tool execution result comes back
    {"role": "tool", "tool_call_id": "call_123", "content": "Sunny, 72°F"},
    
    # Assistant can now use the tool result
    {"role": "assistant", "content": "The weather in San Francisco is sunny with a temperature of 72°F."}
]
```

---

## ✅ Validation Checklist

- [ ] Message model updated with tool role support
- [ ] Tool message validation enforces constraints
- [ ] Template already supports tool messages (verified)
- [ ] All tests passing (8+ test cases)
- [ ] CLI client handles tool messages
- [ ] SQLite history preserves tool messages
- [ ] No breaking changes to existing code
- [ ] OpenAI API compliance verified
- [ ] Documentation updated

---

## 🚀 Quality Metrics

| Metric | Target | Status |
|--------|--------|--------|
| Test Coverage | 95%+ | 🟡 In Progress |
| Breaking Changes | 0 | ✅ Planned |
| Backward Compatibility | 100% | ✅ Planned |
| OpenAI Compliance | 100% | ✅ Planned |
| Production Ready | Yes | 🟡 In Progress |

---

## 🔗 Dependencies

**Prerequisite Features**:
- ✅ finish_reason (Phase 1, Feature 1) - COMPLETE

**Follow-up Features**:
- 🟡 Tool Calls (Phase 2, Feature 1) - Requires this feature
- 🟡 Streaming (Phase 3, Feature 1) - Can work independently

---

## 🎓 Key Concepts

### Tool Call ID
- Unique identifier for a specific tool call
- Returned by assistant when it invokes a tool
- Used in tool message to link result back to call
- Format: `call_<unique_id>` (OpenAI standard)

### Tool Response Format
- Minimal but sufficient: role, tool_call_id, content
- Content is free-form text (tool execution result)
- No other fields required
- Fully compatible with multi-turn conversations

### Template Integration
- Qwen templates already handle tool role (line 428, 733-751)
- Uses `<tool_response>` tags for formatting
- Properly integrates tool results into conversation context

---

## 🧪 Test Example

```python
# tests/test_tool_role.py
import pytest
from server.openai_server import Message

class TestToolRole:
    def test_valid_tool_message(self):
        msg = Message(
            role="tool",
            tool_call_id="call_abc123",
            content="Result of tool execution"
        )
        assert msg.role == "tool"
        assert msg.tool_call_id == "call_abc123"
        assert msg.content == "Result of tool execution"
    
    def test_tool_message_missing_call_id(self):
        with pytest.raises(ValueError, match="tool_call_id is required"):
            Message(role="tool", content="Result")
    
    def test_tool_message_missing_content(self):
        with pytest.raises(ValueError, match="content is required"):
            Message(role="tool", tool_call_id="call_123")
    
    def test_user_message_unchanged(self):
        msg = Message(role="user", content="Hello")
        assert msg.role == "user"
        assert msg.content == "Hello"
    
    def test_assistant_message_unchanged(self):
        msg = Message(role="assistant", content="Hi there")
        assert msg.role == "assistant"
        assert msg.content == "Hi there"
```

---

## 📚 Documentation Artifacts

Generated:
- ✅ TOOL_ROLE_IMPLEMENTATION.md (this file)
- 🟡 Test file: tests/test_tool_role.py (to be created)
- 🟡 Integration tests in test suite
- 🟡 Updated PHASE1_STATUS.md

---

## 🎉 Expected Outcome

After this feature is complete:
- ✅ OpenAI tool role fully supported
- ✅ Tool messages properly validated and formatted
- ✅ Multi-turn tool conversations work correctly
- ✅ Tool results stored in conversation history
- ✅ OpenAI compatibility: 65% → **70%** ✓
- ✅ Production ready
- ✅ Next feature (tool_calls) can proceed without blockers

---

## 📊 Effort Estimation

| Task | Time | Status |
|------|------|--------|
| Update Message model | 10 min | 🟡 Ready |
| Verify template | 5 min | ✅ Done |
| Write unit tests | 45 min | 🟡 Ready |
| Integration tests | 45 min | 🟡 Ready |
| CLI client updates | 30 min | 🟡 Ready |
| **Total** | **~2.5 hours** | 🟡 In Progress |

**Timeline**: Faster than estimated 3-4 hours due to existing template support!

---

## ⏭️ Next Steps (After Tool Role Complete)

**Phase 1, Feature 3: Tool Calls** (7-9 hours)
- Add `tools` and `tool_choice` to request
- Implement `parse_tool_calls()` function
- Update response assembly
- Format tool_calls in response
- Multi-turn tool interaction testing

**Result**: 70% → 80% OpenAI compatibility ✓

