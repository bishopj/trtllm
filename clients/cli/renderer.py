"""
renderer.py

Response rendering and thinking extraction.

This module handles rendering of responses after they've been parsed
and dispatched by response_handler. It focuses on display formatting
while response_handler handles routing/categorization.
"""

import re
from typing import Optional, Dict, Any, List


def clean_response(text):
    """
    Remove common assistant prefixes emitted by some models.
    """

    text = text.strip()

    prefixes = [
        "Assistant:",
        "assistant:",
        "ASSISTANT:"
    ]

    changed = True

    while changed:

        changed = False

        for prefix in prefixes:

            if text.startswith(prefix):

                text = text[len(prefix):].lstrip()

                changed = True

    return text


def extract_thinking(text):
    """
    Extract <think>...</think> blocks, handling malformed cases.
    
    Handles:
    - Properly formed blocks: <think>text</think>
    - Missing closing tag: <think>text (truncated)
    - Missing opening tag: text</think>
    - Orphaned closing tag: </think> (treated as end of thinking block)
    
    Returns:
        (thinking_text, answer_text) where thinking_text is None if no thinking found
    """

    text = clean_response(text)

    pattern = re.compile(
        r"<think>(.*?)</think>",
        re.DOTALL | re.IGNORECASE
    )

    match = pattern.search(text)

    if match:
        # Properly formed block found
        thinking = match.group(1).strip()
        answer = pattern.sub("", text).strip()
        return thinking, answer

    # Handle malformed blocks
    cleaned = text.strip()
    
    # Case 1: Opening tag present but no closing tag (truncated before end)
    if "<think>" in cleaned and "</think>" not in cleaned:
        thinking = cleaned.split("<think>", 1)[1].strip()
        answer = cleaned.split("<think>", 1)[0].strip()
        return thinking, answer

    # Case 2: Closing tag present but no opening tag (malformed start)
    # This includes orphaned closing tags
    if "</think>" in cleaned and "<think>" not in cleaned:
        parts = cleaned.split("</think>", 1)
        thinking = parts[0].strip()
        answer = parts[1].strip() if len(parts) > 1 else ""
        return thinking, answer

    # No thinking tags found
    return None, cleaned


def render_response(text):

    thinking, answer = extract_thinking(text)

    print()

    if thinking:

        print("=" * 70)
        print("THINKING")
        print("=" * 70)
        print()
        print(thinking)
        print()

    print("=" * 70)
    print("ANSWER")
    print("=" * 70)
    print()
    print(answer)
    print()


def render_dispatched_response(dispatched: Dict[str, Any]):
    """
    Render a response after it's been dispatched by ResponseDispatcher.
    
    The dispatched dict contains:
    - 'type': 'answer', 'tool_call_request', 'truncated', etc.
    - 'content': The text content
    - 'finish_reason': Original finish_reason from API
    - Other type-specific fields
    
    Routes to appropriate rendering function based on type.
    
    Args:
        dispatched: Dict from ResponseDispatcher.dispatch()
    """
    response_type = dispatched.get("type", "unknown")
    
    if response_type == "answer":
        render_answer_response(dispatched)
    elif response_type == "tool_call_request":
        # Note: Tool call rendering is delegated to tool_display module
        # This just handles the content portion
        content = dispatched.get("content", "")
        if content:
            # Show any reasoning the LLM included
            thinking, answer = extract_thinking(content)
            if thinking:
                print()
                print("=" * 70)
                print("LLM REASONING")
                print("=" * 70)
                print()
                print(thinking)
                print()
    elif response_type == "truncated":
        render_truncated_response(dispatched)
    else:
        render_unknown_response(dispatched)


def render_answer_response(dispatched: Dict[str, Any]):
    """Render a normal answer response."""
    content = dispatched.get("content", "")
    has_thinking = dispatched.get("has_thinking", False)
    
    if has_thinking:
        thinking, answer = extract_thinking(content)
    else:
        thinking = None
        answer = content
    
    print()
    
    if thinking:
        print("=" * 70)
        print("THINKING")
        print("=" * 70)
        print()
        print(thinking)
        print()
    
    print("=" * 70)
    print("ANSWER")
    print("=" * 70)
    print()
    print(answer)
    print()


def render_truncated_response(dispatched: Dict[str, Any]):
    """Render a truncated response (hit max_tokens)."""
    content = dispatched.get("content", "")
    
    print()
    print("=" * 70)
    print("ANSWER (TRUNCATED - max tokens reached)")
    print("=" * 70)
    print()
    print(content)
    print()
    print("Note: Response was truncated. Increase max_tokens to get full response.")
    print()


def render_unknown_response(dispatched: Dict[str, Any]):
    """Render response with unknown finish_reason."""
    content = dispatched.get("content", "")
    finish_reason = dispatched.get("finish_reason", "unknown")
    
    print()
    print("=" * 70)
    print(f"RESPONSE (finish_reason: {finish_reason})")
    print("=" * 70)
    print()
    print(content)
    print()
