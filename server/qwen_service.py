from tensorrt_llm import LLM
from tensorrt_llm.sampling_params import SamplingParams
import logging
from typing import Mapping

from config_loader import SamplingSettings, load_config
from prompt_renderer import PromptRenderer

logger = logging.getLogger("trtllm.model")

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
    ) -> str:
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

        return result.outputs[0].text
