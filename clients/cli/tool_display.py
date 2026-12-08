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
from typing import List, Optional
from response_handler import ToolCall


def format_tool_call_request(tool_calls: List[ToolCall], content: Optional[str] = None) -> str:
    """
    Format tool call request for display to user.
    
    Shows:
    - Any reasoning the LLM provided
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
    
    # Show any LLM reasoning if present
    if content and content.strip():
        content_clean = content.strip()
        # Remove thinking tags that might be in content
        if "<think>" in content_clean.lower():
            # Extract just the reasoning, not the thinking blocks
            import re
            thinking_pattern = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
            # Remove thinking blocks
            content_clean = thinking_pattern.sub("", content_clean).strip()
        
        if content_clean:
            output.append("=" * 70)
            output.append("LLM REASONING")
            output.append("=" * 70)
            output.append("")
            output.append(content_clean)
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
    
    Returns:
        Single line summary like: "Tools: get_weather(call_0), search(call_1)"
    """
    tools_str = ", ".join(
        f"{tc.name}({tc.id})" 
        for tc in tool_calls
    )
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
