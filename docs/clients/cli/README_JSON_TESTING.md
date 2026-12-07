# TRT-LLM Client: JSON Prompt Testing Feature

## Quick Start

### Run with keyboard input (interactive mode - default)
```bash
python trtllm_client.py
```

### Run with test prompts from JSON file
```bash
python trtllm_client.py --prompts test_prompts_example.json
```

## Why Test Mode?

**Problem**: Testing LLM servers requires manually typing the same prompts repeatedly
**Solution**: Save prompts to JSON, run reproducible test suites

**Benefits**:
- ✓ Repeatable tests: Run exact same prompts every time
- ✓ Automated testing: No keyboard input needed
- ✓ Debugging: Easily reproduce issues with LLM server
- ✓ Regression testing: Verify server changes don't break existing behavior
- ✓ Batch processing: Process 10+ prompts in one run
- ✓ Future extensibility: Add temperature/model config per prompt

## Two JSON Formats

### Format 1: Simple Array (Quickest)
```json
[
  "What is 2+2?",
  "Solve x + 5 = 10",
  "What is artificial intelligence?"
]
```

**Use this for**: Quick tests, small test suites

**Example file**: `test_prompts_example.json`

### Format 2: Objects with Metadata (Recommended)
```json
[
  {
    "prompt": "What is 2+2?",
    "category": "math",
    "expected_difficulty": "easy"
  },
  {
    "prompt": "Solve x^2 - 5x + 6 = 0",
    "category": "math",
    "expected_difficulty": "medium"
  }
]
```

**Use this for**: Organized test suites, categorization, future feature preparation

**Example file**: `test_prompts_with_metadata.json`

## Behavior Comparison

| Feature | Interactive | Test Mode |
|---------|-------------|-----------|
| Input source | Keyboard | JSON file |
| Prompt display | `>` only | Shows full prompt |
| When to stop | `quit`/`exit` or Ctrl+C | All prompts done |
| Error handling | Shows error, continues | Shows error, continues |
| Human interaction | Required | Not needed |

## Example Usage Workflow

### 1. Create a test file
```bash
# Using simple format
cat > my_tests.json << 'ENDOFJSON'
[
  "What is 2+2?",
  "What is AI?",
  "Solve x + 3 = 7"
]
ENDOFJSON
```

### 2. Run the test
```bash
python trtllm_client.py --prompts my_tests.json
```

### 3. View output
Each prompt is displayed, then the LLM response is shown with thinking/answer separated.

```
Loaded 3 prompts from my_tests.json

> What is 2+2?
======================================================================
THINKING
======================================================================
Let me calculate...

======================================================================
ANSWER
======================================================================
2 + 2 = 4

> What is AI?
...
```

## Command Reference

### Show help
```bash
python trtllm_client.py --help
```

### Interactive mode
```bash
python trtllm_client.py
```
Type your prompts. Exit with `quit` or `exit`.

### Test mode with simple array
```bash
python trtllm_client.py --prompts prompts.json
```
Where `prompts.json` is `["prompt1", "prompt2", ...]`

### Test mode with metadata
```bash
python trtllm_client.py --prompts prompts.json
```
Where `prompts.json` is `[{"prompt": "..."}, ...]`

## Example Test Scenarios

### Math Testing
```json
[
  "What is 2+2?",
  "What is 15 * 7?",
  "Solve x^2 = 16",
  "What is the square root of 100?"
]
```

### AI/ML Testing
```json
[
  "What is machine learning?",
  "Explain neural networks",
  "What is deep learning?",
  "How does gradient descent work?"
]
```

### Consistency Testing
```json
[
  "What is 2+2?",
  "What is 2+2?",
  "What is 2+2?"
]
```
Run multiple times to verify consistency.

## Implementation Details

### New Function: `load_prompts_from_json(filepath)`
- Loads prompts from JSON file
- Supports both simple and object formats
- Validates file exists and JSON is valid
- Returns list of prompt strings
- Raises `FileNotFoundError`, `json.JSONDecodeError`, or `ValueError` on error

### Enhanced `main()` Function
- Adds `--prompts` command-line argument
- Auto-detects interactive vs. test mode
- In test mode:
  - Loads JSON file at startup
  - Shows prompt count
  - Echoes each prompt before sending
  - Continues on error (resilient)
  - Shows completion message
- Fully backward compatible

## Future Extensions (Ready to Add)

The object format supports additional fields for future implementation:

```json
[
  {
    "prompt": "What is 2+2?",
    "temperature": 0.7,
    "max_tokens": 100,
    "system_prompt": "You are a math tutor",
    "category": "math",
    "expected_output_contains": "4"
  }
]
```

Could implement:
- Per-prompt temperature/max_tokens
- Per-prompt system prompts
- Output validation
- Performance metrics
- Result logging

## Troubleshooting

### File not found
```
ERROR: Failed to load prompts: Prompt file not found: missing.json
```
**Solution**: Check file path and ensure file exists

### Invalid JSON
```
ERROR: Failed to load prompts: ...
json.decoder.JSONDecodeError: ...
```
**Solution**: Validate JSON using `python -m json.tool prompts.json`

### Wrong format
```
ERROR: Failed to load prompts: JSON must be either:
1) Array of strings: ["prompt1", "prompt2"]
2) Array of objects: [{"prompt": "text"}, ...]
```
**Solution**: Restructure JSON to one of the two supported formats

## Tips for Best Results

1. **Small test sets**: Start with 5-10 prompts
2. **Mix difficulties**: Easy, medium, and hard prompts
3. **Test edge cases**: Include prompts that might break the server
4. **Categorize**: Use metadata to organize by topic
5. **Version control**: Keep test suites in git
6. **Descriptive names**: Use clear prompt text that describes what's being tested

## Documentation

- **JSON_TESTING_GUIDE.md**: Detailed user guide
- **JSON_TESTING_SUMMARY.md**: Implementation details
- **test_prompts_example.json**: Simple format example
- **test_prompts_with_metadata.json**: Object format example

## Example Files Included

### test_prompts_example.json
Simple array format with 5 basic test prompts. Good starting point for testing.

### test_prompts_with_metadata.json
Object format with category and difficulty metadata. Shows how to organize larger test suites.

Both files are ready to use:
```bash
python trtllm_client.py --prompts test_prompts_example.json
python trtllm_client.py --prompts test_prompts_with_metadata.json
```
