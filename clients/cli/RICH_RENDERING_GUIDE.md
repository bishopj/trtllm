# Rich Rendering / Pretty-Print Troubleshooting Guide

## Overview

The TRT-LLM CLI includes **Rich rendering** (pretty-print mode) which displays:
- Formatted answer text with boxes and styling
- Proper markdown rendering (bold, italics, code blocks)
- Structured tool call displays with parameter information
- Thinking blocks in a formatted box

## Status Check

To verify Rich rendering is working:

```bash
cd clients/cli
python3 check_rich_rendering.py
```

This will show:
- ✓ All environment variables are correct
- ✓ All required modules are available
- ✓ Rich rendering is enabled in config

## Running Tests

To run a visual rendering test:

```bash
python3 check_rich_rendering.py --test
```

This outputs a sample formatted response to verify rendering works visually.

## Troubleshooting

### Pretty-Print is Disabled

If you see `Pretty-Print: OFF` when you start the CLI, enable it:

**Option 1: At runtime** (while in the CLI):
```
> //pp on
```

**Option 2: At startup** (via environment variable):
```bash
TRTLLM_USE_RICH=true python3 trtllm_client.py
```

### Rich Output is Not Styled

If you see the decorative boxes but no colors/formatting:

1. Check your terminal supports colors:
```bash
echo $TERM
# Should output something like: xterm-256color
```

2. If not, set it:
```bash
export TERM=xterm-256color
export COLORTERM=truecolor
```

3. Check for NO_COLOR environment variable:
```bash
echo $NO_COLOR
# If set to anything, unset it:
unset NO_COLOR
```

### Environment Variables Blocking Rich

Run the diagnostic with --fix flag:

```bash
python3 check_rich_rendering.py --fix
```

This checks for and identifies any environment variables that might disable Rich output.

### Still Not Working?

If Rich rendering is still not showing up:

1. Restart your terminal session (closes old environment)
2. Verify modules are installed:
```bash
pip install rich
```
3. Check Python version (requires 3.8+):
```bash
python3 --version
```

## Rich Rendering Features

### Thinking Blocks
When enabled, thinking/reasoning blocks are displayed in a formatted box:
```
════════════════════════════════════════════════════════════════════════════════
 🧠 THINKING
════════════════════════════════════════════════════════════════════════════════
 [Reasoning content displayed here]
════════════════════════════════════════════════════════════════════════════════
```

### Answer Formatting
Answers are displayed with proper markdown formatting:
- **Bold text** appears bold
- *Italic text* appears italicized
- `code` appears in a monospace font
- Markdown headers are properly styled

### Tool Calls
Tool function calls display with:
- Function name and description
- Each parameter with its type and value
- Clear visual separation

## Disabling Rich (Plain Text Mode)

If you prefer plain text output without formatting:

**Option 1: At runtime** (while in the CLI):
```
> //pp off
```

**Option 2: At startup**:
```bash
TRTLLM_USE_RICH=false python3 trtllm_client.py
```

This is useful if:
- You're on a system with limited terminal capabilities
- You want to pipe output to a file (plain text is easier to process)
- You're redirecting to another program

## Command Reference

| Command | Effect |
|---------|--------|
| `//pp on` | Enable Rich/pretty-print formatting |
| `//pp off` | Disable Rich formatting (plain text) |
| `//status` | Check current rendering mode and other settings |

## For System Administrators

If running the CLI on a headless system or in a container:

1. Ensure TERM is set appropriately:
```bash
export TERM=xterm-256color
```

2. Use `//pp off` for piping output or logging:
```bash
python3 trtllm_client.py 2>&1 | tee output.log
# Then inside CLI:
> //pp off
```

3. Test rendering in your specific environment:
```bash
python3 check_rich_rendering.py --test
```
