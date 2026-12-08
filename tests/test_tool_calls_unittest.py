"""
Unit tests for Phase 2: Tool Calls support

Tests tool parameter support, tool call parsing, and response assembly.
"""

import json
import pytest
from pydantic import ValidationError

from server.openai_server import (
    ChatCompletionRequest,
    Message,
    ToolDefinition,
    ToolCall,
    parse_tool_calls,
    extract_content_without_tool_calls,
)


# ============================================================================
# Tool Definition Tests
# ============================================================================

class TestToolDefinition:
    """Test tool definition validation."""

    def test_valid_function_tool(self):
        """Valid function tool should parse correctly."""
        tool = ToolDefinition(
            type="function",
            function={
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
        )
        assert tool.type == "function"
        assert tool.function["name"] == "get_weather"

    def test_tool_with_complex_parameters(self):
        """Tool with complex nested parameters should work."""
        tool = ToolDefinition(
            type="function",
            function={
                "name": "search",
                "description": "Search for information",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "query": {"type": "string"},
                        "filters": {
                            "type": "object",
                            "properties": {
                                "language": {"type": "string"},
                                "date_range": {
                                    "type": "object",
                                    "properties": {
                                        "start": {"type": "string"},
                                        "end": {"type": "string"}
                                    }
                                }
                            }
                        }
                    }
                }
            }
        )
        assert tool.function["name"] == "search"
        assert "filters" in tool.function["parameters"]["properties"]


# ============================================================================
# Tool Parameter Validation Tests
# ============================================================================

class TestToolParameterValidation:
    """Test ChatCompletionRequest tool parameter validation."""

    def test_request_with_no_tools(self):
        """Request without tools should work."""
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")]
        )
        assert req.tools is None
        assert req.tool_choice is None

    def test_request_with_single_tool(self):
        """Request with single tool should parse correctly."""
        tool = ToolDefinition(
            type="function",
            function={"name": "get_weather"}
        )
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")],
            tools=[tool]
        )
        assert len(req.tools) == 1
        assert req.tools[0].function["name"] == "get_weather"

    def test_request_with_multiple_tools(self):
        """Request with multiple tools should work."""
        tools = [
            ToolDefinition(type="function", function={"name": "get_weather"}),
            ToolDefinition(type="function", function={"name": "search"}),
        ]
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")],
            tools=tools
        )
        assert len(req.tools) == 2

    def test_tool_choice_auto(self):
        """tool_choice='auto' should be valid."""
        tool = ToolDefinition(
            type="function",
            function={"name": "get_weather"}
        )
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")],
            tools=[tool],
            tool_choice="auto"
        )
        assert req.tool_choice == "auto"

    def test_tool_choice_none(self):
        """tool_choice='none' should be valid."""
        tool = ToolDefinition(
            type="function",
            function={"name": "get_weather"}
        )
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")],
            tools=[tool],
            tool_choice="none"
        )
        assert req.tool_choice == "none"

    def test_tool_choice_specific_function(self):
        """tool_choice can specify a function name."""
        tools = [
            ToolDefinition(type="function", function={"name": "get_weather"}),
            ToolDefinition(type="function", function={"name": "search"}),
        ]
        req = ChatCompletionRequest(
            messages=[Message(role="user", content="Hello")],
            tools=tools,
            tool_choice="get_weather"
        )
        assert req.tool_choice == "get_weather"

    def test_tool_choice_invalid_function_name(self):
        """tool_choice with non-existent function name should fail."""
        tools = [
            ToolDefinition(type="function", function={"name": "get_weather"}),
        ]
        with pytest.raises(ValidationError) as exc_info:
            ChatCompletionRequest(
                messages=[Message(role="user", content="Hello")],
                tools=tools,
                tool_choice="nonexistent_function"
            )
        assert "does not match any tool name" in str(exc_info.value)


# ============================================================================
# Tool Call Parsing Tests
# ============================================================================

class TestParseToolCalls:
    """Test tool call extraction from response text."""

    def test_parse_single_tool_call(self):
        """Parse a single tool call correctly."""
        response = """
I'll check the weather for you.
<tool_call>
<function=get_weather>
<parameter=location>San Francisco</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        assert tool_calls[0].id == "call_0"
        assert tool_calls[0].function["name"] == "get_weather"
        args = json.loads(tool_calls[0].function["arguments"])
        assert args["location"] == "San Francisco"

    def test_parse_tool_call_with_multiple_parameters(self):
        """Parse tool call with multiple parameters."""
        response = """
<tool_call>
<function=search>
<parameter=query>weather forecast</parameter>
<parameter=language>en</parameter>
<parameter=max_results>10</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert args["query"] == "weather forecast"
        assert args["language"] == "en"
        assert args["max_results"] == "10"

    def test_parse_multiple_tool_calls(self):
        """Parse multiple tool calls in one response."""
        response = """
I'll help you with that.
<tool_call>
<function=get_weather>
<parameter=location>San Francisco</parameter>
</function>
</tool_call>
Now let me search for more info.
<tool_call>
<function=search>
<parameter=query>weather forecast</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 2
        assert tool_calls[0].function["name"] == "get_weather"
        assert tool_calls[1].function["name"] == "search"
        assert tool_calls[0].id == "call_0"
        assert tool_calls[1].id == "call_1"

    def test_parse_no_tool_calls(self):
        """Response without tool calls should return empty list."""
        response = "I'll help you with that. Here's the information..."
        tool_calls = parse_tool_calls(response)
        assert tool_calls == []

    def test_parse_tool_call_with_json_parameters(self):
        """Parse tool call with JSON in parameters."""
        response = """
<tool_call>
<function=analyze>
<parameter=data>{"key": "value", "nested": {"item": 123}}</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        # Parameter value is stored as string
        assert args["data"] == '{"key": "value", "nested": {"item": 123}}'

    def test_parse_tool_call_with_multiline_parameters(self):
        """Parse tool call with multiline parameter values."""
        response = """
<tool_call>
<function=process_text>
<parameter=content>This is a long text
that spans multiple
lines in the response</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert "long text" in args["content"]
        assert "multiple" in args["content"]

    def test_parse_tool_call_with_no_parameters(self):
        """Parse tool call with no parameters."""
        response = """
<tool_call>
<function=get_time>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert args == {}

    def test_parse_tool_call_with_whitespace(self):
        """Parse tool call with extra whitespace."""
        response = """
<tool_call>

<function=get_weather>

<parameter=location>  San Francisco  </parameter>

</function>

</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        # Whitespace should be trimmed
        assert args["location"] == "San Francisco"

    def test_parse_mixed_content_with_tool_calls(self):
        """Parse tool calls among regular content."""
        response = """
I need to get some information for you.

First, let me check the weather:
<tool_call>
<function=get_weather>
<parameter=location>New York</parameter>
</function>
</tool_call>

And also search for related information:
<tool_call>
<function=search>
<parameter=query>climate data</parameter>
</function>
</tool_call>

I'll compile the results for you.
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 2


# ============================================================================
# Content Extraction Tests
# ============================================================================

class TestExtractContentWithoutToolCalls:
    """Test extraction of content excluding tool call blocks."""

    def test_extract_content_with_tool_calls(self):
        """Extract content, removing tool call blocks."""
        response = """I'll check the weather for you.
<tool_call>
<function=get_weather>
<parameter=location>San Francisco</parameter>
</function>
</tool_call>
Let me get that information."""
        content = extract_content_without_tool_calls(response)
        assert "I'll check the weather" in content
        assert "Let me get that information" in content
        assert "<tool_call>" not in content
        assert "</tool_call>" not in content

    def test_extract_content_no_tool_calls(self):
        """Content without tool calls should be unchanged."""
        response = "I'll help you with that. Here's the information..."
        content = extract_content_without_tool_calls(response)
        assert content == response

    def test_extract_content_only_tool_calls(self):
        """Response with only tool calls should return empty/None."""
        response = """<tool_call>
<function=get_weather>
<parameter=location>SF</parameter>
</function>
</tool_call>"""
        content = extract_content_without_tool_calls(response)
        assert not content or content == ""

    def test_extract_multiple_tool_calls(self):
        """Extract content with multiple tool calls removed."""
        response = """I need to check two things.
<tool_call>
<function=get_weather>
<parameter=location>SF</parameter>
</function>
</tool_call>

And also:
<tool_call>
<function=search>
<parameter=query>weather</parameter>
</function>
</tool_call>

I'll compile the results."""
        content = extract_content_without_tool_calls(response)
        assert "need to check" in content
        assert "I'll compile" in content
        assert "And also:" in content
        assert "<tool_call>" not in content
        assert "<function=" not in content

    def test_extract_preserves_other_xml_like_content(self):
        """Other content that looks like XML should be preserved."""
        response = """I found this in <tag>XML content</tag>.
<tool_call>
<function=process>
<parameter=data>value</parameter>
</function>
</tool_call>
Let me continue."""
        content = extract_content_without_tool_calls(response)
        assert "<tag>" in content
        assert "XML content" in content
        assert "<tool_call>" not in content


# ============================================================================
# Integration Tests
# ============================================================================

class TestToolCallIntegration:
    """Integration tests for complete tool call workflow."""

    def test_response_with_tool_calls_and_content(self):
        """Response can have both content and tool calls."""
        response = """I'll check the weather for you.
<tool_call>
<function=get_weather>
<parameter=location>San Francisco</parameter>
</function>
</tool_call>"""
        tool_calls = parse_tool_calls(response)
        content = extract_content_without_tool_calls(response)
        
        assert len(tool_calls) == 1
        assert tool_calls[0].function["name"] == "get_weather"
        assert "check the weather" in content
        assert "<tool_call>" not in content

    def test_tool_call_id_generation(self):
        """Tool call IDs should be sequentially numbered."""
        response = """
<tool_call>
<function=func1>
</function>
</tool_call>
<tool_call>
<function=func2>
</function>
</tool_call>
<tool_call>
<function=func3>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 3
        assert tool_calls[0].id == "call_0"
        assert tool_calls[1].id == "call_1"
        assert tool_calls[2].id == "call_2"

    def test_tool_call_format(self):
        """Tool call should have correct OpenAI format."""
        response = """
<tool_call>
<function=get_weather>
<parameter=location>SF</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        tc = tool_calls[0]
        
        # Check structure
        assert hasattr(tc, "id")
        assert hasattr(tc, "type")
        assert hasattr(tc, "function")
        
        # Check values
        assert tc.type == "function"
        assert tc.function["name"] == "get_weather"
        assert "location" in json.loads(tc.function["arguments"])


# ============================================================================
# Edge Cases
# ============================================================================

class TestEdgeCases:
    """Test edge cases and error handling."""

    def test_malformed_tool_call_missing_function(self):
        """Malformed tool call without function tag should be skipped."""
        response = """
<tool_call>
<parameter=location>SF</parameter>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        # Malformed call without function should not be included
        assert len(tool_calls) == 0

    def test_empty_response(self):
        """Empty response should not cause errors."""
        tool_calls = parse_tool_calls("")
        assert tool_calls == []
        
        content = extract_content_without_tool_calls("")
        assert not content or content == ""

    def test_tool_call_with_special_characters(self):
        """Tool call with special characters in parameters."""
        response = """
<tool_call>
<function=process>
<parameter=data>{"text": "Hello & goodbye", "symbol": "€"}</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1

    def test_nested_angle_brackets_in_parameters(self):
        """Parameters with angle brackets (but not tool_call markers)."""
        response = """
<tool_call>
<function=process>
<parameter=html>&lt;tag&gt;content&lt;/tag&gt;</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert "&lt;tag&gt;" in args["html"]

    def test_very_long_parameter_value(self):
        """Tool call with very long parameter value."""
        long_text = "x" * 10000
        response = f"""
<tool_call>
<function=process>
<parameter=data>{long_text}</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert len(args["data"]) == 10000

    def test_unicode_in_parameters(self):
        """Tool call with unicode characters."""
        response = """
<tool_call>
<function=translate>
<parameter=text>こんにちは 🌟</parameter>
</function>
</tool_call>
"""
        tool_calls = parse_tool_calls(response)
        assert len(tool_calls) == 1
        args = json.loads(tool_calls[0].function["arguments"])
        assert "こんにちは" in args["text"]
        assert "🌟" in args["text"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
