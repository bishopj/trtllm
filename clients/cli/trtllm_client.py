#!/usr/bin/env python3
# noqa: EXE001
"""
trtllm_client.py

Interactive TRT-LLM test harness.
"""

import argparse
import json
import unicodedata
from pathlib import Path
from typing import Optional

import requests

from commands import Command, CommandParser, LiteralInput, SlashCommandParser
from config import Config
from conversation import Conversation
from renderer import render_response, render_dispatched_response
from response_handler import parse_response, dispatch_response
from tool_display import show_tool_call_request, show_tool_call_summary
from image_utils import validate_image_file, get_image_dimensions
from chat_session import start_new_chat, set_history_images

# Import Rich renderers if available
try:
    from rich_renderer import render_response_rich, render_dispatched_response_rich
    from rich_tool_display import show_tool_call_request_rich, show_tool_call_summary as show_tool_call_summary_rich
    RICH_AVAILABLE = True
except ImportError:
    RICH_AVAILABLE = False

from client import TRTLLMClient


def handle_command(client: TRTLLMClient, command: Command, conversation: Optional[Conversation] = None, cfg: Optional[Config] = None):
    if command.action == "status":
        result = client.control("GET", "/status")
    elif command.action == "user_template":
        result = client.control("PUT", "/preferences/template", json={"template": command.argument})
    elif command.action == "admin_template":
        result = client.control("PUT", "/template", json={"template": command.argument})
    elif command.action == "admin_log_level":
        result = client.control("PUT", "/log-level", json={"level": command.argument})
    elif command.action == "tool_result":
        if not conversation:
            raise ValueError("tool_result command requires conversation context")
        # Add the tool result to conversation
        tool_call_id = command.argument
        result_content = command.extra.get("content", "") if command.extra else ""
        conversation.add_tool_result(tool_call_id, result_content)
        result = {"status": "tool_result_added", "call_id": tool_call_id}
    elif command.action == "pp_on":
        if cfg:
            cfg.use_rich = True
            result = {"status": "pretty_print_enabled"}
        else:
            raise ValueError("pp_on command requires config context")
    elif command.action == "pp_off":
        if cfg:
            cfg.use_rich = False
            result = {"status": "pretty_print_disabled"}
        else:
            raise ValueError("pp_off command requires config context")
    elif command.action == "new_chat":
        if not conversation:
            raise ValueError("new-chat command requires conversation context")
        result = {"status": "new_chat_started", "conversation_id": start_new_chat(client, conversation)}
    elif command.action in ("history_images_on", "history_images_off"):
        if not conversation:
            raise ValueError("history-images command requires conversation context")
        enabled = command.action == "history_images_on"
        set_history_images(conversation, cfg, enabled)
        result = {"status": "history_images_enabled" if enabled else "history_images_disabled"}
    elif command.action == "image":
        if not conversation:
            raise ValueError("image command requires conversation context")
        # Handle image command: //image <question> <image_path>
        question = command.argument or ""
        image_path = command.extra.get("path", "") if command.extra else ""
        
        if not image_path:
            raise ValueError("Image path is required. Format: //image <question> <image_path>")
        
        # Validate the image file
        try:
            validate_image_file(image_path)
        except Exception as e:
            raise ValueError(f"Image validation failed: {e}")
        
        # Get image metadata
        try:
            width, height = get_image_dimensions(image_path)
            file_size = Path(image_path).stat().st_size
            result = {
                "status": "image_command",
                "question": question,
                "image_path": image_path,
                "width": width,
                "height": height,
                "size_bytes": file_size
            }
        except Exception as e:
            raise ValueError(f"Failed to get image metadata: {e}")
    else:
        raise ValueError("Unsupported command.")
    return result


def process_command(client: TRTLLMClient, command: Command, text: str, conversation: Optional[Conversation] = None, cfg: Optional[Config] = None) -> Optional[dict]:
    """
    Process a command and return the result.
    
    Returns the command result dict if it's an image command (to be handled by caller),
    otherwise handles output and returns None.
    """
    try:
        result = handle_command(client, command, conversation, cfg)
    except (requests.RequestException, ValueError):
        try:
            client.control("POST", "/commands", json={"command": text, "outcome": "error"})
        except requests.RequestException as record_error:
            raise RuntimeError("Command failed and its history could not be recorded.") from record_error
        raise
    try:
        client.control("POST", "/commands", json={"command": text, "outcome": "success"})
    except requests.RequestException as error:
        raise RuntimeError("Command completed, but its history could not be recorded.") from error
    
    # Image command returns to caller for special handling
    if command.action == "image":
        return result
    
    # For pretty-print commands, show status message
    if command.action in ("pp_on", "pp_off", "history_images_on", "history_images_off"):
        print(result.get("status", "done").replace("_", " "))
    else:
        print(json.dumps(result, indent=2))
    
    return None


def banner(cfg):

    print()
    print("TRT-LLM Developer Test Harness")
    print()

    print(f"Model       : {cfg.model}")
    print(f"Temperature : {cfg.temperature}")
    print(f"Max Tokens  : {cfg.max_tokens}")
    print(f"Thinking    : {cfg.thinking}")
    print(f"Hist. images: {'resent' if cfg.keep_history_images else 'placeholder only'}")
    print(f"Pretty-Print: {'ON (Rich)' if cfg.use_rich else 'OFF (plain text)'}")
    print()

    print("Type 'quit' to exit.")
    print("Commands:")
    print("  //status                      - Show server status")
    print("  //template NAME               - Set user template")
    print("  //admin template NAME         - Set admin template")
    print("  //admin log-level LEVEL       - Set log level")
    print("  //tool_result CALL_ID RESULT  - Add tool result to conversation (for testing tool calls)")
    print("  //image <question> <path>     - Ask a question about an image")
    print("  //new-chat                    - Close this conversation and start a new one")
    print("  //history-images on|off       - Resend images from earlier turns (default: off, text placeholder)")
    print("  //pp on                       - Enable Rich formatting (pretty-print)")
    print("  //pp off                      - Disable Rich formatting (plain text)")
    print()


def sanitize_input(text: str) -> str:
    """
    Remove control characters and normalize whitespace in user input.
    
    Args:
        text: Raw user input string
        
    Returns:
        Cleaned input safe for LLM processing
    """
    # Remove control characters (categories Cc, Cf)
    text = "".join(
        c for c in text
        if unicodedata.category(c) not in ("Cc", "Cf")
    )
    
    # Normalize whitespace: collapse multiple spaces/tabs, preserve newlines
    lines = text.split("\n")
    lines = [" ".join(line.split()) for line in lines]
    text = "\n".join(lines)
    
    return text


def load_prompts_from_json(filepath: str) -> list:
    """
    Load prompts from a JSON file.
    
    Supports three formats:
    1. Simple array of strings: ["prompt1", "prompt2", ...]
    2. Array of objects with 'prompt' field: [{"prompt": "text"}, ...]
    3. Array with optional 'tools' field: [{"prompt": "text", "tools": [...]}, ...]
    
    Returns list of dicts with:
    - 'prompt': string (required)
    - 'tools': list of tool defs (optional)
    - Other metadata fields preserved
    
    Args:
        filepath: Path to JSON file
        
    Returns:
        List of dicts with 'prompt' and optional 'tools'
        
    Raises:
        FileNotFoundError: If file doesn't exist
        json.JSONDecodeError: If file is not valid JSON
        ValueError: If JSON format is not supported
    """
    path = Path(filepath)
    
    if not path.exists():
        raise FileNotFoundError(f"Prompt file not found: {filepath}")
    
    with open(path, "r") as f:
        data = json.load(f)
    
    # Handle array of strings - convert to dict format
    if isinstance(data, list) and len(data) > 0:
        if isinstance(data[0], str):
            return [{"prompt": item} for item in data]
        elif isinstance(data[0], dict) and "prompt" in data[0]:
            # Already in dict format, return as-is
            return data
    
    raise ValueError(
        "JSON must be either: "
        "1) Array of strings: [\"prompt1\", \"prompt2\"] "
        "2) Array of objects: [{\"prompt\": \"text\"}, ...] "
        "3) With tools: [{\"prompt\": \"text\", \"tools\": [...]}, ...]"
    )


def main(command_parser: Optional[CommandParser] = None):
    parser = argparse.ArgumentParser(
        description="TRT-LLM Developer Test Harness",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Interactive mode (keyboard input):
    python trtllm_client.py
    
  Test mode (read from JSON file):
    python trtllm_client.py --prompts test_prompts.json
    
JSON file format (simple array):
    ["What is 2+2?", "Solve x + 5 = 10", "What is AI?"]
    
JSON file format (with metadata):
    [
      {"prompt": "What is 2+2?"},
      {"prompt": "Solve x + 5 = 10"},
      {"prompt": "What is AI?"}
    ]

JSON file format (with tool calling):
    [
      {
        "prompt": "What is the weather?",
        "tools": [
          {
            "type": "function",
            "function": {
              "name": "get_weather",
              "description": "Get weather for a location",
              "parameters": {
                "type": "object",
                "properties": {
                  "location": {"type": "string"}
                },
                "required": ["location"]
              }
            }
          }
        ]
      }
    ]
        """
    )
    parser.add_argument(
        "--prompts",
        type=str,
        help="Path to JSON file containing test prompts"
    )
    args = parser.parse_args()

    cfg = Config()

    client = TRTLLMClient(cfg)

    conversation = Conversation(keep_history_images=cfg.keep_history_images)
    command_parser = command_parser or SlashCommandParser()

    banner(cfg)

    # Determine input source
    if args.prompts:
        try:
            prompts = load_prompts_from_json(args.prompts)
            print(f"Loaded {len(prompts)} prompts from {args.prompts}")
            print()
            input_source = iter(prompts)
            interactive = False
        except (FileNotFoundError, json.JSONDecodeError, ValueError) as ex:
            print(f"ERROR: Failed to load prompts: {ex}")
            return
    else:
        input_source = None
        interactive = True

    try:
        client.start_conversation()
    except requests.RequestException as ex:
        print(f"ERROR: Failed to create conversation: {ex}")
        return

    while True:

        # Get input from appropriate source
        current_tools = None
        if interactive:
            user_input = input("> ").strip()
        else:
            try:
                prompt_item = next(input_source)
                # Handle both string and dict formats
                if isinstance(prompt_item, str):
                    user_input = prompt_item.strip()
                    current_tools = None
                else:
                    user_input = prompt_item.get("prompt", "").strip()
                    current_tools = prompt_item.get("tools")
                print(f"> {user_input}")
                if current_tools:
                    print(f"[with {len(current_tools)} tool(s)]")
            except StopIteration:
                print()
                print("All prompts processed.")
                break

        user_input = sanitize_input(user_input)

        if not user_input:
            continue

        if interactive and user_input.lower() in ["quit", "exit"]:
            break

        if interactive:
            try:
                parsed = command_parser.parse(user_input)
                if isinstance(parsed, Command):
                    if parsed.action == "image":
                        # Handle image command specially
                        image_result = process_command(client, parsed, user_input, conversation, cfg)
                        if image_result:
                            # Display image metadata
                            print(f"Image: {image_result['image_path']}")
                            print(f"  Dimensions: {image_result['width']}x{image_result['height']}")
                            print(f"  Size: {image_result['size_bytes'] / 1024:.1f} KB")
                            if image_result['question']:
                                print(f"  Question: {image_result['question']}")
                            print()
                            
                            # Build multimodal message and add to conversation
                            conversation.add_user_image(
                                image_result['question'],
                                image_result['image_path']
                            )
                            
                            # Send multimodal message
                            try:
                                llm_response = client.chat(
                                    conversation.get_messages(),
                                    tools=None
                                )
                                conversation.add_assistant(llm_response)
                                
                                # Render response
                                dispatched = dispatch_response(llm_response)
                                use_rich_renderer = cfg.use_rich and RICH_AVAILABLE
                                render_disp = render_dispatched_response_rich if use_rich_renderer else render_dispatched_response
                                render_disp(dispatched)
                            except (requests.RequestException, ConnectionError, TimeoutError, ValueError, RuntimeError) as ex:
                                print()
                                print("ERROR")
                                print(ex)
                                print()
                        continue
                    else:
                        process_command(client, parsed, user_input, conversation, cfg)
                        continue
                if isinstance(parsed, LiteralInput):
                    user_input = parsed.text
            except (requests.RequestException, ValueError, RuntimeError) as ex:
                print(f"ERROR: {ex}")
                continue

        conversation.add_user(user_input)

        try:

            llm_response = client.chat(
                conversation.get_messages(),
                tools=current_tools
            )

            # Store response in conversation (handles both normal and tool_call responses)
            conversation.add_assistant(llm_response)

            # Dispatch response to appropriate handler
            dispatched = dispatch_response(llm_response)
            
            # Choose renderer based on config
            use_rich_renderer = cfg.use_rich and RICH_AVAILABLE
            show_tool_request = show_tool_call_request_rich if use_rich_renderer else show_tool_call_request
            show_tool_summary = show_tool_call_summary_rich if use_rich_renderer else show_tool_call_summary
            render_disp = render_dispatched_response_rich if use_rich_renderer else render_dispatched_response
            
            # Render based on response type
            if dispatched["type"] == "tool_call_request":
                # Show which tools were requested
                if interactive:
                    # Interactive mode: full display with thinking and tool details
                    show_tool_request(llm_response.tool_calls, llm_response.content)
                else:
                    # Batch mode: still show thinking and full tool details for reproducibility
                    show_tool_request(llm_response.tool_calls, llm_response.content)
            else:
                # Normal response, truncated, or unknown - use standard renderer
                render_disp(dispatched)

        except (requests.RequestException, ConnectionError, TimeoutError, ValueError, RuntimeError) as ex:

            print()
            print("ERROR")
            print(ex)
            print()
            
            # In non-interactive mode, continue to next prompt on error
            if not interactive:
                continue
            # In interactive mode, let user retry or quit


if __name__ == "__main__":

    main()
