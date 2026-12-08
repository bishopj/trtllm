"""
rich_renderer.py

Enhanced rendering using Rich library for styled CLI output.

Provides markdown rendering, syntax highlighting, and better visual hierarchy
for responses, thinking blocks, and tool calls.

This module can be used instead of renderer.py for more visually appealing output.

Panels use top/bottom borders only (no side borders) to allow easy copying of text.
"""

from typing import Optional, Dict, Any
import re
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.box import Box
from rich.syntax import Syntax
from rich.text import Text
from renderer import extract_thinking


# Global console instance for consistent styling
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


def render_thinking_block(thinking: str):
    """
    Render thinking/reasoning block with styled panel (no side borders).
    
    Uses only top and bottom lines for readability and easy copying.
    
    Args:
        thinking: The thinking text to display
    """
    # Render as markdown for better formatting
    md = Markdown(thinking)
    panel = Panel(
        md,
        title="🤔 LLM THINKING",
        expand=False,
        border_style="blue",
        box=TopBottomBox()
    )
    console.print(panel)


def render_answer_block(answer: str):
    """
    Render answer/response block with styled panel (no side borders).
    
    Uses only top and bottom lines for readability and easy copying.
    
    Args:
        answer: The answer text to display
    """
    md = Markdown(answer)
    panel = Panel(
        md,
        title="💬 ANSWER",
        expand=False,
        border_style="green",
        box=TopBottomBox()
    )
    console.print(panel)


def render_response_rich(text: str):
    """
    Render a response with thinking extraction using Rich styling.
    
    Enhanced version of render_response() with:
    - Styled panels for each section
    - Markdown rendering for content
    - Better visual hierarchy
    - No side borders (only top/bottom for easy copying)
    
    Args:
        text: Full response text (may include thinking blocks)
    """
    thinking, answer = extract_thinking(text)
    
    console.print()
    
    if thinking:
        render_thinking_block(thinking)
        console.print()
    
    if answer:
        render_answer_block(answer)
    else:
        console.print("[yellow]No answer content[/yellow]")
    
    console.print()


def render_dispatched_response_rich(dispatched: Dict[str, Any]):
    """
    Render a dispatched response using Rich styling.
    
    Enhanced version of render_dispatched_response() with:
    - Styled panels and colors
    - Markdown formatting
    - Better layout
    
    Args:
        dispatched: Dict from ResponseDispatcher.dispatch()
    """
    response_type = dispatched.get("type", "unknown")
    
    if response_type == "answer":
        render_answer_response_rich(dispatched)
    elif response_type == "tool_call_request":
        # Note: Tool call rendering is handled by tool_display module
        # but we could enhance it with Rich if needed
        pass
    elif response_type == "truncated":
        render_truncated_response_rich(dispatched)
    else:
        render_unknown_response_rich(dispatched)


def render_answer_response_rich(dispatched: Dict[str, Any]):
    """
    Render a normal answer response with Rich styling.
    
    Args:
        dispatched: Dict from ResponseDispatcher with type='answer'
    """
    content = dispatched.get("content", "")
    has_thinking = dispatched.get("has_thinking", False)
    
    if has_thinking:
        thinking, answer = extract_thinking(content)
    else:
        thinking = None
        answer = content
    
    console.print()
    
    if thinking:
        render_thinking_block(thinking)
        console.print()
    
    if answer:
        render_answer_block(answer)
    else:
        console.print(Panel(
            "[yellow]No answer content[/yellow]",
            title="💬 ANSWER",
            border_style="yellow"
        ))
    
    console.print()


def render_truncated_response_rich(dispatched: Dict[str, Any]):
    """
    Render a truncated response with Rich styling.
    
    Args:
        dispatched: Dict from ResponseDispatcher with type='truncated'
    """
    content = dispatched.get("content", "")
    
    console.print()
    
    md = Markdown(content)
    panel = Panel(
        md,
        title="⚠️  ANSWER (TRUNCATED)",
        expand=False,
        border_style="yellow",
        box=TopBottomBox()
    )
    console.print(panel)
    
    console.print()
    console.print("[yellow]Note: Response was truncated due to max_tokens limit.[/yellow]")
    console.print("[yellow]Increase max_tokens in config to get the full response.[/yellow]")
    console.print()


def render_unknown_response_rich(dispatched: Dict[str, Any]):
    """
    Render response with unknown finish_reason using Rich styling.
    
    Args:
        dispatched: Dict from ResponseDispatcher with unknown type
    """
    content = dispatched.get("content", "")
    finish_reason = dispatched.get("finish_reason", "unknown")
    
    console.print()
    
    md = Markdown(content)
    panel = Panel(
        md,
        title=f"❓ RESPONSE (finish_reason: {finish_reason})",
        expand=False,
        border_style="cyan",
        box=TopBottomBox()
    )
    console.print(panel)
    console.print()


def render_thinking_block_with_response(thinking: str, response: str):
    """
    Render thinking block followed by response (e.g., for tool calls).
    
    Args:
        thinking: The thinking/reasoning text
        response: The response/reasoning text
    """
    console.print()
    
    if thinking:
        render_thinking_block(thinking)
        console.print()
    
    if response:
        md = Markdown(response)
        panel = Panel(
            md,
            title="📋 RESPONSE",
            expand=False,
            border_style="blue",
            box=TopBottomBox()
        )
        console.print(panel)
        console.print()


def render_section_header(title: str, style: str = "bold cyan"):
    """
    Render a styled section header.
    
    Args:
        title: Header text
        style: Rich style specification
    """
    console.print(Text(title, style=style))
    console.print(Text("=" * len(title), style=style))
    console.print()


def render_code_block(code: str, language: str = "python"):
    """
    Render a syntax-highlighted code block.
    
    Args:
        code: The code text
        language: Programming language for syntax highlighting
    """
    syntax = Syntax(code, language, theme="monokai", line_numbers=False)
    console.print(syntax)
    console.print()


def render_bullet_list(items: list[str], style: str = "white"):
    """
    Render a bullet list.
    
    Args:
        items: List of items to render
        style: Rich style for text
    """
    for item in items:
        console.print(f"  • {item}", style=style)
    console.print()
