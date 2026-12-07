"""
renderer.py

Response rendering and thinking extraction.
"""

import re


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
