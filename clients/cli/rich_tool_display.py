"""
rich_tool_display.py

Tool call display using Rich library for enhanced CLI formatting.

Provides styled panels, colors, and better visual hierarchy for:
- Tool call requests and reasoning
- Tool results
- Arguments and instructions

This module can be used instead of tool_display.py for more visually appealing output.

Panels use top/bottom borders only (no side borders) to allow easy copying of text.
"""

import json
import re
from typing import List, Optional
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.box import Box
from rich.table import Table
from rich.text import Text
from response_handler import ToolCall


# Global console instance
console = Console()


class TopBottomBox(Box):
    """Custom box style with only top and bottom lines for easy copying."""
    
    def __init__(self):
        # Format: 8 lines of 4 characters each (left, horiz, cross, right)
        # Line 0: top
        # Line 1: top-divider
        # Line 2: head row
        # Line 3: head divider
        # Line 4: mid row
        # Line 5: mid divider  
        # Line 6: foot row
        # Line 7: bottom
        super().__init__(
            "════\n"      # Line 0: top-left, top, top-divider, top-right
            "    \n"      # Line 1: (not used for top-only box)
            "    \n"      # Line 2: head row (no sides)
            "    \n"      # Line 3: (not used)
            "    \n"      # Line 4: mid row (no sides)
            "    \n"      # Line 5: (not used)
            "    \n"      # Line 6: foot row (no sides)
            "════"        # Line 7: bottom-left, bottom, bottom-divider, bottom-right
        )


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
        parts = text.split("<think>", 1)
        thinking = parts[1].strip()
        remaining = parts[0].strip()
        return thinking, remaining
    
    if "</think>" in text and "<think>" not in text:
        parts = text.split("</think>", 1)
        thinking = parts[0].strip()
        remaining = parts[1].strip() if len(parts) > 1 else ""
        return thinking, remaining
    
    return None, text


def format_tool_call_request_rich(tool_calls: List[ToolCall], content: Optional[str] = None) -> str:
    """
    Format tool call request for display using Rich-compatible output.
    
    Shows:
    - LLM thinking/reasoning in a panel
    - Which tools are being requested
    - Full arguments for each tool
    - Instructions for providing results
    
    Args:
        tool_calls: List of ToolCall objects requested
        content: Optional content/reasoning from LLM
    
    Returns:
        Formatted string (or rendered output via console.print)
    """
    # Extract thinking
    if content:
        thinking, remaining = extract_thinking_from_content(content)
        
        if thinking:
            md = Markdown(thinking)
            panel = Panel(
                md,
                title="🤔 LLM THINKING",
                expand=False,
                border_style="blue",
                box=TopBottomBox()
            )
            console.print(panel)
        
        if remaining and remaining.strip():
            md = Markdown(remaining)
            panel = Panel(
                md,
                title="📋 LLM RESPONSE",
                expand=False,
                border_style="blue",
                box=TopBottomBox()
            )
            console.print(panel)
    
    # Show tool calls requested
    console.print()
    console.print(Text("🔧 TOOL CALLS REQUESTED", style="bold yellow"))
    console.print(Text("=" * 40, style="yellow"))
    console.print()
    
    for i, tool_call in enumerate(tool_calls, 1):
        # Create a table for each tool call
        table = Table(show_header=False, box=None, padding=(0, 1))
        
        # Tool name and index
        name_text = Text(f"[{i}] {tool_call.name}", style="bold cyan")
        table.add_row(name_text)
        
        # Call ID
        table.add_row(Text(f"Call ID: {tool_call.id}", style="dim white"))
        
        # Arguments as formatted JSON
        args_json = json.dumps(tool_call.arguments, indent=2)
        args_text = Text("Arguments:", style="white")
        table.add_row(args_text)
        
        for line in args_json.split("\n"):
            table.add_row(Text(f"  {line}", style="green"))
        
        console.print(table)
        console.print()
    
    # Show what to do next
    console.print(Text("📝 NEXT STEPS", style="bold cyan"))
    console.print(Text("=" * 40, style="cyan"))
    console.print()
    
    if len(tool_calls) == 1:
        tc = tool_calls[0]
        instructions = [
            f"To provide a result for [bold]{tc.name}[/bold]([cyan]{tc.id}[/cyan]):",
            f"[green]//tool_result {tc.id} <result>[/green]",
            "",
            "Example:",
            f"[green]//tool_result {tc.id} The result of calling the tool[/green]"
        ]
    else:
        instructions = ["To provide results for the requested tools:"]
        for tc in tool_calls:
            instructions.append(f"[green]//tool_result {tc.id} <result>[/green]")
        instructions.extend([
            "",
            "Or provide results in order:",
            f"[green]//tool_result {tool_calls[0].id} <result1>[/green]",
            f"[green]//tool_result {tool_calls[1].id} <result2>[/green]"
        ])
    
    for line in instructions:
        if line:
            console.print(line)
        else:
            console.print()
    
    console.print()


def show_tool_call_request_rich(tool_calls: List[ToolCall], content: Optional[str] = None):
    """
    Display tool call request to user using Rich formatting.
    
    Args:
        tool_calls: List of ToolCall objects
        content: Optional LLM reasoning/content
    """
    console.print()
    format_tool_call_request_rich(tool_calls, content)


def format_tool_results_summary(tool_calls: List[ToolCall]) -> str:
    """
    Format summary of tool calls for inline display (batch mode).
    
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


def show_tool_call_summary(tool_calls: List[ToolCall]):
    """
    Display compact summary of tool calls for batch/non-interactive mode.
    
    Args:
        tool_calls: List of ToolCall objects
    """
    summary = format_tool_results_summary(tool_calls)
    console.print(f"[yellow][{summary}][/yellow]")
