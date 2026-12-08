# Multimodal Image Support Design

**Version**: 1.0  
**Date**: 2026-12-09  
**Status**: Design Phase  
**Priority**: Phase 3A (New Priority)

---

## 🎯 Objectives

Enable the TRT-LLM server to accept and process multimodal inputs (images + text) using OpenAI's standard format, allowing questions about local images while maintaining compatibility with OpenAI clients and the upcoming Hermes integration.

---

## 📋 Phased Implementation Plan

### Phase 3A: Image Input (Recommended Priority)
**Goal**: Single image + text questions  
**OpenAI Compatibility**: Support `message.content` as array format  
**Client Capability**: Accept and encode local image files  
**Server Capability**: Accept and pass images to Qwen multimodal backend  
**Effort**: 25-35 hours  
**Done When**: User can ask questions about a single local image

### Phase 3A+ (Concurrent): Model Capability Management System
**Goal**: Track model capabilities and gracefully refuse unsupported features  
**Scope**: Tool calling, multimodal (vision, audio), future capabilities  
**Server Responsibility**: Check capability flags before processing requests  
**Error Handling**: Return OpenAI-compatible error when capability unsupported  
**Effort**: 5-8 hours (integrated with Phase 3A)  
**Done When**: Server rejects multimodal requests on text-only models with proper error

### Phase 3B: Multiple Images
**Goal**: Compare images, multiple references  
**OpenAI Compatibility**: Multiple image_url blocks in message content  
**Client Capability**: Accept multiple image files  
**Server Capability**: Pass multiple images in single request  
**Effort**: 10-15 hours  
**Done When**: User can compare two or more images

### Phase 3C: Web Client (Deferred)
**Goal**: Browser-based chat with image upload  
**Previous Priority**: 3A  
**New Priority**: 3C (after multimodal support solid)  
**Effort**: 20-30 hours  
**Reuses**: response_handler, tool_display modules  

### Phase 4: Advanced Multimodal
**Goal**: Video, audio, PDFs, documents  
**Requires**: Backend support in Qwen/TRT-LLM  
**Future**: Deferred indefinitely (dependent on model capabilities)  

---

## 🏗️ Architecture Overview

### Current State
```
Client Input (text only)
         ↓
    sanitize_input()
         ↓
    Message {role, content}  ← content is STRING
         ↓
    API Request
         ↓
    Server receives plain text
         ↓
    prompt_renderer converts to LLM format
         ↓
    TensorRT-LLM (text only)
```

### Target State (Phase 3A)
```
Client Input (text + optional image file)
         ↓
    image_to_base64()  ← NEW
         ↓
    Message {role, content}  ← content is ARRAY of blocks
         ↓
    JSON Serialization (content_json field)
         ↓
    API Request with multimodal format
         ↓
    Server receives and validates
         ↓
    prompt_renderer handles content blocks  ← MODIFIED
         ↓
    Image preparation for Qwen  ← NEW
         ↓
    TensorRT-LLM (Qwen multimodal)
         ↓
    Response (same format as before)
```

---

## 🔄 OpenAI Multimodal Format

### Standard OpenAI Message with Image

```json
{
  "role": "user",
  "content": [
    {
      "type": "text",
      "text": "What is in this image?"
    },
    {
      "type": "image_url",
      "image_url": {
        "url": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."
      }
    }
  ]
}
```

### Storage in Conversation

**Current database schema:**
```json
{
  "id": 1,
  "role": "user",
  "content": "What is in this image?",
  "metadata": {...}
}
```

**New schema (Phase 3A):**
```json
{
  "id": 1,
  "role": "user",
  "content": "What is in this image?",  // Keep for backward compat
  "content_blocks": [                // NEW: structured content
    {
      "type": "text",
      "text": "What is in this image?"
    },
    {
      "type": "image_url",
      "image_url": {
        "url": "data:image/jpeg;base64,..."
      },
      "image_metadata": {
        "filename": "photo.jpg",
        "size": 102400,
        "dimensions": [1920, 1080]
      }
    }
  ],
  "metadata": {...}
}
```

**Backward Compatibility:**
- If `content_blocks` exists, use it
- If only `content` (string) exists, use legacy path
- If sending API request with `content` (array), convert to `content_blocks`

---

## 📝 Data Model Changes

### Client Side: `Conversation` class

**New methods in `clients/cli/conversation.py`:**
```python
class Conversation:
    def __init__(self, system_prompt=None):
        self.system_prompt = system_prompt
        self.messages = []
    
    # NEW: Handle multimodal content
    def add_message(self, role, content, content_blocks=None):
        """Add message with optional structured content blocks."""
        msg = {
            "role": role,
            "content": content if isinstance(content, str) else json.dumps(content),
            "content_blocks": content_blocks or [],
            "timestamp": datetime.now().isoformat()
        }
        self.messages.append(msg)
        return msg
    
    def add_image_message(self, text, image_path):
        """NEW: Add message with text + image."""
        image_base64 = image_to_base64(image_path)
        content_blocks = [
            {"type": "text", "text": text},
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/jpeg;base64,{image_base64}"
                },
                "image_metadata": {
                    "filename": os.path.basename(image_path),
                    "size": os.path.getsize(image_path),
                    "dimensions": get_image_dimensions(image_path)
                }
            }
        ]
        return self.add_message("user", text, content_blocks)
```

### Server Side: Database Schema

**Migration (backward compatible):**
```sql
-- Add new column to messages table (Phase 3A)
ALTER TABLE messages ADD COLUMN content_blocks JSON DEFAULT NULL;

-- Index for performance
CREATE INDEX idx_messages_content_blocks ON messages(id) 
  WHERE content_blocks IS NOT NULL;
```

---

## 💾 Database Changes

### SQLite Schema

**Current:**
```python
# In server/sqlite_history.py

class Message:
    id: int
    conversation_id: int
    role: str  # "user", "assistant", "system", "tool"
    content: str
    tool_calls: JSON  # Optional
    metadata: JSON
```

**Updated for Phase 3A:**
```python
class Message:
    id: int
    conversation_id: int
    role: str
    content: str  # Keep for backward compat (plain text summary)
    content_blocks: JSON  # NEW: structured multimodal content
    tool_calls: JSON
    metadata: JSON
    
    # NEW fields for image tracking
    has_images: bool  # Flag for quick filtering
    image_count: int  # Count of images in content_blocks
```

**Migration script:**
```python
def migrate_to_phase3a():
    """Add multimodal support columns."""
    sql = """
    ALTER TABLE messages ADD COLUMN content_blocks JSON DEFAULT NULL;
    ALTER TABLE messages ADD COLUMN has_images BOOLEAN DEFAULT FALSE;
    ALTER TABLE messages ADD COLUMN image_count INTEGER DEFAULT 0;
    """
    # Apply migration
```

---

## 🔧 Implementation Details

### Phase 3A: Image Input

#### Client Changes

**File: `clients/cli/client.py`**
```python
# NEW: Helper functions
def image_to_base64(image_path: str) -> str:
    """Convert image file to Base64 data URL."""
    with open(image_path, 'rb') as f:
        image_data = f.read()
    
    # Determine MIME type
    ext = Path(image_path).suffix.lower()
    mime_types = {
        '.jpg': 'image/jpeg',
        '.jpeg': 'image/jpeg',
        '.png': 'image/png',
        '.gif': 'image/gif',
        '.webp': 'image/webp'
    }
    mime_type = mime_types.get(ext, 'image/jpeg')
    
    # Encode and return
    b64 = base64.b64encode(image_data).decode('utf-8')
    return b64

def get_image_dimensions(image_path: str) -> tuple:
    """Get image width and height."""
    from PIL import Image
    img = Image.open(image_path)
    return (img.width, img.height)

class TRTLLMClient:
    def chat_with_image(self, 
                       text: str, 
                       image_path: str,
                       **kwargs) -> LLMResponse:
        """Send chat message with image attachment."""
        # Validate image file exists
        if not os.path.exists(image_path):
            raise FileNotFoundError(f"Image not found: {image_path}")
        
        # Prepare content blocks
        image_b64 = image_to_base64(image_path)
        content_blocks = [
            {"type": "text", "text": text},
            {
                "type": "image_url",
                "image_url": {
                    "url": f"data:image/{get_mime_type(image_path)};base64,{image_b64}"
                }
            }
        ]
        
        # Create message with multimodal content
        messages = kwargs.get('messages', [])
        messages.append({
            "role": "user",
            "content": content_blocks  # Array instead of string
        })
        
        # Send request
        response = self._post(
            "/v1/chat/completions",
            {
                **kwargs,
                "messages": messages
            }
        )
        
        return self._parse_response(response)
```

**File: `clients/cli/trtllm_client.py` (CLI command handler)**
```python
def handle_command(client: TRTLLMClient, 
                  command: Command, 
                  conversation: Conversation | None = None):
    # NEW: Image command
    if command.name == "image":
        # Format: //image <text> <image_path>
        # Example: //image What is this? /path/to/photo.jpg
        parts = command.argument.split(' ', 1)
        text = parts[0] if parts else "What is this?"
        image_path = parts[1] if len(parts) > 1 else ""
        
        if not image_path:
            print("Usage: //image <question> <image_path>")
            print("Example: //image What is in this? ./photo.jpg")
            return
        
        # Send request
        conversation.add_image_message(text, image_path)
        response = client.chat_with_image(text, image_path)
        # ... handle response
```

**File: `clients/cli/conversation.py` (new methods)**
```python
def add_image_message(self, text: str, image_path: str) -> dict:
    """Add a text+image message to conversation."""
    image_b64 = image_to_base64(image_path)
    content_blocks = [
        {"type": "text", "text": text},
        {
            "type": "image_url",
            "image_url": {
                "url": f"data:image/jpeg;base64,{image_b64}"
            },
            "image_metadata": {
                "filename": os.path.basename(image_path),
                "size": os.path.getsize(image_path),
                "dimensions": get_image_dimensions(image_path)
            }
        }
    ]
    
    msg = {
        "role": "user",
        "content": text,  # Keep for compat
        "content_blocks": content_blocks,
        "timestamp": datetime.now().isoformat()
    }
    self.messages.append(msg)
    return msg
```

#### Server Changes

**File: `server/openai_server.py`**
```python
@app.route('/v1/chat/completions', methods=['POST'])
def chat_completions():
    """Handle chat completions with multimodal support."""
    request_data = request.get_json()
    messages = request_data.get('messages', [])
    
    # NEW: Validate and process multimodal content
    for msg in messages:
        # Handle both string content (backward compat) and array content
        if isinstance(msg.get('content'), list):
            # Multimodal message - extract images and text
            msg['content_blocks'] = msg['content']
            
            # Reconstruct text-only content for logging
            text_parts = []
            for block in msg['content']:
                if block.get('type') == 'text':
                    text_parts.append(block.get('text', ''))
            msg['content'] = ' '.join(text_parts)
        
        # Validate images if present
        validate_multimodal_content(msg.get('content_blocks', []))
    
    # Continue with normal processing
    # ... rest of function
```

**File: `server/prompt_renderer.py`**
```python
def render_messages_to_prompt(messages: List[Dict], 
                             tools: Optional[List] = None,
                             **kwargs) -> str:
    """Convert OpenAI messages to LLM prompt, handling multimodal."""
    prompt_parts = []
    
    for msg in messages:
        role = msg['role']
        
        # Handle multimodal content
        if 'content_blocks' in msg:
            # Extract text and images separately
            text_parts = []
            images = []
            
            for block in msg['content_blocks']:
                if block['type'] == 'text':
                    text_parts.append(block['text'])
                elif block['type'] == 'image_url':
                    # Store for image processing
                    images.append(block['image_url']['url'])
            
            # Format for LLM
            if text_parts:
                text_content = ' '.join(text_parts)
                prompt_parts.append(f"[{role.upper()}]\n{text_content}")
            
            # Images handled separately by LLM backend
            msg['_images'] = images  # Store for Qwen processing
        else:
            # Backward compat: string content
            content = msg.get('content', '')
            prompt_parts.append(f"[{role.upper()}]\n{content}")
    
    return '\n\n'.join(prompt_parts)
```

**File: `server/qwen_service.py` (Qwen integration)**
```python
class QwenService:
    def generate(self, 
                prompt: str,
                images: Optional[List[str]] = None,
                **params) -> GenerateResult:
        """Generate response with optional images."""
        
        # Phase 3A: Handle images if provided
        if images:
            # TODO: Verify Qwen API for image handling
            # Likely format:
            # - images: list of base64 strings or URLs
            # - image_placeholder_id: position in prompt
            
            # Pseudo-code (needs TensorRT-LLM docs):
            # result = self.llm.generate(
            #     prompt=prompt,
            #     images=images,
            #     sampling_params=SamplingParams(**params)
            # )
            pass
        else:
            # Existing path: text only
            sampling_params = SamplingParams(**params)
            result = self.llm.generate(prompt, sampling_params=sampling_params)
        
        return result
```

**File: `server/sqlite_history.py`**
```python
def save_message(self, conversation_id: int, 
                role: str, 
                content: str,
                content_blocks: Optional[Dict] = None,
                **kwargs):
    """Save message with optional multimodal content."""
    
    # Determine if this message has images
    has_images = False
    image_count = 0
    
    if content_blocks:
        for block in content_blocks:
            if block.get('type') == 'image_url':
                has_images = True
                image_count += 1
    
    # Store in database
    sql = """
    INSERT INTO messages 
    (conversation_id, role, content, content_blocks, 
     has_images, image_count, metadata)
    VALUES (?, ?, ?, ?, ?, ?, ?)
    """
    
    self.conn.execute(sql, (
        conversation_id,
        role,
        content,
        json.dumps(content_blocks) if content_blocks else None,
        has_images,
        image_count,
        json.dumps(kwargs.get('metadata', {}))
    ))
    
    self.conn.commit()
```

---

## 🔀 Backward Compatibility

### Message Format Handling

**Rules:**
1. If `content` is string → Legacy path (existing behavior)
2. If `content` is array → Multimodal path (Phase 3A new)
3. If `content_blocks` exists → Use it (priority)
4. API accepts both formats, normalizes internally

### Database Migration

**Strategy:**
- Add `content_blocks` column as NULL by default
- Existing messages remain unchanged
- New messages populate both `content` (text summary) and `content_blocks`
- Queries can handle both columns transparently

### Client Compatibility

**OpenAI Python Client:**
```python
from openai import OpenAI

client = OpenAI(api_key="...", base_url="http://localhost:8000/v1")

# Phase 3A: Both formats work
response = client.chat.completions.create(
    model="qwen-3.8b",
    messages=[
        {
            "role": "user",
            "content": [  # Array format (new)
                {"type": "text", "text": "What's in this?"},
                {
                    "type": "image_url",
                    "image_url": {"url": "data:image/jpeg;base64,..."}
                }
            ]
        }
    ]
)

# Legacy format still works
response = client.chat.completions.create(
    model="qwen-3.8b",
    messages=[
        {"role": "user", "content": "What is 2+2?"}  # String (old)
    ]
)
```

### Hermes Integration

**Assumption:** Hermes uses OpenAI-compatible format  
**Requirement:** Server must accept and pass through multimodal messages  
**Testing:** Verify Hermes can send multimodal requests and get responses

---

## 🧪 Testing Strategy

### Phase 3A Testing

**Unit Tests:**
```python
# test_multimodal.py

def test_image_to_base64():
    """Test image encoding."""
    b64 = image_to_base64('test.jpg')
    assert b64.startswith('/')  # Base64 safe characters
    assert len(b64) > 1000  # Reasonable size

def test_content_blocks_parsing():
    """Test parsing OpenAI format."""
    content = [
        {"type": "text", "text": "What is this?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
    ]
    # Verify server can parse

def test_backward_compat():
    """Test string content still works."""
    msg = {"role": "user", "content": "What is 2+2?"}
    # Verify server processes as before
```

**Integration Tests:**
```bash
# Test multimodal request
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen-3.8b",
    "messages": [{
      "role": "user",
      "content": [
        {"type": "text", "text": "What is in this image?"},
        {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
      ]
    }]
  }'

# Test legacy format still works
curl -X POST http://localhost:8000/v1/chat/completions \
  -H "Content-Type: application/json" \
  -d '{
    "model": "qwen-3.8b",
    "messages": [{"role": "user", "content": "What is 2+2?"}]
  }'
```

**CLI Tests:**
```bash
# CLI with image
python3 clients/cli/trtllm_client.py
> //image What is in this photo? /path/to/image.jpg

# Batch prompts with images (Phase 3B)
python3 clients/cli/trtllm_client.py --prompts ./prompts/test_multimodal.json
```

### Phase 3B Testing

**Multiple Images:**
```python
# test_multiple_images.py

def test_multiple_images():
    """Test comparing images."""
    messages = [{
        "role": "user",
        "content": [
            {"type": "text", "text": "Compare these images"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}},
        ]
    }]
    # Verify server processes both
```

---

## 🎓 Key Questions Answered

### Q: Does Qwen 3.8B support multimodal in TensorRT-LLM?

**Investigation Needed:**
- Check Qwen documentation for image input format
- Check TensorRT-LLM Qwen integration for multimodal API
- Determine if images are Base64-encoded or file paths
- Check token limits for images

**Likely Approach:**
- Qwen expects images as Base64 in prompt
- Or special image tokens in prompt + images separately
- TensorRT-LLM likely handles via generation params

### Q: What about image size limits?

**Approach:**
- Phase 3A: Document max size (e.g., 10MB)
- Validate on client before sending
- Reject on server if too large
- Future: Compression/resizing pipeline

### Q: How to store images in database?

**Approach (Phase 3A):**
- Don't store base64 in `content_blocks` for large images
- Store reference: filename, path, URL
- Keep base64 only during session (not persisted)
- For large images: Store on disk, reference by path

**Future (Phase 3B+):**
- File storage strategy (cloud, local, CDN)
- Image cache for frequently accessed images
- Garbage collection for old image files

### Q: Compatibility with Hermes?

**Strategy:**
- Hermes sends multimodal via OpenAI format
- Server receives and passes to Qwen
- Response format unchanged
- Testing: Configure Hermes client against TRT-LLM server

### Q: What about image URLs (not data URLs)?

**Phase 3A:** Only support Base64 data URLs (`data:image/...;base64,...`)  
**Phase 3B+:** Could support HTTP URLs (with security considerations)  
**Security:** Only allow local files or allowlisted URLs

---

## 🗺️ Revised Roadmap

### Phase 3A: Multimodal Image Input (NEW PRIORITY) - 25-35 hours
**Recommended to start immediately**

```
Week 1 (12-15 hours):
  □ Design validation & Qwen API research (2h)
  □ Database migration (2h)
  □ Client image encoding (3h)
  □ Client CLI command (2h)
  □ Testing infrastructure (2h)

Week 2 (13-20 hours):
  □ Server multimodal parsing (3h)
  □ Prompt renderer updates (2h)
  □ Qwen integration (5h) ← May take longer based on API
  □ Conversation persistence (2h)
  □ Integration testing (3-5h)
  □ Documentation (2h)
```

### Phase 3B: Multiple Images - 10-15 hours
**After Phase 3A working**

```
  □ Client multi-image support (2h)
  □ Conversation handling (2h)
  □ Server processing (2h)
  □ Qwen multi-image (3h)
  □ Testing & docs (2-4h)
```

### Phase 3C: Web Client - 20-30 hours
**After multimodal solid**

```
  □ Browser UI with image upload (10h)
  □ WebSocket/polling (5h)
  □ Image preview (3h)
  □ Reuse components from CLI (2h)
  □ Testing (5h)
```

---

## 📚 Resources Needed

### Documentation to Review
- [ ] Qwen 3.8B official documentation (image input format)
- [ ] TensorRT-LLM Qwen integration guide
- [ ] OpenAI multimodal message format spec
- [ ] Hermes API documentation (for compatibility)

### Code References
- [ ] OpenAI Python client multimodal example
- [ ] PIL/Pillow for image handling
- [ ] Base64 encoding patterns in existing codebase

### External Dependencies
```python
# In clients/cli/requirements.txt (add):
Pillow>=9.0.0  # For image operations
base64-python  # Already in stdlib

# In server/requirements.txt (add):
# TensorRT-LLM should already have image support
# Verify: Qwen multimodal API in current version
```

---

## ✅ Implementation Checklist

### Pre-Implementation
- [ ] Verify Qwen 3.8B image format in TensorRT-LLM docs
- [ ] Review OpenAI multimodal format specification
- [ ] Plan database migration
- [ ] Design image storage strategy

### Phase 3A Implementation
- [ ] Add image_to_base64() utility
- [ ] Add get_image_dimensions() utility
- [ ] Update Conversation class
- [ ] Add //image CLI command
- [ ] Update client.chat() to handle arrays
- [ ] Add chat_with_image() method
- [ ] Update server request handling
- [ ] Update prompt_renderer.py
- [ ] Update qwen_service.py
- [ ] Database migration script
- [ ] Unit tests
- [ ] Integration tests
- [ ] Documentation update

### Phase 3B Implementation
- [ ] Extend CLI to accept multiple images
- [ ] Update content_blocks format
- [ ] Server processing for multiple images
- [ ] Qwen multi-image support
- [ ] Test image comparison
- [ ] Update documentation

### Phase 3C Implementation
- [ ] Web UI scaffold
- [ ] Image upload widget
- [ ] Image preview
- [ ] WebSocket connection
- [ ] Reuse response_handler, tool_display
- [ ] Full integration testing

---

## 🎛️ Model Capability Management System (Phase 3A+)

### Why This Matters

As we add more features (tool calling, multimodal, etc.), not all models support all capabilities. Some future models may support image/video generation rather than analysis, middle-layer cycling for accuracy, or other specialized features. The server must:

1. Know which capabilities each model supports
2. Gracefully reject requests for unsupported capabilities
3. Provide clear, OpenAI-compatible error messages
4. Support future capabilities without code changes

### YAML Capability Flags

Add a `capabilities` section to each model in `config.yaml`:

```yaml
models:
  qwen_3_8b:
    model_name: "Qwen/Qwen-3B-Instruct"
    model_path: "/path/to/engine"
    capabilities:
      text:
        enabled: true
        description: "Text input and output"
      tool_calling:
        enabled: true
        description: "OpenAI-compatible tool calling"
        requires_format: "openai_tools"
      multimodal:
        type: "vision"
        enabled: true
        image_formats: ["jpeg", "png", "webp"]
        max_image_size_mb: 20
        max_images_per_request: 1
        description: "Single image analysis"
      # Future capabilities
      image_generation:
        enabled: false
        description: "Image generation (not supported)"
      video_analysis:
        enabled: false
        description: "Video analysis (not supported)"
      middle_layer_cycling:  # Qwen 4B feature
        enabled: false
        description: "Middle layer cycling for higher accuracy"

  # Text-only model example
  phi_2b:
    model_name: "Microsoft/phi-2"
    model_path: "/path/to/engine"
    capabilities:
      text:
        enabled: true
      tool_calling:
        enabled: false  # Phi doesn't support tool calling
      multimodal:
        enabled: false  # Phi is text-only
```

### Capability Checking Logic

**Before processing any request, server checks:**

```python
def check_request_capability(request: ChatCompletionRequest, model_config: dict) -> tuple[bool, str]:
    """
    Check if model supports requested capabilities.
    Returns: (is_supported, error_message)
    """
    capabilities = model_config.get("capabilities", {})
    
    # Check multimodal
    if request.has_multimodal_content():
        if not capabilities.get("multimodal", {}).get("enabled"):
            return False, "Model does not support multimodal/vision input"
        
        # Check image count
        image_count = request.count_images()
        max_images = capabilities["multimodal"].get("max_images_per_request", 1)
        if image_count > max_images:
            return False, f"Model supports max {max_images} images per request"
    
    # Check tool calling
    if request.tools:
        if not capabilities.get("tool_calling", {}).get("enabled"):
            return False, "Model does not support tool calling"
    
    return True, ""
```

### OpenAI-Compatible Error Response

When a capability is not supported:

```json
{
  "error": {
    "message": "Model does not support multimodal/vision input",
    "type": "invalid_request_error",
    "param": "messages",
    "code": "unsupported_capability"
  }
}
```

### Server Response Handling

```python
class UnsupportedCapabilityError(Exception):
    """Raised when a model doesn't support a requested capability"""
    def __init__(self, capability: str, model: str):
        self.capability = capability
        self.model = model
    
    def to_openai_error(self):
        return {
            "error": {
                "message": f"Model '{self.model}' does not support {self.capability}",
                "type": "invalid_request_error",
                "code": "unsupported_capability",
                "capability": self.capability
            }
        }
```

### Extensibility for Future Capabilities

The system is designed to handle future capabilities without code changes:

```yaml
# When Qwen 4B is added with middle-layer cycling
qwen_4b:
  capabilities:
    text: {enabled: true}
    tool_calling: {enabled: true}
    multimodal: {enabled: true, type: "vision"}
    image_generation: {enabled: true, formats: ["png", "jpeg"]}
    video_analysis: {enabled: true}
    middle_layer_cycling:
      enabled: true
      description: "Cycle middle layers for higher accuracy"
      performance_boost_percent: 15
```

New capabilities are automatically picked up by the generic capability checker without code modifications.

### Implementation Checklist

**Step 0A: Model Capability Schema (Integrated with Phase 3A)**

- [ ] Design and document capability flags in YAML
- [ ] Add sample capabilities to config.yaml for Qwen 3.8B
- [ ] Implement capability schema validation
- [ ] Create UnsupportedCapabilityError class
- [ ] Add check_request_capability() function
- [ ] Log capability checks for debugging

**Step 0B: Server Integration (Integrated with Phase 3A)**

- [ ] Load capabilities from YAML on startup
- [ ] Add capability check to request pipeline (before processing)
- [ ] Return OpenAI-compatible error for unsupported capabilities
- [ ] Update API error responses
- [ ] Add /v1/models endpoint to report capabilities

**Step 0C: Testing (Integrated with Phase 3A)**

- [ ] Unit test: Check multimodal on text-only model → error
- [ ] Unit test: Check tool calling on model without support → error
- [ ] Unit test: Check valid request on supported model → pass
- [ ] Integration test: End-to-end unsupported capability flow
- [ ] Integration test: Verify existing text functionality unaffected

---

## 🎓 Summary

**Current State:** Text-only OpenAI-compatible server (80% compatible)

**After Phase 3A:** Multimodal image support (maintaining 80%+ compatibility)

**Key Design Decisions:**
1. Use OpenAI's standard `content` array format
2. Base64 encoding for images (data URLs)
3. Backward compatible with string content
4. Database tracking for image metadata
5. Server-agnostic approach (works with Hermes, OpenAI clients)

**Next Steps:**
1. ✅ Approve design
2. Research Qwen image API in TensorRT-LLM
3. Create detailed implementation plan for Phase 3A
4. Begin Phase 3A implementation

**Risk:** Qwen API unknown → Phase 3A research should clarify this in first 2 hours
