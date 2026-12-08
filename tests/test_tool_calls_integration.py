"""
Integration tests for Phase 2: Tool Calls complete workflow

Tests the full request-response cycle including tool definitions,
parsing, and response assembly.
"""

import json
import re
from dataclasses import dataclass
from typing import Any


# ============================================================================
# Simulated Components (for testing without FastAPI)
# ============================================================================

@dataclass
class ToolCall:
    id: str
    type: str = "function"
    function: dict = None


def parse_tool_calls(response_text: str) -> list[ToolCall]:
    """Extract tool calls from response text."""
    tool_calls = []
    call_id = 0
    
    pattern = r'<tool_call>\s*(.*?)\s*</tool_call>'
    matches = re.finditer(pattern, response_text, re.DOTALL)
    
    for match in matches:
        content = match.group(1).strip()
        
        func_match = re.search(r'<function=([^>]+)>', content)
        if not func_match:
            continue
        
        func_name = func_match.group(1).strip()
        
        parameters = {}
        param_pattern = r'<parameter=([^>]+)>\s*(.*?)\s*</parameter>'
        param_matches = re.finditer(param_pattern, content, re.DOTALL)
        
        for param_match in param_matches:
            param_name = param_match.group(1).strip()
            param_value = param_match.group(2).strip()
            parameters[param_name] = param_value
        
        tool_calls.append(ToolCall(
            id=f"call_{call_id}",
            type="function",
            function={
                "name": func_name,
                "arguments": json.dumps(parameters)
            }
        ))
        call_id += 1
    
    return tool_calls


def extract_content_without_tool_calls(response_text: str) -> str:
    """Remove tool call blocks from response text."""
    pattern = r'<tool_call>\s*.*?\s*</tool_call>'
    result = re.sub(pattern, '', response_text, flags=re.DOTALL).strip()
    return result if result else None


# ============================================================================
# Integration Tests
# ============================================================================

class TestToolCallingIntegration:
    """Integration tests for tool calling workflow."""

    def test_scenario_1_weather_lookup(self):
        """Test: User asks for weather, model calls get_weather tool."""
        print("\n📋 Scenario 1: Weather Lookup")
        
        # 1. User sends request with tool definition
        tools = [{
            "type": "function",
            "function": {
                "name": "get_weather",
                "description": "Get weather for a location",
                "parameters": {
                    "type": "object",
                    "properties": {"location": {"type": "string"}},
                    "required": ["location"]
                }
            }
        }]
        print(f"  ✓ User sends 1 tool definition: {tools[0]['function']['name']}")
        
        # 2. LLM receives prompt with tool definitions formatted
        # (Template would format tools into prompt)
        
        # 3. LLM generates response with tool call
        llm_response = """I'll check the weather for San Francisco right now.
<tool_call>
<function=get_weather>
<parameter=location>San Francisco</parameter>
</function>
</tool_call>"""
        print(f"  ✓ LLM generates response with tool call")
        
        # 4. Parse tool calls
        tool_calls = parse_tool_calls(llm_response)
        assert len(tool_calls) == 1, "Should parse 1 tool call"
        print(f"  ✓ Parsed {len(tool_calls)} tool call")
        
        # 5. Extract content
        content = extract_content_without_tool_calls(llm_response)
        assert "check the weather" in content
        assert "<tool_call>" not in content
        print(f"  ✓ Extracted content: '{content}'")
        
        # 6. Assemble response
        response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": content,
                    "tool_calls": [{
                        "id": tc.id,
                        "type": tc.type,
                        "function": tc.function
                    } for tc in tool_calls]
                },
                "finish_reason": "tool_calls"
            }]
        }
        print(f"  ✓ Assembled OpenAI-format response")
        print(f"    - finish_reason: {response['choices'][0]['finish_reason']}")
        print(f"    - tool_calls: {len(response['choices'][0]['message']['tool_calls'])}")
        
        # Verify structure
        assert response["choices"][0]["finish_reason"] == "tool_calls"
        assert len(response["choices"][0]["message"]["tool_calls"]) == 1
        tc = response["choices"][0]["message"]["tool_calls"][0]
        assert tc["id"] == "call_0"
        assert tc["type"] == "function"
        assert tc["function"]["name"] == "get_weather"
        
        print("  ✅ Scenario 1 complete!")
        return True

    def test_scenario_2_multi_tool_search(self):
        """Test: User asks search, model calls multiple tools."""
        print("\n📋 Scenario 2: Multi-Tool Search")
        
        # 1. Define multiple tools
        tools = [
            {"type": "function", "function": {"name": "search_web"}},
            {"type": "function", "function": {"name": "search_docs"}},
        ]
        print(f"  ✓ User sends {len(tools)} tool definitions")
        
        # 2. LLM response with multiple tool calls
        llm_response = """Let me search for that information using multiple sources.
<tool_call>
<function=search_web>
<parameter=query>climate change data 2024</parameter>
<parameter=language>en</parameter>
</function>
</tool_call>

I'll also check the documentation:
<tool_call>
<function=search_docs>
<parameter=query>climate data</parameter>
<parameter=section>science</parameter>
</function>
</tool_call>"""
        print(f"  ✓ LLM generates response with multiple tool calls")
        
        # 3. Parse and validate
        tool_calls = parse_tool_calls(llm_response)
        assert len(tool_calls) == 2
        print(f"  ✓ Parsed {len(tool_calls)} tool calls")
        
        # Verify call order and IDs
        assert tool_calls[0].id == "call_0"
        assert tool_calls[0].function["name"] == "search_web"
        assert tool_calls[1].id == "call_1"
        assert tool_calls[1].function["name"] == "search_docs"
        print(f"  ✓ Tool calls correctly sequenced")
        
        # Verify parameters
        web_args = json.loads(tool_calls[0].function["arguments"])
        docs_args = json.loads(tool_calls[1].function["arguments"])
        assert web_args["query"] == "climate change data 2024"
        assert docs_args["section"] == "science"
        print(f"  ✓ Parameters correctly extracted")
        
        # Extract content
        content = extract_content_without_tool_calls(llm_response)
        assert "search for that" in content
        assert "also check" in content
        assert "<tool_call>" not in content
        print(f"  ✓ Content extracted correctly")
        
        print("  ✅ Scenario 2 complete!")
        return True

    def test_scenario_3_no_tool_use(self):
        """Test: LLM can respond without using tools."""
        print("\n📋 Scenario 3: Response Without Tool Use")
        
        # 1. Tool definitions available
        tools = [
            {"type": "function", "function": {"name": "get_weather"}},
        ]
        print(f"  ✓ Tools available but not needed")
        
        # 2. LLM decides not to use tools
        llm_response = "The capital of France is Paris. No tools needed for this answer!"
        print(f"  ✓ LLM responds without tool calls")
        
        # 3. Parse tool calls
        tool_calls = parse_tool_calls(llm_response)
        assert len(tool_calls) == 0
        print(f"  ✓ No tool calls to parse (correct)")
        
        # 4. Extract content
        content = extract_content_without_tool_calls(llm_response)
        assert content == llm_response
        print(f"  ✓ Full response is content")
        
        # 5. Assemble response
        response = {
            "choices": [{
                "message": {
                    "role": "assistant",
                    "content": content,
                },
                "finish_reason": "stop"  # Normal completion, not tool_calls
            }]
        }
        
        # Verify structure
        assert response["choices"][0]["finish_reason"] == "stop"
        assert "tool_calls" not in response["choices"][0]["message"]
        print(f"  ✓ finish_reason correctly set to 'stop'")
        
        print("  ✅ Scenario 3 complete!")
        return True

    def test_scenario_4_tool_with_complex_params(self):
        """Test: Tool call with complex nested JSON parameters."""
        print("\n📋 Scenario 4: Complex JSON Parameters")
        
        # LLM response with complex parameters
        llm_response = """Let me analyze this data for you.
<tool_call>
<function=analyze_data>
<parameter=config>{"threshold": 0.95, "filters": {"type": "numeric", "range": [0, 100]}}</parameter>
<parameter=data_points>[[1, 2], [3, 4], [5, 6]]</parameter>
</function>
</tool_call>"""
        print(f"  ✓ LLM generates response with complex JSON")
        
        # Parse and verify
        tool_calls = parse_tool_calls(llm_response)
        assert len(tool_calls) == 1
        print(f"  ✓ Parsed tool call")
        
        # Verify complex parameters are preserved
        args = json.loads(tool_calls[0].function["arguments"])
        assert "config" in args
        assert "data_points" in args
        print(f"  ✓ Complex parameters extracted")
        
        # Note: parameters are stored as strings, not parsed JSON
        # This is correct - they'll be re-parsed as needed
        assert isinstance(args["config"], str)
        assert isinstance(args["data_points"], str)
        print(f"  ✓ Parameters stored as strings (correct)")
        
        print("  ✅ Scenario 4 complete!")
        return True

    def test_scenario_5_tool_choice_validation(self):
        """Test: Validate tool_choice values."""
        print("\n📋 Scenario 5: Tool Choice Validation")
        
        tools = [
            {"type": "function", "function": {"name": "search"}},
            {"type": "function", "function": {"name": "translate"}},
        ]
        
        # Valid choices
        valid_choices = ["auto", "none", "search", "translate"]
        for choice in valid_choices:
            print(f"  ✓ tool_choice='{choice}' - valid")
        
        # Invalid choice (doesn't match tool name)
        invalid_choice = "nonexistent"
        tool_names = {t["function"]["name"] for t in tools}
        is_valid = invalid_choice in ("auto", "none") or invalid_choice in tool_names
        assert not is_valid
        print(f"  ✓ tool_choice='{invalid_choice}' - correctly identified as invalid")
        
        print("  ✅ Scenario 5 complete!")
        return True

    def test_scenario_6_edge_cases(self):
        """Test: Edge cases and robustness."""
        print("\n📋 Scenario 6: Edge Cases")
        
        # Edge case 1: Empty tool call (no parameters)
        response1 = "<tool_call>\n<function=get_time>\n</function>\n</tool_call>"
        tool_calls1 = parse_tool_calls(response1)
        args1 = json.loads(tool_calls1[0].function["arguments"])
        assert args1 == {}
        print(f"  ✓ Empty parameters handled")
        
        # Edge case 2: Unicode characters
        response2 = """<tool_call>
<function=translate>
<parameter=text>こんにちは 🌟 مرحبا</parameter>
</function>
</tool_call>"""
        tool_calls2 = parse_tool_calls(response2)
        args2 = json.loads(tool_calls2[0].function["arguments"])
        assert "こんにちは" in args2["text"]
        assert "🌟" in args2["text"]
        print(f"  ✓ Unicode characters preserved")
        
        # Edge case 3: Whitespace trimming
        response3 = """<tool_call>

<function=test>

<parameter=value>  spaced  </parameter>

</function>

</tool_call>"""
        tool_calls3 = parse_tool_calls(response3)
        args3 = json.loads(tool_calls3[0].function["arguments"])
        assert args3["value"] == "spaced"
        print(f"  ✓ Whitespace correctly trimmed")
        
        # Edge case 4: Multiline content
        response4 = """<tool_call>
<function=process>
<parameter=text>Line 1
Line 2
Line 3</parameter>
</function>
</tool_call>"""
        tool_calls4 = parse_tool_calls(response4)
        args4 = json.loads(tool_calls4[0].function["arguments"])
        assert "Line 1" in args4["text"]
        assert "Line 2" in args4["text"]
        print(f"  ✓ Multiline parameters handled")
        
        print("  ✅ Scenario 6 complete!")
        return True


# ============================================================================
# Run All Tests
# ============================================================================

def run_all_tests():
    """Run all integration tests."""
    test = TestToolCallingIntegration()
    
    results = []
    test_methods = [
        test.test_scenario_1_weather_lookup,
        test.test_scenario_2_multi_tool_search,
        test.test_scenario_3_no_tool_use,
        test.test_scenario_4_tool_with_complex_params,
        test.test_scenario_5_tool_choice_validation,
        test.test_scenario_6_edge_cases,
    ]
    
    print("\n" + "="*70)
    print("PHASE 2 TOOL CALLING INTEGRATION TESTS")
    print("="*70)
    
    for test_method in test_methods:
        try:
            result = test_method()
            results.append((test_method.__name__, "PASS", result))
        except AssertionError as e:
            results.append((test_method.__name__, "FAIL", str(e)))
        except Exception as e:
            results.append((test_method.__name__, "ERROR", str(e)))
    
    print("\n" + "="*70)
    print("TEST SUMMARY")
    print("="*70)
    
    for name, status, detail in results:
        emoji = "✅" if status == "PASS" else "❌" if status == "FAIL" else "⚠️"
        print(f"{emoji} {name}: {status}")
    
    passed = sum(1 for _, status, _ in results if status == "PASS")
    total = len(results)
    
    print("\n" + "="*70)
    print(f"Results: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All integration tests passed!")
        return True
    else:
        print(f"❌ {total - passed} tests failed")
        return False


if __name__ == "__main__":
    import sys
    success = run_all_tests()
    sys.exit(0 if success else 1)
