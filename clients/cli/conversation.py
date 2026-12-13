"""
conversation.py

Conversation state management.
"""

import re

from history_images import compact_history_images, make_image_block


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

    def __init__(self, system_prompt=None, keep_history_images=False):

        self.system_prompt = system_prompt
        self.keep_history_images = keep_history_images

        self.messages = []

        if system_prompt:
            self.messages.append(
                {
                    "role": "system",
                    "content": system_prompt
                }
            )

    def compact_images(self):
        """Convert images in past turns to their stored form."""
        compact_history_images(self.messages, self.keep_history_images)

    def add_user_image(self, text, image_path):
        """Add a user turn with an image; earlier images are compacted first."""
        self.add_user_images(text, [image_path])

    def add_user_images(self, text, image_paths):
        """Add one user turn with multiple images."""
        images = [make_image_block(path) for path in image_paths]
        self.compact_images()
        self.messages.append(
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": text},
                    *images,
                ]
            }
        )

    def add_user(self, text):

        self.compact_images()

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

    def add_assistant(self, llm_response):
        """
        Add assistant response from LLMResponse object.
        
        Handles both normal responses and tool call requests.
        
        Process:
        1. If finish_reason="tool_calls": store tool_calls, don't store thinking
        2. If finish_reason="stop": repair and remove thinking blocks, store answer
        3. Extract thinking blocks and store separately for debugging
        4. Store any tool_calls for multi-turn workflows
        
        Args:
            llm_response: LLMResponse object from client.chat()
        """
        from response_handler import LLMResponse
        
        # Handle tool call requests (don't process thinking here)
        if llm_response.finish_reason == "tool_calls":
            # For tool calls, we store the tool_calls but don't store the content
            # (which typically contains reasoning or is empty)
            self.messages.append(
                {
                    "role": "assistant",
                    "content": llm_response.content if llm_response.content else "[Tool call requested]",
                    "tool_calls": [tc.to_dict() for tc in llm_response.tool_calls],
                    "finish_reason": "tool_calls",
                    "thinking": None
                }
            )
            return
        
        # Handle normal responses (finish_reason="stop" or others)
        text = llm_response.content
        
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

        message = {
            "role": "assistant",
            "content": clean_content if clean_content else "[No answer content]",
            "thinking": thinking_content if thinking_content else None
        }
        
        # Add tool_calls if present (for multi-turn tool workflows)
        if llm_response.tool_calls:
            message["tool_calls"] = [tc.to_dict() for tc in llm_response.tool_calls]

        self.messages.append(message)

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

