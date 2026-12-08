"""
tool_display.py

Display utilities for tool call requests and results.

Separated from the general renderer to allow:
1. Reuse in web client (web server can format for HTTP/JSON)
2. Future integration of actual tool calling logic
3. Clear separation between response parsing and display

This module handles:
- Formatting tool call requests for display
- Formatting tool call results
- Guidance for user input (CLI-specific)
"""

import json
import re
from typing import List, Optional
from response_handler import ToolCall


def extract_thinking_from_content(content: Optional[str]) -> tuple[Optional[str], str]:
    """
    Extract thinking blocks from content.
    
    Returns:
        (thinking_text, remaining_content) tuple
    """
    if not content:
        return None, ""
    
    text = content.strip()
    
    # Match properly formed thinking blocks
    pattern = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
    match = pattern.search(text)
    
    if match:
        thinking = match.group(1).strip()
        remaining = pattern.sub("", text).strip()
        return thinking, remaining
    
    # Handle malformed blocks
    if "<think>" in text and "</think>" not in text:
        # Opening tag present but no closing tag (truncated)
        parts = text.split("<think>", 1)
        thinking = parts[1].strip()
        remaining = parts[0].strip()
        return thinking, remaining
    
    if "</think>" in text and "<think>" not in text:
        # Closing tag present but no opening tag (malformed start)
        parts = text.split("</think>", 1)
        thinking = parts[0].strip()
        remaining = parts[1].strip() if len(parts) > 1 else ""
        return thinking, remaining
    
    return None, text


def format_tool_call_request(tool_calls: List[ToolCall], content: Optional[str] = None) -> str:
    """
    Format tool call request for display to user.
    
    Shows:
    - Any reasoning the LLM provided (extracted from thinking blocks)
    - Which tools are being requested
    - What parameters are needed
    - How to provide results
    
    Args:
        tool_calls: List of ToolCall objects requested
        content: Optional content/reasoning from LLM
    
    Returns:
        Formatted string for display
    """
    output = []
    
    # Extract and show any LLM reasoning/thinking
    if content:
        thinking, remaining = extract_thinking_from_content(content)
        
        if thinking:
            output.append("=" * 70)
            output.append("LLM THINKING")
            output.append("=" * 70)
            output.append("")
            output.append(thinking)
            output.append("")
        
        # Also show any remaining content if it's not just the thinking
        if remaining and remaining.strip():
            output.append("=" * 70)
            output.append("LLM RESPONSE")
            output.append("=" * 70)
            output.append("")
            output.append(remaining)
            output.append("")
    
    # Show tool calls requested
    output.append("=" * 70)
    output.append("TOOL CALLS REQUESTED")
    output.append("=" * 70)
    output.append("")
    
    for i, tool_call in enumerate(tool_calls, 1):
        output.append(f"[{i}] {tool_call.name}")
        output.append(f"    Call ID: {tool_call.id}")
        output.append(f"    Arguments:")
        
        # Format arguments nicely
        args_json = json.dumps(tool_call.arguments, indent=6)
        for line in args_json.split("\n"):
            output.append(f"      {line}")
        output.append("")
    
    # Show what to do next
    output.append("=" * 70)
    output.append("NEXT STEPS")
    output.append("=" * 70)
    output.append("")
    
    if len(tool_calls) == 1:
        tc = tool_calls[0]
        output.append(f"To provide a result for {tc.name}({tc.id}):")
        output.append(f"  //tool_result {tc.id} <result>")
        output.append("")
        output.append("Example:")
        output.append(f"  //tool_result {tc.id} The result of calling the tool")
    else:
        output.append("To provide results for the requested tools:")
        for tc in tool_calls:
            output.append(f"  //tool_result {tc.id} <result>")
        output.append("")
        output.append("Or provide results in order:")
        output.append(f"  //tool_result {tool_calls[0].id} <result1>")
        output.append(f"  //tool_result {tool_calls[1].id} <result2>")
    
    output.append("")
    
    return "\n".join(output)


def format_tool_results_summary(tool_calls: List[ToolCall]) -> str:
    """
    Format summary of tool calls for inline display.
    
    Used in compact/inline mode (e.g., logging, batch mode).
    Shows tool name with key arguments for quick readability.
    
    Returns:
        Single line summary like: "Tools: get_weather(location=San Francisco), search(query=AI)"
    """
    tools_parts = []
    for tc in tool_calls:
        args_str = ", ".join(f"{k}={json.dumps(v)}" for k, v in tc.arguments.items())
        if args_str:
            tools_parts.append(f"{tc.name}({args_str})")
        else:
            tools_parts.append(tc.name)
    
    tools_str = ", ".join(tools_parts)
    return f"Tools: {tools_str}"


def show_tool_call_request(tool_calls: List[ToolCall], content: Optional[str] = None):
    """
    Display tool call request to user (CLI).
    
    Args:
        tool_calls: List of ToolCall objects
        content: Optional LLM reasoning/content
    """
    print()
    print(format_tool_call_request(tool_calls, content))


def get_tool_result_input(tool_id: str) -> str:
    """
    Prompt user for tool result input (CLI).
    
    Args:
        tool_id: The call_id of the tool we're getting result for
    
    Returns:
        User's input for the tool result
    """
    prompt = f"> //tool_result {tool_id} "
    user_input = input(prompt).strip()
    # Remove the tool_result prefix if user included it
    if user_input.startswith("//tool_result"):
        user_input = user_input.replace("//tool_result", "").strip()
        # Remove the tool_id if present
        if user_input.startswith(tool_id):
            user_input = user_input[len(tool_id):].strip()
    return user_input


def show_tool_call_summary(tool_calls: List[ToolCall]):
    """
    Display compact summary of tool calls (for batch/non-interactive mode).
    
    Args:
        tool_calls: List of ToolCall objects
    """
    summary = format_tool_results_summary(tool_calls)
    print(f"[{summary}]")
