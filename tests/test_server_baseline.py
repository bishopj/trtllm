import asyncio
import tempfile
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

from openai_server import create_app
from prompt_renderer import PromptRenderer


class FakeService:
    def __init__(self, template_dir):
        templates = {"chromix": "chromix.jinja", "qwen": "qwen.jinja"}
        self.cfg = {
            "service": {"name": "test-service"},
            "model": {
                "name": "test-model",
                "path": str(template_dir),
                "chat_templates": templates,
                "default_chat_template": "chromix",
            },
            "generation": {
                "max_tokens": 128,
                "temperature": 0.8,
                "top_p": 0.95,
                "repetition_penalty": 1.05,
                "expose_thinking": True,
                "reasoning_effort": None,
            },
            "storage": {"sqlite_path": str(template_dir / "history.db")},
        }
        self.prompt_renderer = PromptRenderer(str(template_dir), templates)
        self.prompts = []
        self.sampling_settings = []
        self.error = None

    def generate(self, prompt, sampling_settings=None):
        self.prompts.append(prompt)
        self.sampling_settings.append(sampling_settings)
        if self.error is not None:
            raise self.error
        return {
            "text": "private reply",
            "finish_reason": "stop",
            "token_count": 5
        }


class ServerBaselineTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.directory.cleanup)
        template_dir = Path(self.directory.name)
        for name in ("chromix", "qwen"):
            (template_dir / f"{name}.jinja").write_text(
                "{% if not messages %}{{ raise_exception('No messages provided.') }}{% endif %}"
                f"{name}|{{{{ reasoning_effort|default('default') }}}}|"
                "{% for message in messages %}{{ message.role }}:{{ message.content }}{% endfor %}"
                "{% if add_generation_prompt %}<|im_start|>assistant\n"
                "{% if enable_thinking %}<think>\n{% else %}"
                "<think>\n\n</think>\n\n{% endif %}{% endif %}",
                encoding="utf-8",
            )
        self.service = FakeService(template_dir)
        self.factory_calls = []

        def factory(config_file):
            self.factory_calls.append(config_file)
            return self.service

        self.app = create_app(factory, "test-config.yaml")

    def test_startup_and_existing_responses(self):
        self.assertEqual(self.factory_calls, [])
        with self.assertLogs("trtllm", level="INFO") as logs:
            with TestClient(self.app) as client:
                root = client.get("/")
                models = client.get("/v1/models")
                response = client.post(
                    "/v1/chat/completions",
                    json={"messages": [{"role": "user", "content": "private prompt"}]},
                )

        self.assertEqual(self.factory_calls, ["test-config.yaml"])
        self.assertEqual(root.json(), {"status": "running", "service": "test-service"})
        self.assertEqual(models.json(), {
            "object": "list",
            "data": [{"id": "test-model", "object": "model", "owned_by": "local"}],
        })
        self.assertEqual(response.json(), {
            "id": "chatcmpl-local",
            "object": "chat.completion",
            "choices": [{
                "index": 0,
                "message": {"role": "assistant", "content": "private reply"},
                "finish_reason": "stop",
            }],
        })
        self.assertEqual(
            self.service.prompts,
            ["chromix|default|user:private prompt<|im_start|>assistant\n<think>\n"],
        )
        self.assertEqual(self.service.sampling_settings, [{
            "max_tokens": 128,
            "temperature": 0.8,
            "top_p": 0.95,
            "repetition_penalty": 1.05,
        }])
        output = "\n".join(logs.output)
        self.assertIn("Starting TensorRT-LLM service", output)
        self.assertIn("TensorRT-LLM service ready", output)
        self.assertIn("route=/v1/chat/completions status=200", output)
        self.assertNotIn("private prompt", output)
        self.assertNotIn("private reply", output)
        ids = [r.headers["x-request-id"] for r in (root, models, response)]
        self.assertEqual(len(set(ids)), 3)
        for request_id in ids:
            self.assertRegex(request_id, r"^[0-9a-f]{32}$")
            self.assertIn(f"request_id={request_id}", output)
        self.assertRegex(output, r"duration_ms=\d+\.\d{2}")

    def test_failure_logs_are_safe_and_preserve_500_response(self):
        self.service.error = RuntimeError("private exception text")
        with TestClient(self.app) as client:
            with self.assertLogs("trtllm", level="INFO") as logs:
                response = client.post(
                    "/v1/chat/completions?secret=private-query",
                    headers={"X-Request-ID": "untrusted-id"},
                    json={"messages": [{"role": "user", "content": "private prompt"}]},
                )
                missing = client.get("/private-path?secret=private-query")
        self.assertEqual(response.status_code, 500)
        self.assertEqual(response.text, "Internal Server Error")
        self.assertEqual(missing.status_code, 404)
        output = "\n".join(logs.output)
        self.assertIn("error_type=RuntimeError", output)
        self.assertIn("route=/v1/chat/completions status=500", output)
        self.assertIn("route=<unmatched> status=404", output)
        self.assertEqual(output.count(f"request_id={response.headers['x-request-id']}"), 2)
        for secret in ("private exception text", "private prompt", "private-query", "private-path", "untrusted-id"):
            self.assertNotIn(secret, output)

    def test_validation_error_is_logged_without_input(self):
        with TestClient(self.app) as client:
            with self.assertLogs("trtllm", level="INFO") as logs:
                response = client.post(
                    "/v1/chat/completions",
                    json={"messages": [{"role": "user", "content": ["private input"]}]},
                )
        self.assertEqual(response.status_code, 422)
        self.assertIn("status=422", "\n".join(logs.output))
        self.assertNotIn("private input", "\n".join(logs.output))

    def test_selected_template_and_generation_overrides_are_effective(self):
        with TestClient(self.app) as client:
            response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "private prompt"}],
                    "template": "qwen",
                    "max_tokens": 17,
                    "temperature": 0.25,
                    "top_p": 0.75,
                    "repetition_penalty": 1.2,
                    "reasoning_effort": "low",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            self.service.prompts[-1],
            "qwen|low|user:private prompt<|im_start|>assistant\n<think>\n",
        )
        self.assertEqual(self.service.sampling_settings[-1], {
            "max_tokens": 17,
            "temperature": 0.25,
            "top_p": 0.75,
            "repetition_penalty": 1.2,
        })

    def test_unsupported_template_and_generation_options_are_rejected(self):
        with TestClient(self.app) as client:
            path_response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "template": "../chat.jinja",
                },
            )
            empty_template_response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "template": "",
                },
            )
            option_response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "min_tokens": 1,
                },
            )
            invalid_value_response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "top_p": 1.1,
                },
            )

        self.assertEqual(path_response.status_code, 422)
        self.assertEqual(empty_template_response.status_code, 422)
        self.assertEqual(option_response.status_code, 422)
        self.assertEqual(invalid_value_response.status_code, 422)
        self.assertEqual(self.service.prompts, [])

    def test_conflicting_thinking_and_effort_options_are_rejected(self):
        with TestClient(self.app) as client:
            response = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "enable_thinking": False,
                    "reasoning_effort": "high",
                },
            )
        self.assertEqual(response.status_code, 422)
        self.assertEqual(self.service.prompts, [])

    def test_effort_alias_and_disabled_thinking_are_rendered_intentionally(self):
        with TestClient(self.app) as client:
            high_effort = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "template": "qwen",
                    "reasoning_effort": "high",
                },
            )
            no_thinking = client.post(
                "/v1/chat/completions",
                json={
                    "messages": [{"role": "user", "content": "test"}],
                    "template": "chromix",
                    "enable_thinking": False,
                    "reasoning_effort": "none",
                },
            )

        self.assertEqual(high_effort.status_code, 200)
        self.assertTrue(self.service.prompts[-2].startswith("qwen|xhigh|"))
        self.assertEqual(no_thinking.status_code, 200)
        self.assertTrue(self.service.prompts[-1].startswith("chromix|none|"))
        self.assertTrue(
            self.service.prompts[-1].endswith(
                "<|im_start|>assistant\n<think>\n\n</think>\n\n"
            )
        )

    def test_startup_failure_is_logged_and_sanitized(self):
        def failing_factory(_config_file):
            raise ValueError("private startup detail")

        app = create_app(failing_factory, "test-config.yaml")
        with self.assertLogs("trtllm", level="INFO") as logs:
            with self.assertRaisesRegex(RuntimeError, "^Service startup failed$"):
                with TestClient(app):
                    self.fail("Startup should fail")
        output = "\n".join(logs.output)
        self.assertIn("Service startup failed error_type=ValueError", output)
        self.assertNotIn("private startup detail", output)

    def test_asgi_startup_failure_message_is_sanitized(self):
        def failing_factory(_config_file):
            raise ValueError("private startup detail")

        app = create_app(failing_factory, "test-config.yaml")
        messages = []

        async def receive():
            return {"type": "lifespan.startup"}

        async def send(message):
            messages.append(message)

        async def run():
            with self.assertRaises(RuntimeError):
                await app(
                    {"type": "lifespan", "asgi": {"version": "3.0"}, "state": {}},
                    receive,
                    send,
                )

        with self.assertLogs("trtllm", level="INFO"):
            asyncio.run(run())
        self.assertEqual(messages[0]["type"], "lifespan.startup.failed")
        self.assertNotIn("private startup detail", messages[0]["message"])


if __name__ == "__main__":
    unittest.main()
