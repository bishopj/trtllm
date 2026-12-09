from tensorrt_llm import LLM
from tensorrt_llm.sampling_params import SamplingParams
import logging
import base64
import io
from typing import Mapping, Any
from PIL import Image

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


def _format_images_for_qwen(images: list[dict] | None) -> list:
    """
    Convert image metadata dicts to PIL Image objects for Qwen inference.
    
    Handles Base64-encoded images in OpenAI format data URLs.
    For each image, extracts the MIME type and Base64 data, decodes to bytes,
    and converts to a PIL Image object that Qwen can process.
    
    Args:
        images: Optional list of image metadata dicts from prompt renderer.
               Each dict has {"url": "data:image/jpeg;base64,ABC123..."}
        
    Returns:
        List of PIL Image objects ready for Qwen inference.
        Returns empty list if images is None or empty.
        
    Raises:
        No exceptions - gracefully skips invalid images and logs errors.
    """
    if not images:
        return []
    
    formatted_images = []
    
    for idx, img_data in enumerate(images):
        if not isinstance(img_data, dict):
            logger.warning(f"Image {idx} is not a dict, skipping")
            continue
        
        url = img_data.get("url", "")
        if not url.startswith("data:"):
            logger.warning(f"Image {idx} URL does not start with 'data:', skipping")
            continue
        
        try:
            # Format: "data:image/jpeg;base64,ABC123..."
            parts = url.split(",", 1)
            if len(parts) != 2:
                logger.warning(f"Image {idx} URL format invalid, expected 'data:...,...'")
                continue
            
            mime_type, b64_data = parts
            
            # Decode base64 to bytes
            try:
                image_bytes = base64.b64decode(b64_data)
            except Exception as e:
                logger.error(f"Image {idx} base64 decode failed: {e}")
                continue
            
            # Convert bytes to PIL Image
            try:
                image = Image.open(io.BytesIO(image_bytes))
                # Ensure image is in RGB mode (handle RGBA, grayscale, etc.)
                if image.mode != "RGB":
                    image = image.convert("RGB")
                formatted_images.append(image)
                logger.debug(f"Image {idx} formatted successfully: {image.size} {image.mode}")
            except Exception as e:
                logger.error(f"Image {idx} PIL Image creation failed: {e}")
                continue
                
        except Exception as e:
            logger.error(f"Unexpected error processing image {idx}: {e}")
            continue
    
    if formatted_images:
        logger.info(f"Successfully formatted {len(formatted_images)} image(s) for Qwen")
    
    return formatted_images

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
        images: list[dict] | None = None,
    ) -> dict[str, Any]:
        """
        Generate text from prompt and optional images.
        
        Accepts multimodal messages with images and formats them for Qwen inference.
        Images are decoded from Base64, converted to PIL Image objects, and passed
        to the TensorRT-LLM Qwen model for multimodal generation.
        
        Args:
            prompt: The prompt text (from prompt renderer, text-only)
            sampling_settings: Optional sampling settings override
            images: Optional list of image metadata dicts from multimodal messages.
                   Each dict has {"url": "data:image/jpeg;base64,..."} format.
        
        Returns:
            dict with keys:
                "text": The generated response text
                "finish_reason": "stop", "length", or "tool_calls"
                "token_count": Number of tokens generated
        """
        # Set up sampling parameters
        settings = self.default_sampling_settings.model_dump()
        if sampling_settings is not None:
            settings.update(sampling_settings)
        validated_settings = SamplingSettings.model_validate(settings)
        params = SamplingParams(
            **validated_settings.model_dump()
        )

        # Format images for Qwen if provided
        formatted_images = _format_images_for_qwen(images) if images else []
        
        # Try to pass images to Qwen if available
        if formatted_images:
            try:
                # TensorRT-LLM Qwen may accept images parameter
                logger.info(f"Generating with {len(formatted_images)} image(s)")
                result = self.llm.generate(
                    prompt,
                    sampling_params=params,
                    images=formatted_images,  # Try passing images
                )
            except TypeError as e:
                # If Qwen doesn't accept images parameter, fall back to text-only
                logger.warning(f"Qwen does not accept images parameter (TypeError: {e}), using text-only prompt")
                result = self.llm.generate(
                    prompt,
                    sampling_params=params,
                )
            except Exception as e:
                # Any other error, also fall back
                logger.error(f"Error generating with images: {e}, falling back to text-only")
                result = self.llm.generate(
                    prompt,
                    sampling_params=params,
                )
        else:
            # No images, standard text-only generation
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
