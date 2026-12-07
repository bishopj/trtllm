from pathlib import Path
from typing import NoReturn

from jinja2 import Environment, FileSystemLoader
from jinja2.exceptions import TemplateRuntimeError


GENERATION_PREFIX = "<|im_start|>assistant\n<think>\n"


def _raise_exception(message: object) -> NoReturn:
    raise TemplateRuntimeError(str(message))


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
            rendered = self.render(
                [{"role": "user", "content": "startup validation"}],
                name,
                add_generation_prompt=True,
                enable_thinking=True,
                reasoning_effort="medium",
                tools=[],
            )
            if not rendered.endswith(GENERATION_PREFIX):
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
    ) -> str:
        try:
            template = self.templates[template_name]
        except KeyError:
            raise ValueError(f"Unknown approved template: {template_name!r}.") from None

        context: dict[str, object] = {
            "messages": messages,
            "add_generation_prompt": add_generation_prompt,
            "enable_thinking": enable_thinking,
            "tools": tools or [],
            "add_vision_id": False,
        }
        if reasoning_effort is not None:
            context["reasoning_effort"] = reasoning_effort
        return template.render(
            **context,
        )
