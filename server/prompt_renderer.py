from pathlib import Path
from typing import NoReturn

from jinja2 import Environment, FileSystemLoader
from jinja2.exceptions import TemplateRuntimeError


GENERATION_PREFIX = "<|im_start|>assistant\n<think>\n"


def _raise_exception(message: object) -> NoReturn:
    raise TemplateRuntimeError(str(message))


def _extract_text_from_content_blocks(
    content: str | list[dict],
) -> tuple[str, list[dict]]:
    """
    Extract text and images from message content.
    
    Handles both legacy string content and new multimodal content blocks.
    For string content, returns the string and empty images list.
    For content blocks, extracts text parts and image_url blocks separately.
    
    Args:
        content: Either a string (legacy) or list of content blocks
                ({"type": "text", "text": "..."} or {"type": "image_url", "image_url": {...}})
        
    Returns:
        tuple of (text, images) where:
        - text: The combined text content (single string)
        - images: List of image_url objects (empty list if no images)
    """
    images: list[dict] = []
    
    if isinstance(content, str):
        return content, images
    
    # Content is a list of content blocks
    if not isinstance(content, list):
        raise TypeError(f"Content must be str or list, got {type(content).__name__}")
    
    text_parts = []
    for block in content:
        if not isinstance(block, dict):
            continue
        
        if block.get("type") == "text":
            text = block.get("text", "")
            if text:
                text_parts.append(text)
        elif block.get("type") == "image_url":
            image_url = block.get("image_url")
            if image_url:
                images.append(image_url)
    
    return " ".join(text_parts), images


class PromptRenderer:
    def __init__(self, template_dir: str, templates: dict[str, str]):
        if len(templates) != 2:
            raise ValueError("Exactly two approved templates are required.")

        self.env = Environment(loader=FileSystemLoader(template_dir), autoescape=False)
        self.env.globals["raise_exception"] = _raise_exception
        self.templates = {}
        for name, filename in templates.items():
            if (
                not filename.endswith(".jinja")
                or Path(filename).name != filename
                or "/" in filename
                or "\\" in filename
            ):
                raise ValueError(f"Invalid template filename for {name!r}.")
            self.templates[name] = self.env.get_template(filename)

        self._validate_templates()

    def _validate_templates(self) -> None:
        for name in self.templates:
            prompt_text, _ = self.render(
                [{"role": "user", "content": "startup validation"}],
                name,
                add_generation_prompt=True,
                enable_thinking=True,
                reasoning_effort="medium",
                tools=[],
            )
            if not prompt_text.endswith(GENERATION_PREFIX):
                raise ValueError(
                    f"Template {name!r} did not render the expected assistant generation prefix."
                )
            try:
                self.templates[name].render(
                    messages=[],
                    add_generation_prompt=True,
                    enable_thinking=True,
                    reasoning_effort="medium",
                    tools=[],
                )
            except TemplateRuntimeError as exc:
                if str(exc) != "No messages provided.":
                    raise
            else:
                raise ValueError(
                    f"Template {name!r} did not call the required raise_exception helper."
                )

    def render(
        self,
        messages: list[dict],
        template_name: str,
        *,
        add_generation_prompt: bool = True,
        enable_thinking: bool = True,
        reasoning_effort: str | None = None,
        tools: list[dict] | None = None,
    ) -> tuple[str, list[dict]]:
        """
        Render prompt from messages and extract images.
        
        Processes messages to extract text from content blocks (multimodal),
        passes text-only content to the template, and returns both the
        rendered prompt and any extracted images.
        
        Args:
            messages: List of message dicts with 'role' and 'content' keys.
                     Content can be a string (legacy) or list of content blocks.
            template_name: Name of the template to use ('default' or other approved name)
            add_generation_prompt: Whether to add generation prompt suffix
            enable_thinking: Whether to enable thinking blocks
            reasoning_effort: Reasoning effort level ('none', 'low', 'medium', 'high', 'xhigh')
            tools: Optional list of tool definitions
            
        Returns:
            tuple of (prompt_text, images) where:
            - prompt_text: The rendered prompt string (text-only, ready for LLM)
            - images: List of image metadata dicts extracted from content blocks
        """
        # Process messages to extract text from content blocks
        processed_messages = []
        all_images = []
        
        for msg in messages:
            content = msg.get("content")
            if content is not None:
                text, images = _extract_text_from_content_blocks(content)
                if images:
                    # Keep image blocks in order so the template emits one
                    # <|vision_start|><|image_pad|><|vision_end|> per image.
                    parts = []
                    for block in content:
                        if not isinstance(block, dict):
                            continue
                        if block.get("type") == "text" and block.get("text"):
                            parts.append({"type": "text", "text": block["text"]})
                        elif block.get("type") == "image_url" and block.get("image_url"):
                            parts.append({"type": "image"})
                    msg = {**msg, "content": parts}
                else:
                    msg = {**msg, "content": text}
                all_images.extend(images)
            processed_messages.append(msg)
        
        # Render template with text-only messages
        try:
            template = self.templates[template_name]
        except KeyError:
            raise ValueError(f"Unknown approved template: {template_name!r}.") from None

        context: dict[str, object] = {
            "messages": processed_messages,
            "add_generation_prompt": add_generation_prompt,
            "enable_thinking": enable_thinking,
            "tools": tools or [],
            "add_vision_id": False,
        }
        if reasoning_effort is not None:
            context["reasoning_effort"] = reasoning_effort
        
        prompt_text = template.render(**context)
        return prompt_text, all_images
