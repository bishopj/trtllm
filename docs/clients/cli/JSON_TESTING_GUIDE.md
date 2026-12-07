# JSON Prompt Testing Guide

## Overview

The TRT-LLM client now supports running test suites from JSON files instead of always requiring keyboard input. This enables:

- **Repeatable testing**: Run the exact same sequence of prompts every time
- **Automated debugging**: Test LLM inference servers without manual console input
- **Regression testing**: Verify server changes don't break existing behavior
- **Batch processing**: Process multiple prompts in one run
- **Future extensibility**: Add metadata like temperature, model parameters per prompt

## Usage

### Interactive Mode (Default)

```bash
python trtllm_client.py
```

Reads prompts from keyboard. Type `quit` or `exit` to end.

### Test Mode (From JSON File)

```bash
python trtllm_client.py --prompts test_prompts_example.json
```

Reads prompts from JSON file and processes them sequentially.

## JSON File Format

### Format 1: Simple Array of Strings

Simplest format - just an array of prompt strings.

```json
[
  "What is 2+2?",
  "Solve x + 5 = 10",
  "What is artificial intelligence?"
]
```

**Use this for**: Quick test suites, simple debugging

### Format 2: Array of Objects (Recommended)

Supports metadata for each prompt. Currently unused metadata fields can be added for future features.

```json
[
  {
    "prompt": "What is 2+2?",
    "category": "math",
    "expected_difficulty": "easy"
  },
  {
    "prompt": "Solve the quadratic equation: x^2 - 5x + 6 = 0",
    "category": "math",
    "expected_difficulty": "medium"
  },
  {
    "prompt": "What is artificial intelligence?",
    "category": "general",
    "expected_difficulty": "easy"
  }
]
```

**Use this for**: Organized test suites with categorization, future-proofing

## Behavior Differences

### Interactive Mode
- Displays `>` prompt waiting for input
- User can type `quit` or `exit` to stop
- Errors are displayed but don't stop the loop
- User can retry after an error

### Test Mode
- Displays loaded prompt count before starting
- Shows each prompt as `> prompt text` before sending to LLM
- Displays "All prompts processed." when finished
- Errors are logged but processing continues to next prompt
- No user interaction needed

## Example Files

### `test_prompts_example.json`
Simple array format with 5 basic test prompts.

```bash
python trtllm_client.py --prompts test_prompts_example.json
```

### `test_prompts_with_metadata.json`
Object format with categorization and difficulty levels.

```bash
python trtllm_client.py --prompts test_prompts_with_metadata.json
```

## Error Handling

| Error | Behavior |
|-------|----------|
| File not found | Displays error and exits |
| Invalid JSON | Displays error and exits |
| Wrong format | Displays error and exits (shows expected format) |
| LLM connection error (test mode) | Logs error, continues to next prompt |

## Future Extensions

The object format supports adding metadata for future features:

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

These can be implemented in `load_prompts_from_json()` and `main()` as needed.

## Tips for Effective Testing

1. **Keep prompts diverse**: Mix easy, medium, and hard questions
2. **Test edge cases**: Include prompts that might break the server
3. **Categorize prompts**: Use metadata to organize your test suite
4. **Comment your tests**: Add descriptive category names
5. **Small test sets first**: Start with 5-10 prompts, expand as needed
6. **Version your tests**: Consider keeping test files in version control

## Examples

### Test math capabilities
```json
["What is 2+2?", "Solve x^2 - 5x + 6 = 0", "Calculate the derivative of x^3"]
```

### Test reasoning
```json
["Why is the sky blue?", "Explain quantum mechanics", "What is the meaning of life?"]
```

### Test consistency
Run the same test file multiple times to verify consistent responses.

## Command Line Help

```bash
python trtllm_client.py --help
```

Shows all available options and usage examples.
