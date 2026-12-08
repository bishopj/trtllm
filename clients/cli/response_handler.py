"""
response_handler.py

Structured handling of LLM responses with separation of concerns:
- Parsing: Extract finish_reason, tool_calls, content from API response
- Handling: Route to appropriate handler based on finish_reason
- Display: Render responses to user (delegated to renderer/display layer)

This module is designed to be reusable for both CLI and web clients.
"""

from typing import Dict, List, Optional, Any
from dataclasses import dataclass
import json


@dataclass
class ToolCall:
    """Represents a single tool call from the LLM."""
    id: str
    name: str
    arguments: Dict[str, Any]
    
    @classmethod
    def from_api_response(cls, tool_call_dict: Dict) -> "ToolCall":
        """Parse a tool_call from OpenAI API response."""
        return cls(
            id=tool_call_dict.get("id", ""),
            name=tool_call_dict["function"]["name"],
            arguments=json.loads(tool_call_dict["function"].get("arguments", "{}"))
        )
    
    def to_dict(self) -> Dict:
        """Convert to dict for storage in conversation."""
        return {
            "id": self.id,
            "type": "function",
            "function": {
                "name": self.name,
                "arguments": json.dumps(self.arguments)
            }
        }


@dataclass
class LLMResponse:
    """
    Structured representation of an LLM response.
    
    Attributes:
        content: The text content of the response
        finish_reason: "stop", "length", "tool_calls", etc.
        tool_calls: List of ToolCall objects if finish_reason="tool_calls"
        raw_response: Original response dict from API (for debugging)
    
    Design: This is kept simple and format-agnostic so it can be used by
    both CLI and web clients. The rendering/display layer is separate.
    """
    content: str
    finish_reason: str
    tool_calls: List[ToolCall]
    raw_response: Optional[Dict] = None
    
    @classmethod
    def from_api_response(cls, api_response: Dict) -> "LLMResponse":
        """
        Parse API response into structured LLMResponse.
        
        Handles OpenAI-compatible chat completion response format:
        {
            "choices": [{
                "message": {
                    "content": "...",
                    "tool_calls": [...]  // if present
                },
                "finish_reason": "stop|tool_calls|length"
            }]
        }
        """
        choice = api_response["choices"][0]
        message = choice["message"]
        
        content = message.get("content", "")
        finish_reason = choice.get("finish_reason", "unknown")
        
        # Parse tool_calls if present
        tool_calls = []
        api_tool_calls = message.get("tool_calls", [])
        for tc in api_tool_calls:
            tool_calls.append(ToolCall.from_api_response(tc))
        
        return cls(
            content=content,
            finish_reason=finish_reason,
            tool_calls=tool_calls,
            raw_response=api_response
        )
    
    def is_tool_call_response(self) -> bool:
        """Check if this response is requesting tool calls."""
        return self.finish_reason == "tool_calls"
    
    def is_complete_response(self) -> bool:
        """Check if this response is a final answer (not requesting tools)."""
        return self.finish_reason == "stop"
    
    def has_thinking(self) -> bool:
        """Check if content includes thinking blocks."""
        return "<think>" in self.content.lower() or "</think>" in self.content.lower()


class ResponseDispatcher:
    """
    Routes responses to appropriate handlers based on finish_reason.
    
    This allows different response types to be handled differently:
    - Tool call responses → show tool request, wait for user input
    - Normal responses → extract thinking, show answer
    - Truncated responses → show partial answer, indicate truncation
    
    Design pattern for extensibility:
    New finish_reason types can be added by registering handlers
    without modifying the CLI main loop.
    """
    
    def __init__(self):
        self.handlers: Dict[str, callable] = {
            "stop": self._handle_stop,
            "tool_calls": self._handle_tool_calls,
            "length": self._handle_length,
        }
    
    def register_handler(self, finish_reason: str, handler: callable):
        """Register a custom handler for a finish_reason type."""
        self.handlers[finish_reason] = handler
    
    def dispatch(self, response: LLMResponse) -> Dict[str, Any]:
        """
        Dispatch response to appropriate handler.
        
        Returns:
            Dict with:
            - 'type': 'answer', 'tool_call_request', 'truncated', etc.
            - 'data': Handler-specific data for display
            - 'raw_response': Original response object
            - 'finish_reason': Original finish_reason
        """
        handler = self.handlers.get(
            response.finish_reason,
            self._handle_unknown
        )
        
        return handler(response)
    
    @staticmethod
    def _handle_stop(response: LLMResponse) -> Dict[str, Any]:
        """Handle normal completion response."""
        return {
            "type": "answer",
            "content": response.content,
            "has_thinking": response.has_thinking(),
            "finish_reason": "stop",
            "raw_response": response.raw_response,
        }
    
    @staticmethod
    def _handle_tool_calls(response: LLMResponse) -> Dict[str, Any]:
        """Handle tool call request response."""
        return {
            "type": "tool_call_request",
            "content": response.content,
            "tool_calls": response.tool_calls,
            "finish_reason": "tool_calls",
            "raw_response": response.raw_response,
        }
    
    @staticmethod
    def _handle_length(response: LLMResponse) -> Dict[str, Any]:
        """Handle truncated response (hit max_tokens)."""
        return {
            "type": "truncated",
            "content": response.content,
            "finish_reason": "length",
            "raw_response": response.raw_response,
        }
    
    @staticmethod
    def _handle_unknown(response: LLMResponse) -> Dict[str, Any]:
        """Handle unknown finish_reason."""
        return {
            "type": "unknown",
            "content": response.content,
            "finish_reason": response.finish_reason,
            "raw_response": response.raw_response,
        }


# Singleton dispatcher instance
_dispatcher = ResponseDispatcher()


def parse_response(api_response: Dict) -> LLMResponse:
    """
    Parse OpenAI-compatible API response into structured format.
    
    Entry point for CLI and web clients.
    """
    return LLMResponse.from_api_response(api_response)


def dispatch_response(response: LLMResponse) -> Dict[str, Any]:
    """
    Route response to appropriate handler.
    
    Entry point for determining how to display/handle response.
    Returns structured dict describing the response type and data.
    """
    return _dispatcher.dispatch(response)


def register_handler(finish_reason: str, handler: callable):
    """Register custom handler for a finish_reason type."""
    _dispatcher.register_handler(finish_reason, handler)
