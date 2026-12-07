import tempfile
import unittest
from pathlib import Path

from jinja2.exceptions import TemplateRuntimeError

from config_loader import load_config
from prompt_renderer import GENERATION_PREFIX, PromptRenderer


ROOT = Path(__file__).resolve().parents[1]
CONFIG = load_config(str(ROOT / "configs" / "qwen38.yaml"))


class PromptRenderingTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        model_config = CONFIG["model"]
        cls.renderer = PromptRenderer(
            model_config["path"],
            model_config["chat_templates"],
        )
        cls.template_names = tuple(model_config["chat_templates"])

    def test_both_approved_templates_render_generation_prefix(self):
        messages = [{"role": "user", "content": "Explain a useful idea."}]

        for name in self.template_names:
            with self.subTest(template=name):
                prompt = self.renderer.render(
                    messages,
                    name,
                    add_generation_prompt=True,
                    enable_thinking=True,
                    reasoning_effort="medium",
                )
                self.assertIn("<|im_start|>user\nExplain a useful idea.<|im_end|>", prompt)
                self.assertTrue(prompt.endswith(GENERATION_PREFIX))

    def test_thinking_effort_changes_rendered_prompt(self):
        messages = [{"role": "user", "content": "Explain a useful idea."}]

        for name in self.template_names:
            with self.subTest(template=name):
                prompt = self.renderer.render(
                    messages,
                    name,
                    enable_thinking=True,
                    reasoning_effort="low",
                )
                self.assertIn("Reasoning effort is set to low.", prompt)

    def test_omitted_effort_keeps_each_templates_approved_default(self):
        messages = [{"role": "user", "content": "Explain a useful idea."}]

        chromix = self.renderer.render(
            messages,
            "chromix",
            enable_thinking=True,
        )
        qwen = self.renderer.render(
            messages,
            "qwen",
            enable_thinking=True,
        )

        self.assertNotIn("Reasoning effort is set to", chromix)
        self.assertIn("Reasoning effort is set to xhigh.", qwen)

    def test_disabled_thinking_uses_closed_generation_prefix(self):
        messages = [{"role": "user", "content": "Explain a useful idea."}]

        for name in self.template_names:
            with self.subTest(template=name):
                prompt = self.renderer.render(
                    messages,
                    name,
                    enable_thinking=False,
                    reasoning_effort="medium",
                )
                self.assertTrue(
                    prompt.endswith(
                        "<|im_start|>assistant\n<think>\n\n</think>\n\n"
                    )
                )

    def test_template_raise_exception_helper_is_available(self):
        for name in self.template_names:
            with self.subTest(template=name):
                with self.assertRaises(TemplateRuntimeError):
                    self.renderer.render([], name)

    def test_template_selection_accepts_only_configured_names(self):
        with self.assertRaisesRegex(ValueError, "Unknown approved template"):
            self.renderer.render(
                [{"role": "user", "content": "test"}],
                "../chat_template.jinja",
            )

    def test_startup_rejects_templates_without_generation_prefix(self):
        template = (
            "{% if not messages %}{{ raise_exception('No messages provided.') }}{% endif %}"
            "{{ messages[0].content }}"
        )
        with tempfile.TemporaryDirectory() as directory:
            for name in ("first", "second"):
                (Path(directory) / f"{name}.jinja").write_text(
                    template,
                    encoding="utf-8",
                )

            with self.assertRaisesRegex(ValueError, "generation prefix"):
                PromptRenderer(
                    directory,
                    {"first": "first.jinja", "second": "second.jinja"},
                )


if __name__ == "__main__":
    unittest.main()
