"""
conversation.py

Conversation state management.
"""

import re


def repair_thinking_block(text):
    """
    Repair malformed thinking blocks by inserting missing tags.
    
    Ensures:
    - Both opening and closing <think> tags are present and balanced
    - Orphaned tags are paired appropriately
    - No stray tags remain outside the thinking block
    - Content is safe for re-feeding to the LLM
    """
    if not text:
        return text
    
    open_count = len(re.findall(r"<think>", text, re.IGNORECASE))
    close_count = len(re.findall(r"</think>", text, re.IGNORECASE))
    
    # If already balanced, just clean up and return
    if open_count > 0 and open_count == close_count:
        return text
    
    # If more opening tags than closing: add closing tags at the end
    if open_count > close_count:
        missing = open_count - close_count
        text = text.rstrip() + "\n</think>" * missing
        return text
    
    # If more closing tags than opening: add opening tags at the start
    if close_count > open_count:
        missing = close_count - open_count
        text = "<think>\n" * missing + text
        return text
    
    # If no opening or closing tags, return as-is
    return text


class Conversation:

    def __init__(self, system_prompt=None):

        self.system_prompt = system_prompt

        self.messages = []

        if system_prompt:
            self.messages.append(
                {
                    "role": "system",
                    "content": system_prompt
                }
            )

    def add_user(self, text):

        self.messages.append(
            {
                "role": "user",
                "content": text
            }
        )

    def sanitise_assistant_reply(self, text):

        text = text.strip()

        while True:

            old = text

            for prefix in [
                "Assistant:",
                "User:",
                "System:"
            ]:

                if text.startswith(prefix):

                    text = text[len(prefix):].lstrip()

            if text == old:
                break

        return text

    def add_assistant(self, text):
        """
        Add assistant response, repairing and removing thinking blocks and other extraneous content.
        
        Process:
        1. Repair any malformed thinking blocks (ensure balanced tags)
        2. Extract thinking blocks and store separately
        3. Remove any assistant labels from the start of the content
        4. Remove any leading quotation marks and newlines from the content
        5. Store answer portion as content, thinking as thinking field
        6. If no content remains, store a placeholder "[No answer content]"
        
        The thinking field is stored for debugging but excluded from
        messages sent back to the LLM.
        """
        # First repair to ensure complete tags
        repaired_text = repair_thinking_block(text)
        
        # Extract and remove all thinking blocks from the repaired text
        pattern = re.compile(r"<think>(.*?)</think>", re.DOTALL | re.IGNORECASE)
        
        # Find all thinking blocks
        thinking_matches = pattern.findall(repaired_text)
        thinking_content = "\n---\n".join(match.strip() for match in thinking_matches if match.strip())
        
        # Remove all thinking blocks from the content
        clean_content = pattern.sub("", repaired_text).strip()

        # Remove assistant label if present at the start of the content
        clean_content = self.sanitise_assistant_reply(clean_content)

        # Remove any leading quotation marks and newlines from the content
        clean_content = re.sub(
            r'^\s*"\s*\n+',
            '',
            clean_content
        )

        self.messages.append(
                {
                "role": "assistant",
                "content": clean_content if clean_content else "[No answer content]",
                "thinking": thinking_content if thinking_content else None
            }
        )

    def clear(self):

        self.messages = []

        if self.system_prompt:
            self.messages.append(
                {
                    "role": "system",
                    "content": self.system_prompt
                }
            )

    def get_messages(self):

        return self.messages

    def add_tool_result(self, tool_call_id, result_content):
        """
        Add a tool result message to the conversation.
        
        Args:
            tool_call_id: The ID of the tool call this result responds to
            result_content: The result/output from the tool execution
        """
        self.messages.append(
            {
                "role": "tool",
                "tool_call_id": tool_call_id,
                "content": result_content
            }
        )

