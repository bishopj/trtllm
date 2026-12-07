from tensorrt_llm import LLM
from tensorrt_llm.sampling_params import SamplingParams
import logging
from typing import Mapping, Any

from config_loader import SamplingSettings, load_config
from prompt_renderer import PromptRenderer

logger = logging.getLogger("trtllm.model")


def determine_finish_reason(response_text: str, token_count: int, max_tokens: int) -> str:
    """
    Determine the finish reason based on response characteristics.
    
    Returns:
        "stop" - Normal completion (no stopping condition met)
        "length" - Max tokens reached
        "tool_calls" - Model generated tool calls
    """
    # Check if max tokens was reached
    if token_count >= max_tokens:
        return "length"
    
    # Check for tool calls (marked with <tool_call> tags)
    if "<tool_call>" in response_text:
        return "tool_calls"
    
    # Default to normal completion
    return "stop"

class QwenService:

    def __init__(self, config_file):

        self.cfg = load_config(config_file)

        model_cfg = self.cfg["model"]
        self.prompt_renderer = PromptRenderer(
            model_cfg["path"],
            model_cfg["chat_templates"],
        )
        self.default_sampling_settings = SamplingSettings.model_validate({
            key: self.cfg["generation"][key]
            for key in SamplingSettings.model_fields
        })

        # Check the runtime accepts the validated settings before loading weights.
        SamplingParams(**self.default_sampling_settings.model_dump())

        batch_size = self.cfg["runtime"]["max_batch_size"]

        logger.info("Loading model max_batch_size=%s", batch_size)

        self.llm = LLM(
            model=model_cfg["path"],
            max_batch_size=batch_size
        )

        logger.info("Model loaded")

    def generate(
        self,
        prompt: str,
        sampling_settings: Mapping[str, int | float] | None = None,
    ) -> dict[str, Any]:
        """
        Generate text from prompt and return response with metadata.
        
        Returns:
            dict with keys:
                "text": The generated response text
                "finish_reason": "stop", "length", or "tool_calls"
                "token_count": Number of tokens generated
        """
        settings = self.default_sampling_settings.model_dump()
        if sampling_settings is not None:
            settings.update(sampling_settings)
        validated_settings = SamplingSettings.model_validate(settings)
        params = SamplingParams(
            **validated_settings.model_dump()
        )

        result = self.llm.generate(
            prompt,
            sampling_params=params
        )

        if isinstance(result, list):
            result = result[0]

        output = result.outputs[0]
        response_text = output.text
        
        # Try to get token count from output
        # TensorRT-LLM's OutputSequence has various attributes; we estimate from text
        token_count = len(response_text.split())  # Rough estimate
        
        # Try to get the actual token_ids if available
        if hasattr(output, 'token_ids') and output.token_ids:
            token_count = len(output.token_ids)
        
        max_tokens = validated_settings.max_tokens
        
        finish_reason = determine_finish_reason(response_text, token_count, max_tokens)
        
        return {
            "text": response_text,
            "finish_reason": finish_reason,
            "token_count": token_count,
        }
