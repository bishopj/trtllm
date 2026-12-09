# Phase 3A Step 6: Prompt Rendering with Multimodal - Implementation Plan

**Goal:** Update prompt_renderer.py to handle multimodal content blocks (text + images)

---

## Current Flow Analysis

### Input to render()
```python
messages = [
    {"role": "user", "content": "What is 2+2?"},  # String (current)
    # OR
    {"role": "user", "content": [               # List of content blocks (new)
        {"type": "text", "text": "What's in this?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
    ]},
]
```

### Output from render()
```python
# Current: returns string (prompt text only)
prompt: str = "user: What is 2+2?\nassistant:\n<think>\n"

# New: needs to return string + images metadata
# Option A: Return tuple (prompt, images)
# Option B: Keep returning string, extract images separately in caller
# Option C: Add images to context dict passed to template

# DECISION: Use Option A (tuple) - cleanest separation of concerns
```

### Caller in openai_server.py
```python
# Current:
prompt = request.app.state.prompt_renderer.render(
    [m.model_dump() for m in req.messages],
    template_name,
    ...
)
response_data = svc.generate(prompt, sampling_settings=sampling_settings)

# New:
prompt, images = request.app.state.prompt_renderer.render(
    [m.model_dump() for m in req.messages],
    template_name,
    ...
)
response_data = svc.generate(prompt, images=images, sampling_settings=sampling_settings)
```

---

## Implementation Strategy

### Phase 6A: Update PromptRenderer
1. Add helper function: `_extract_text_from_content_blocks(content)`
   - Input: message content (str or list[ContentBlock])
   - Output: (text, images)
   
2. Update `render()` method signature
   - Change return type from `str` to `tuple[str, list[dict]]`
   - Or use a dataclass/TypedDict for clarity
   
3. Process messages in render()
   - Convert content blocks to text for template
   - Collect images separately
   - Pass text to template as before

### Phase 6B: Update QwenService
1. Add `images` parameter to `generate()` method
2. Prepare for image handling (Step 7, but define signature now)
3. Keep backward compatible (images=None by default)

### Phase 6C: Update OpenAI Server
1. Handle new return type from render()
2. Pass images to svc.generate()
3. Add error handling for multimodal content errors

### Phase 6D: Update Validation in PromptRenderer
1. Update `_validate_templates()` to handle new return type
2. Ensure backward compatibility in validation

### Phase 6E: Testing
1. Add unit tests for content block extraction
2. Add integration tests for multimodal rendering
3. Verify backward compatibility with text-only messages

---

## Detailed Implementation

### Step 1: Add helper function to PromptRenderer

```python
def _extract_text_from_content_blocks(
    content: str | list[dict],
) -> tuple[str, list[dict]]:
    """
    Extract text and images from message content.
    
    Args:
        content: Either a string or list of content blocks
        
    Returns:
        (text, images) tuple where:
        - text: The combined text content
        - images: List of image metadata dicts
    """
    images = []
    
    if isinstance(content, str):
        return content, images
    
    # Content is a list of content blocks
    text_parts = []
    for block in content:
        if block.get("type") == "text":
            text_parts.append(block["text"])
        elif block.get("type") == "image_url":
            images.append(block["image_url"])
    
    return " ".join(text_parts), images
```

### Step 2: Update render() method

```python
def render(
    self,
    messages: list[dict],
    template_name: str,
    *,
    add_generation_prompt: bool = True,
    enable_thinking: bool = True,
    reasoning_effort: str | None = None,
    tools: list[dict] | None = None,
) -> tuple[str, list[dict]]:  # Changed return type!
    """
    Render prompt from messages and extract images.
    
    Returns:
        (prompt_text, images) tuple
    """
    # Process messages to extract text from content blocks
    processed_messages = []
    all_images = []
    
    for msg in messages:
        content = msg.get("content")
        if content is not None:
            text, images = self._extract_text_from_content_blocks(content)
            msg = {**msg, "content": text}
            all_images.extend(images)
        processed_messages.append(msg)
    
    # Render template with text-only messages
    try:
        template = self.templates[template_name]
    except KeyError:
        raise ValueError(f"Unknown approved template: {template_name!r}.") from None

    context: dict[str, object] = {
        "messages": processed_messages,
        "add_generation_prompt": add_generation_prompt,
        "enable_thinking": enable_thinking,
        "tools": tools or [],
        "add_vision_id": False,
    }
    if reasoning_effort is not None:
        context["reasoning_effort"] = reasoning_effort
    
    prompt_text = template.render(**context)
    return prompt_text, all_images
```

### Step 3: Update _validate_templates()

```python
def _validate_templates(self) -> None:
    for name in self.templates:
        prompt_text, _ = self.render(  # Unpack tuple now
            [{"role": "user", "content": "startup validation"}],
            name,
            add_generation_prompt=True,
            enable_thinking=True,
            reasoning_effort="medium",
            tools=[],
        )
        if not prompt_text.endswith(GENERATION_PREFIX):  # Use prompt_text
            raise ValueError(
                f"Template {name!r} did not render the expected assistant generation prefix."
            )
        # ... rest of validation
```

### Step 4: Update QwenService.generate()

```python
def generate(
    self,
    prompt: str,
    sampling_settings: Mapping[str, int | float] | None = None,
    images: list[dict] | None = None,  # NEW parameter
) -> dict[str, Any]:
    """
    Generate text from prompt and optional images.
    
    Args:
        prompt: The prompt text
        sampling_settings: Optional sampling settings override
        images: Optional list of image metadata dicts
        
    Returns:
        dict with keys: "text", "finish_reason", "token_count"
    """
    # For now, we don't use images (Step 7 will implement that)
    # But we accept and store them for compatibility
    settings = self.default_sampling_settings.model_dump()
    if sampling_settings is not None:
        settings.update(sampling_settings)
    validated_settings = SamplingSettings.model_validate(settings)
    params = SamplingParams(**validated_settings.model_dump())

    result = self.llm.generate(prompt, sampling_params=params)
    
    # ... rest of generate logic unchanged
```

### Step 5: Update openai_server.py

```python
# In the chat completion endpoint:
prompt, images = request.app.state.prompt_renderer.render(
    [m.model_dump() for m in req.messages],
    template_name,
    add_generation_prompt=True,
    enable_thinking=enable_thinking,
    reasoning_effort=template_effort,
    tools=tools_for_template,
)

# Pass images to service (for Step 7)
response_data = svc.generate(
    prompt,
    sampling_settings=sampling_settings,
    images=images if images else None,  # Pass images if present
)
```

---

## Testing Strategy

### Unit Tests (test_multimodal_rendering.py)

```python
def test_extract_text_from_string_content():
    """Text-only content should return as-is"""
    text, images = renderer._extract_text_from_content_blocks("Hello world")
    assert text == "Hello world"
    assert images == []

def test_extract_text_from_content_blocks():
    """Content blocks should extract text and images separately"""
    content = [
        {"type": "text", "text": "What's in this?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,ABC123"}}
    ]
    text, images = renderer._extract_text_from_content_blocks(content)
    assert text == "What's in this?"
    assert len(images) == 1
    assert images[0]["url"].startswith("data:image/jpeg")

def test_render_with_multimodal_message():
    """render() should return (prompt, images) tuple"""
    messages = [
        {"role": "user", "content": [
            {"type": "text", "text": "What is this?"},
            {"type": "image_url", "image_url": {"url": "data:image/png;base64,XYZ789"}}
        ]}
    ]
    prompt, images = renderer.render(messages, "default")
    assert isinstance(prompt, str)
    assert isinstance(images, list)
    assert len(images) == 1

def test_backward_compatibility_string_content():
    """String content should still work (backward compat)"""
    messages = [{"role": "user", "content": "What is 2+2?"}]
    prompt, images = renderer.render(messages, "default")
    assert isinstance(prompt, str)
    assert images == []
    assert "What is 2+2?" in prompt
```

### Integration Tests

```python
def test_multiple_images_in_one_message():
    """Multiple images in content blocks should all be extracted"""
    # Test content with 2 images
    
def test_mixed_text_and_images():
    """Multiple text blocks and images mixed"""
    # Test interleaved text and images
    
def test_empty_content_blocks():
    """Empty content blocks should be handled gracefully"""
```

---

## Backward Compatibility Checklist

- [ ] Text-only messages (string content) still work
- [ ] render() return type changed to tuple - update all callers
- [ ] validation in _validate_templates() updated
- [ ] No breaking changes to template files
- [ ] qwen_service.generate() accepts images but doesn't require them
- [ ] openai_server.py properly handles images parameter

---

## Success Criteria

✅ PromptRenderer extracts text from content blocks
✅ Images collected and returned separately  
✅ All unit tests passing (25+ tests)
✅ Backward compatibility verified
✅ No template changes needed
✅ Ready to pass images to Qwen in Step 7

---

## Files to Modify

1. **server/prompt_renderer.py**
   - Add _extract_text_from_content_blocks()
   - Update render() signature and implementation
   - Update _validate_templates()

2. **server/qwen_service.py**
   - Add images parameter to generate()
   - Add images to docstring

3. **server/openai_server.py**
   - Unpack (prompt, images) tuple from render()
   - Pass images to svc.generate()

4. **server/tests/test_multimodal_rendering.py** (new)
   - Comprehensive test suite for multimodal rendering

---

## Estimated Time: 1-2 hours

Ready to implement!

