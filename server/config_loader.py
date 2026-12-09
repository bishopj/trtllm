from pathlib import Path
import re
from typing import Annotated, Literal

from pydantic import (
    BaseModel,
    BeforeValidator,
    ConfigDict,
    Field,
    StrictBool,
    model_validator,
)
import yaml


ReasoningEffort = Literal["none", "low", "medium", "high", "xhigh"]
PositiveInt = Annotated[int, Field(gt=0, strict=True)]


def _number(value: object) -> object:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise ValueError("A numeric value is required.")
    return value


NonNegativeFloat = Annotated[
    float,
    BeforeValidator(_number),
    Field(ge=0, allow_inf_nan=False),
]
PositiveFloat = Annotated[
    float,
    BeforeValidator(_number),
    Field(gt=0, allow_inf_nan=False),
]
Probability = Annotated[
    float,
    BeforeValidator(_number),
    Field(gt=0, le=1, allow_inf_nan=False),
]


class SamplingSettings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_tokens: PositiveInt
    temperature: NonNegativeFloat
    top_p: Probability
    repetition_penalty: PositiveFloat


class SamplingOverrides(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_tokens: PositiveInt | None = None
    temperature: NonNegativeFloat | None = None
    top_p: Probability | None = None
    repetition_penalty: PositiveFloat | None = None


class ServiceConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    host: str = Field(min_length=1)
    port: int = Field(ge=1, le=65535, strict=True)
    api_prefix: str = Field(min_length=1)


class CapabilityConfig(BaseModel):
    """Base model for capability configuration"""
    model_config = ConfigDict(extra="allow")  # Allow extra fields for capability-specific properties
    
    enabled: StrictBool = True


class TextCapability(CapabilityConfig):
    """Text input/output capability"""
    model_config = ConfigDict(extra="forbid")
    
    description: str = "Text input and output"


class ToolCallingCapability(CapabilityConfig):
    """Tool calling capability"""
    description: str = "OpenAI-compatible tool calling"
    requires_format: str = "openai_tools"


class MultimodalCapability(CapabilityConfig):
    """Multimodal input capability (images, audio, etc)"""
    type: str = Field(default="vision")  # vision, audio, etc
    image_formats: list[str] = Field(default=["jpeg", "png", "webp"])
    max_image_size_mb: PositiveInt = 20
    max_images_per_request: PositiveInt = 1
    description: str = "Multimodal vision input support"


class CapabilitiesConfig(BaseModel):
    """Model capabilities configuration"""
    model_config = ConfigDict(extra="allow")  # Allow any capability flags
    
    text: TextCapability = Field(default_factory=TextCapability)
    tool_calling: ToolCallingCapability | None = None
    multimodal: MultimodalCapability | None = None


class ModelConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1)
    path: str = Field(min_length=1)
    chat_templates: dict[str, str]
    default_chat_template: str
    capabilities: CapabilitiesConfig = Field(default_factory=CapabilitiesConfig)

    @model_validator(mode="after")
    def validate_templates(self):
        if len(self.chat_templates) != 2:
            raise ValueError("Exactly two approved chat templates must be configured.")
        if self.default_chat_template not in self.chat_templates:
            raise ValueError("default_chat_template must name an approved template.")
        for name, filename in self.chat_templates.items():
            if not re.fullmatch(r"[a-z][a-z0-9_-]*", name):
                raise ValueError(f"Invalid chat template name: {name!r}.")
            if (
                not filename.endswith(".jinja")
                or Path(filename).name != filename
                or "/" in filename
                or "\\" in filename
            ):
                raise ValueError(
                    f"Chat template {name!r} must be a .jinja filename, not a path."
                )
        return self


class RuntimeConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    max_batch_size: PositiveInt


class StorageConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    sqlite_path: str = Field(default="/workspace/trtllm/data/server/trtllm.db", min_length=1)


class GenerationConfig(SamplingSettings):
    expose_thinking: StrictBool = True
    reasoning_effort: ReasoningEffort | None = None

    @model_validator(mode="after")
    def validate_thinking_settings(self):
        if self.expose_thinking and self.reasoning_effort == "none":
            raise ValueError(
                "reasoning_effort='none' requires expose_thinking to be false."
            )
        if (
            not self.expose_thinking
            and self.reasoning_effort not in (None, "none")
        ):
            raise ValueError(
                "reasoning_effort cannot be set while expose_thinking is false."
            )
        return self


class AppConfig(BaseModel):
    model_config = ConfigDict(extra="forbid")

    container: dict[str, str]
    service: ServiceConfig
    model: ModelConfig
    runtime: RuntimeConfig
    generation: GenerationConfig
    storage: StorageConfig = Field(default_factory=StorageConfig)


def load_config(config_file: str) -> dict:
    with open(config_file, "r", encoding="utf-8") as config_stream:
        raw_config = yaml.safe_load(config_stream)
    return AppConfig.model_validate(raw_config).model_dump()
