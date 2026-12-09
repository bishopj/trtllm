# TensorRT-LLM Dependency Information

## Current Status

**tensorrt_llm is NOT installed** in the current environment.

```
Environment           | Status
─────────────────────────────
System Python         | ✗ Not installed
Server venv           | ✗ Not installed
CLI venv              | ✓ Not required (CLI only)
container/req.txt     | ✗ Not listed
```

## Why TensorRT-LLM is Missing

### Design Intention

This project is designed to run within **NVIDIA's official TensorRT-LLM Docker container**, which comes pre-built with:
- TensorRT-LLM library (compiled)
- CUDA/GPU support
- Optimized tensor operations
- Pre-configured environment

**Reference:** [container/README.md](/workspace/trtllm/container/README.md)
```
GPU dependencies:
    provided by TensorRT-LLM container image
```

### Current Setup

We're running on a **bare Ubuntu 24.04 system** (not in the official container):
- ARM64 (aarch64) architecture
- NVIDIA GPU available
- No pre-built TensorRT-LLM available

## Impact on Server

The server **CANNOT RUN** without tensorrt_llm because:

**[qwen_service.py](/workspace/trtllm/server/qwen_service.py) line 1:**
```python
from tensorrt_llm import LLM
```

**[qwen_service.py](/workspace/trtllm/server/qwen_service.py) lines 54-57:**
```python
self.llm = LLM(
    model=model_cfg["path"],
    max_batch_size=batch_size
)
```

Without tensorrt_llm, the QwenService cannot instantiate the model, causing server startup to fail.

## Solution Options

### Option 1: Use Official TensorRT-LLM Container (RECOMMENDED)

This is the **intended approach**:

```bash
# Pull NVIDIA's official TensorRT-LLM container
docker pull nvcr.io/nvidia/tensorrt-llm:latest

# Run with volume mount
docker run --gpus all \
  -v /workspace/trtllm:/workspace/trtllm \
  nvcr.io/nvidia/tensorrt-llm:latest \
  python /workspace/trtllm/server/start_server.py
```

**Advantages:**
- ✅ Fully supported, pre-built environment
- ✅ Optimal GPU performance
- ✅ All dependencies guaranteed to work
- ✅ No compilation needed

**Disadvantages:**
- Requires Docker installation
- Large image size (~10+ GB)
- Hardware-specific (needs NVIDIA GPU)

### Option 2: Install tensorrt_llm from PyPI

Attempt to install from Python Package Index:

```bash
pip install tensorrt-llm==1.3.0 --break-system-packages
```

**Available Versions:**
- Latest: 1.3.0
- Other: 1.2.1, 1.2.0, 1.1.0, 1.0.0, 0.21.0, 0.20.0, ...

**Advantages:**
- ✅ No Docker required
- ✅ Faster startup

**Disadvantages:**
- ❌ May fail on ARM64 architecture (pre-built wheels limited)
- ❌ No guarantee of success
- ❌ Requires C++ build tools
- ❌ May have system dependency conflicts

### Option 3: Create Mock/Stub Implementation

Create a mock QwenService for API testing without real inference:

```python
class MockQwenService:
    """Mock implementation for testing server API without TensorRT."""
    
    def __init__(self, config_file):
        self.cfg = load_config(config_file)
        logger.info("Mock service loaded (no real inference)")
    
    def generate(self, prompt, sampling_settings=None):
        return {
            "text": f"[Mock response to: {prompt[:50]}...]",
            "finish_reason": "stop",
            "token_count": 42,
        }
```

**Advantages:**
- ✅ Server can start and serve API
- ✅ Useful for client/API testing
- ✅ No dependencies or GPU needed
- ✅ Fast development cycle

**Disadvantages:**
- ❌ No real inference
- ❌ Mock responses only
- ❌ Not suitable for production
- ❌ Not useful for model testing

## Recommendation

**For this development environment:**

Since we're on a bare Ubuntu system outside the intended container setup:

1. **If you need real model inference:** Use Option 1 (Official Docker container)
2. **If you need API/server testing:** Use Option 3 (Mock implementation)
3. **If you want to try PyPI install:** Use Option 2 (may not work on ARM64)

## Configuration

To activate mock mode (if implemented), you could use an environment variable:

```bash
export USE_MOCK_MODEL=true
python server/start_server.py
```

## References

- **TensorRT-LLM GitHub:** https://github.com/NVIDIA/TensorRT-LLM
- **NVIDIA Container:** https://docs.nvidia.com/deeplearning/tensorrt/container-release-notes/
- **PyPI Package:** https://pypi.org/project/tensorrt-llm/
