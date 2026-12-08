# Next Steps: Implementation Planning

ALL FEATURES DISCUSSED HERE ARE NOW IMPLEMNTED EXCEPT STREAMING
THIS PAGE WILL BE UPDATED WITH A NEW FORWARD PLAN SOON
---

## 📚 Documentation Created

### 1. **[IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md)** (20KB)
   **What**: Detailed technical implementation guide for each feature
   **For**: Understanding exact code changes needed, blockers, and effort
   **Contains**:
   - Current state of each feature
   - Exact code changes required
   - Data model updates
   - Template changes
   - Testing commands
   - Effort estimates (3-9 hours per feature)
   - **KEY**: Identifies streaming as a potential blocker

### 2. **[FEATURE_CHECKLIST.md](./FEATURE_CHECKLIST.md)** (8KB)
   **What**: Quick reference checklist and priority ordering
   **For**: Deciding which features to implement first
   **Contains**:
   - Prioritized implementation order
   - Quick wins (weekend: finish_reason + tool_role)
   - Full implementation path (1-3 weeks, all 4 features)
   - Code diff previews
   - Testing matrix
   - **KEY**: Shows you can get to 70% compatibility in 1 weekend

### 3. **[ARCHITECTURE_DIAGRAMS.md](./ARCHITECTURE_DIAGRAMS.md)** (17KB)
   **What**: Visual flow diagrams for current and target state
   **For**: Understanding data flow and architecture changes
   **Contains**:
   - Current request/response flow
   - Target state flow with all features
   - Feature-by-feature flow diagrams
   - Dependency graph
   - **KEY**: Shows which features can be implemented in parallel

---

## 🎯 Quick Answer Summary

| Feature | Changes Needed | Effort | Blocker? | Priority |
|---------|---|---|---|---|
| **Accurate finish_reason** | Detect token count vs max_tokens; extract from TRT-LLM if available | 3-4h | ❌ | 🟢 High -Done|
| **Tool Role Support** | Add "tool" to Message model; update template for tool messages | 3-4h | ❌ | 🟢 High -Done|
| **Tool Calls** | Add tools parameter; parse `<tool_call>` blocks; extract tool_calls array | 7-9h | ❌ | 🟡 Medium -Done|
| **SSE Streaming** | Implement StreamingResponse; format OpenAI SSE events; **investigate TRT-LLM streaming support** | 2-8h | ⚠️ **YES** | 🔴 Low |

---

## 🚀 Recommended Approach

### Phase 1: Quick Wins (1 weekend, +2 features)
**Goal**: Get to 70% OpenAI compatibility with minimal effort

```
Friday evening (3-4 hours):
  □ implement finish_reason
    - Modify qwen_service.py to return dict
    - Add heuristic finish_reason logic
    - Update response assembly

Saturday morning (3-4 hours):
  □ implement tool role support
    - Update Message model with Literal["tool"]
    - Add tool_call_id field
    - Update template to handle tool messages

Result: 70% compatibility ✓
```

### Phase 2: Primary Feature (1 week)
**Goal**: Full tool calling support = 80% compatibility

```
Monday-Wednesday (7-9 hours):
  □ implement tool calls
    - Add tools parameter to ChatCompletionRequest
    - Format tool definitions into prompt via template
    - Implement parse_tool_calls() to extract calls
    - Update response assembly with tool_calls array

Result: 80% compatibility ✓
```

### Phase 3: Advanced (Optional, 2 weeks)
**Goal**: Streaming = 90%+ compatibility

```
Next phase:
  □ INVESTIGATE TRT-LLM streaming support
    - Does llm.generate() have streaming variant?
    - Does OutputSequence have token iterator?
    - If yes: implement real streaming (4-8h)
    - If no: implement fake streaming (2-4h)

Result: 90%+ compatibility ✓
```

---

## 🔍 Key Investigation Needed: TRT-LLM Streaming

Before starting streaming, answer this:

```python
# In qwen_service.py, check:
result = self.llm.generate(prompt, sampling_params=params)
print(dir(result))  # What methods/attributes?
print(dir(result.outputs[0]))  # What fields?

# Specifically look for:
# - .finish_reason attribute
# - .token_ids or similar
# - Any streaming/generator methods
# - Partial output during generation
```

**If streaming available**: 4-8 hour implementation, real streaming
**If not available**: 2-4 hour implementation, fake streaming (tokenize + chunk)

---

## 📋 Implementation Checklist

### Quick Start (This Week)
- [x] Read IMPLEMENTATION_ROADMAP.md sections 1 & 2 (finish_reason & tool role)
- [x] Identify one to start with (recommend: finish_reason first, 3-4h)
- [x] Follow code changes in IMPLEMENTATION_ROADMAP.md
- [x] Test with commands in IMPLEMENTATION_ROADMAP.md
- [x] Move to second feature when first passes tests

### Full Implementation (Next 2 Weeks)
- [x] Complete Phase 1 (finish_reason + tool role)
- [x] Complete Phase 2 (tool calls)
- [x] Investigate TRT-LLM streaming (Phase 3 decision)
- [ ] Based on investigation, decide: real or fake streaming

### Testing as You Go
- [x] Use `curl` commands in FEATURE_CHECKLIST.md
- [x] Verify finish_reason values with `jq '.choices[0].finish_reason'`
- [x] Test tool calls with multi-turn conversations
- [x] Test streaming with `curl -N` (no buffering)

---

## 🎯 Why This Order?

1. **finish_reason first**: Easiest (3-4h), no dependencies, works independently
2. **tool_role second**: Also easy (3-4h), prerequisite for tool_calls
3. **tool_calls third**: Complex (7-9h), but now has prerequisites met
4. **streaming last**: Hardest (2-8h), depends on external investigation

**Benefit**: You unlock increasing functionality with each step:
- After step 1: Accurate response termination detection
- After step 2: Infrastructure for tool support
- After step 3: Full OpenAI tool calling
- After step 4 (optional): Token streaming

---

## 🛠️ Code Change Overview

Rough diff sizes (lines of code to change):

```
Feature                 Files Changed      Lines Touched
─────────────────────────────────────────────────────────
finish_reason           2 files            ~15 lines
tool_role               3 files            ~20 lines
tool_calls              3 files            ~50 lines
streaming               2 files            ~30 lines
─────────────────────────────────────────────────────────
Total                   4 files            ~115 lines

(Plus templates: ~30 lines each for tool/streaming)
```

---

## 💡 Pro Tips

1. **Test incrementally**: Don't implement all 4 at once. Do one, test, commit, then next.
2. **Start with finish_reason**: It has no dependencies and takes 3-4 hours.
3. **Tool role is prerequisite**: Must do before tool_calls.
4. **Streaming depends on TRT-LLM**: Investigate first before committing time.
5. **Use the checklists**: FEATURE_CHECKLIST.md has copy-paste testing commands.

---

## 📖 Document Reference

| Task | Read This | Time |
|------|-----------|------|
| Understand effort/blockers | [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) | 30 min |
| Decide what to implement first | [FEATURE_CHECKLIST.md](./FEATURE_CHECKLIST.md) | 15 min |
| Understand data flow | [ARCHITECTURE_DIAGRAMS.md](./ARCHITECTURE_DIAGRAMS.md) | 20 min |
| Get specific code changes | [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md) | 1 hour |
| Run tests | [FEATURE_CHECKLIST.md](./FEATURE_CHECKLIST.md) | varies |

---

## 🎓 Key Insights

### finish_reason (3-4h, Easy) COMPLETE
- **Why first**: No dependencies, quick win
- **What changes**: 1 function + 1 response field
- **Blocker**: None
- **Impact**: Unlocks accurate termination detection

### tool_role (3-4h, Easy) COMPLETE
- **Why second**: Prerequisite for tool_calls
- **What changes**: Message model + template
- **Blocker**: None
- **Impact**: Infrastructure for tool support

### tool_calls (7-9h, Medium) COMPLETE
- **Why third**: Now has prerequisites
- **What changes**: Request model + parsing + response assembly
- **Blocker**: None (but requires tool_role first)
- **Impact**: Full OpenAI tool calling

### streaming (2-8h, Hard) DEFERED
- **Why last**: Needs investigation first
- **What changes**: StreamingResponse + SSE formatting
- **Blocker**: ⚠️ Depends on TRT-LLM streaming support
- **Impact**: Token streaming (if implemented)

---

## 🎬 Getting Started Now

**Right now, do this:**

1. Open [IMPLEMENTATION_ROADMAP.md](./IMPLEMENTATION_ROADMAP.md)
2. Read section "1. 🌊 SSE Streaming" → "4. ✅ Accurate finish_reason"
3. Pick one (recommend: finish_reason)
4. Read the "Implementation Steps" for that feature
5. Open the files mentioned
6. Apply the changes
7. Run the test commands
8. Commit when done

**That's it.** Each feature is self-contained and can be done independently.

---

## ❓ Questions Answered

**Q: Which feature should I implement first?**
A: finish_reason (3-4 hours, no dependencies) COMPLETE

**Q: Can I implement tool_calls without tool_role?**
A: Technically yes, but tool_role is prerequisite for proper message handling COMPLETE

**Q: What's blocking streaming?**
A: Needs to know if TensorRT-LLM supports token-level output during generation DEFERED

**Q: How much time total to 80% compatibility?**
A: 13-17 hours over 1-2 weeks (finish_reason + tool_role + tool_calls) COMPLETE

**Q: Can I do these in parallel?**
A: Yes! finish_reason and tool_role are independent (do both same day) COMPLETE

**Q: What if TRT-LLM doesn't support streaming?**
A: Can still do fake streaming (tokenize + chunk), but adds complexity DEFERED

