import copy
from pathlib import Path
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from jinja2.exceptions import TemplateNotFound
from pydantic import ValidationError
import yaml

from config_loader import load_config
from qwen_service import QwenService


ROOT = Path(__file__).resolve().parents[1]
CONFIG_PATH = ROOT / "configs" / "qwen38.yaml"


class GenerationSettingsTests(unittest.TestCase):
    def test_invalid_generation_configuration_is_rejected(self):
        config = copy.deepcopy(load_config(str(CONFIG_PATH)))
        config["generation"]["top_p"] = 1.1
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.yaml"
            config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

            with self.assertRaises(ValidationError):
                load_config(str(config_path))

    def test_template_paths_are_not_allowed_in_configuration(self):
        config = copy.deepcopy(load_config(str(CONFIG_PATH)))
        config["model"]["chat_templates"]["chromix"] = "../unapproved.jinja"
        with tempfile.TemporaryDirectory() as directory:
            config_path = Path(directory) / "config.yaml"
            config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

            with self.assertRaises(ValidationError):
                load_config(str(config_path))

    @patch("qwen_service.LLM")
    def test_generation_overrides_reach_tensorrt_sampling_params(self, llm_class):
        llm = llm_class.return_value
        llm.generate.return_value = SimpleNamespace(
            outputs=[SimpleNamespace(text="private reply")]
        )
        service = QwenService(str(CONFIG_PATH))

        result = service.generate(
            "prompt",
            sampling_settings={
                "max_tokens": 23,
                "temperature": 0.25,
                "top_p": 0.75,
                "repetition_penalty": 1.2,
            },
        )

        self.assertEqual(result, "private reply")
        sampling_params = llm.generate.call_args.kwargs["sampling_params"]
        self.assertEqual(sampling_params.max_tokens, 23)
        self.assertEqual(sampling_params.temperature, 0.25)
        self.assertEqual(sampling_params.top_p, 0.75)
        self.assertEqual(sampling_params.repetition_penalty, 1.2)

    @patch("qwen_service.LLM")
    def test_invalid_generation_override_does_not_call_inference(self, llm_class):
        service = QwenService(str(CONFIG_PATH))

        with self.assertRaises(ValidationError):
            service.generate("prompt", sampling_settings={"top_p": 1.5})

        llm_class.return_value.generate.assert_not_called()

    @patch("qwen_service.LLM")
    def test_templates_are_validated_before_model_load(self, llm_class):
        config = copy.deepcopy(load_config(str(CONFIG_PATH)))
        with tempfile.TemporaryDirectory() as directory:
            config["model"]["path"] = directory
            config_path = Path(directory) / "config.yaml"
            config["model"]["chat_templates"]["chromix"] = "missing.jinja"
            config_path.write_text(yaml.safe_dump(config), encoding="utf-8")

            with self.assertRaises(TemplateNotFound):
                QwenService(str(config_path))

        llm_class.assert_not_called()


if __name__ == "__main__":
    unittest.main()
