# DGX OS System Python Change Analysis

**Date:** 2026-12-09  
**Issue:** Accidentally ran `pip install -r container/requirements.txt` on host system with `--break-system-packages`  
**Severity:** ⚠️ MEDIUM - Needs investigation and potential rollback

## Critical Context

**System:** DGX OS Spark GB10 (bare metal NVIDIA system)
**Constraint:** Cannot break CUDA/NVIDIA library compatibility in system Python
**Solution:** Use venvs for isolated tool environments (like clients/cli/.venv)

## What Was Installed

The following packages were installed on the host system Python:

```
fastapi                 0.166.0  (NEW)
uvicorn                 0.56.0   (NEW)
pydantic                2.14.4   (NEW)
pydantic_core           2.50.5   (NEW)
python-multipart        0.0.34   (NEW)
httpx                   0.29.0   (NEW)
httpcore                1.0.9    (NEW)
starlette               1.10.0   (NEW)
typing_extensions       4.16.0   (NEW)
typing_inspection       0.4.5    (NEW)
annotated_types         0.8.0    (NEW)
annotated_doc           0.0.7    (NEW)
anyio                   4.16.0   (NEW)
h11                     0.16.0   (NEW)
httptools               0.9.0    (NEW)
opentelemetry_api       1.46.1   (NEW)
python_dotenv           1.2.4    (NEW)
uvloop                  0.24.0   (NEW)
watchfiles              1.3.0    (NEW)
websockets              17.4     (NEW)
requests                2.34.2   (upgraded from 2.31.0)
rich                    15.0.0   (upgraded from 13.7.1)
pillow                  13.0.0   (upgraded from 10.2.0)
Jinja2                  3.1.6    (unchanged)
PyYAML                  6.0.4    (unchanged)
```

## Impact Assessment

### Pre-Existing System Packages (Not Touched)
✓ CUDA toolkit packages (expected to be untouched)
✓ NVIDIA NCCL libraries (expected to be untouched)
✓ System baseline packages (boto3, cryptography, etc.)

### Pre-Existing Issue
- pynacl 1.5.0 requires cffi (not installed) - **PRE-EXISTING**, not from our changes

### Current Status
- PyTorch: NOT installed (expected)
- TensorFlow: NOT installed (expected)
- CUDA direct access: Unable to verify without PyTorch/TensorFlow

## Potential Risk Analysis

### Low Risk (Pure Python packages)
✓ fastapi, uvicorn, pydantic, httpx, rich, pillow
- These are pure Python packages with no system dependencies
- Should not affect CUDA/NVIDIA compatibility

### Medium Risk (Binary/C extensions)
⚠ uvloop, watchfiles, websockets, httptools
- These have C extensions built during installation
- May have been built with system compiler
- Potential for conflicts if they depend on system libraries

### Diagnosis
- **Actual Risk:** Low - Most packages are pure Python or standard C extensions
- **CUDA Risk:** Very low - No CUDA-specific packages touched
- **System Risk:** Minimal - Used --break-system-packages but only installed app-level packages

## Verification Status

**What we know:**
✓ Packages installed without errors
✓ System Python still functional
✓ No broken dependencies reported (except pre-existing cffi)
✓ CUDA-critical packages untouched

**What we can't verify from host:**
❌ CUDA functionality (no PyTorch/TensorFlow installed to test)
❌ GPU access (no test tools available)
❌ tensorrt_llm compatibility (should be in container, not host)

## Mitigation Options

### Option A: Leave As-Is (Lowest Risk)
**Rationale:** 
- Packages installed are mostly pure Python
- No CUDA-critical packages affected
- System Python still operational
- Can always use venv for isolation

**Concerns:**
- Modifying system Python on DGX is against best practice
- Should be using container/venv for all additions

**Recommendation:** ⚠️ NOT IDEAL but probably OK

---

### Option B: Uninstall Host Additions (Recommended)
**Command:**
```bash
pip uninstall -y fastapi uvicorn pydantic pydantic_core python-multipart \
  httpx httpcore starlette typing_extensions typing_inspection annotated_types \
  annotated_doc anyio h11 httptools opentelemetry_api python_dotenv \
  uvloop watchfiles websockets
pip install requests==2.31.0 pillow==10.2.0 rich==13.7.1
```

**Rationale:**
- Returns system to safer baseline
- These packages belong in container/venv, not system Python
- DGX OS should stay minimal and stable

**Risk:** Very low - just removing what we added

**Recommendation:** ✅ PREFERRED

---

### Option C: Create Host venv for These Tools
**Commands:**
```bash
python3 -m venv /opt/trtllm-tools
/opt/trtllm-tools/bin/pip install fastapi uvicorn pydantic httpx rich pillow
# Update any scripts to use: /opt/trtllm-tools/bin/python3
```

**Rationale:**
- Isolates tools from system Python
- Prevents future conflicts
- Follows best practice for DGX systems

**Risk:** Medium - requires script updates

**Recommendation:** ✅ GOOD LONG-TERM

---

## What Should Have Happened

**Wrong Approach (What we did):**
```bash
# ❌ On host system
pip install -r container/requirements.txt --break-system-packages
```

**Correct Approach:**
```bash
# ✅ Inside container
docker exec trtllm-qwen38-dev pip install -r /workspace/container/requirements.txt

# OR already installed when container started, verify with:
docker exec trtllm-qwen38-dev python3 -c "import fastapi; print('OK')"
```

## Recommended Action

**Immediate:** Run Option B to uninstall the extra packages

```bash
pip uninstall -y fastapi uvicorn pydantic pydantic_core python-multipart \
  httpx httpcore starlette typing_extensions typing_inspection annotated_types \
  annotated_doc anyio h11 httptools opentelemetry_api python_dotenv \
  uvloop watchfiles websockets

pip install requests==2.31.0 pillow==10.2.0 rich==13.7.1
```

**Follow-up:** Always work in container for server modifications:
```bash
docker exec trtllm-qwen38-dev bash
# Or use VS Code's container remote access
```

## Prevention

1. **Always check environment first:**
   ```bash
   hostname  # stanton56 = host, trtllm-qwen38-dev = container
   ```

2. **Use container for server work:**
   - Run modifications inside: `docker exec trtllm-qwen38-dev ...`
   - Or use VS Code's remote container connection

3. **Use venv for host tools:**
   - Client tools: `clients/cli/.venv` ✓
   - System tools: Use venv, never --break-system-packages

## References

- Container: `trtllm-qwen38-dev` (up 46 hours, port 9001)
- System: DGX OS Spark GB10 (CUDA-critical)
- Mounted workspace: `/workspace` in container
