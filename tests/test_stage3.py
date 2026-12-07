import concurrent.futures
import logging
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "client"))

from commands import Command, LiteralInput, SlashCommandParser
from identity import load_user_id
from openai_server import create_app
from sqlite_history import SQLiteHistoryRepository
from test_server_baseline import FakeService
with patch("logging.FileHandler", return_value=logging.NullHandler()):
    from client import TRTLLMClient
    from trtllm_client import handle_command, main, process_command


class Stage3Tests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        directory = Path(self.tmp.name)
        for name in ("chromix", "qwen"):
            (directory / f"{name}.jinja").write_text(
                "{% if not messages %}{{ raise_exception('No messages provided.') }}{% endif %}"
                + name + "|{% for message in messages %}{{ message.role }}:{{ message.content }}{% endfor %}"
                "{% if add_generation_prompt %}<|im_start|>assistant\n<think>\n{% endif %}",
                encoding="utf-8",
            )
        self.service = FakeService(directory)
        self.app = create_app(lambda _: self.service, "unused")
        self.alice = {"X-User-Id": "alice"}
        self.bob = {"X-User-Id": "bob"}

    def test_persistence_ownership_metadata_and_no_replay(self):
        with TestClient(self.app) as client:
            first = client.post("/control/conversations", headers=self.alice, json={}).json()["id"]
            second = client.post("/control/conversations", headers=self.alice, json={}).json()["id"]
            other = client.post("/control/conversations", headers=self.bob, json={}).json()["id"]
            self.assertEqual(len(client.get("/control/conversations", headers=self.alice).json()), 2)
            self.assertEqual(client.get(f"/control/conversations/{first}", headers=self.bob).status_code, 404)
            self.assertEqual(client.delete(f"/control/conversations/{first}", headers=self.bob).status_code, 404)
            self.assertEqual(client.put("/control/preferences/template", headers=self.alice, json={"template": "qwen"}).status_code, 200)
            for content in ("//admin log-level DEBUG", "second"):
                result = client.post(
                    "/v1/chat/completions",
                    headers={**self.alice, "X-Conversation-Id": first},
                    json={"messages": [{"role": "user", "content": content}], "max_tokens": 19},
                )
                self.assertEqual(result.status_code, 200)
            self.assertIn("user:second", self.service.prompts[-1])
            self.assertNotIn("//admin", self.service.prompts[-1])
            self.assertTrue(self.service.prompts[-1].startswith("qwen|"))
            self.assertEqual(client.get("/control/commands", headers=self.alice).json(), [])
            no_owner = client.post("/v1/chat/completions", headers={"X-Conversation-Id": first}, json={"messages": [{"role": "user", "content": "x"}]})
            self.assertEqual(no_owner.status_code, 400)
            foreign = client.post("/v1/chat/completions", headers={**self.bob, "X-Conversation-Id": first}, json={"messages": [{"role": "user", "content": "x"}]})
            self.assertEqual(foreign.status_code, 404)
            command = {"command": "//template qwen", "outcome": "success"}
            self.assertEqual(client.post("/control/commands", headers=self.alice, json=command).status_code, 201)
            self.assertEqual(client.post("/control/commands", headers=self.alice, json={**command, "conversation_id": first}).status_code, 201)
            self.assertEqual(client.post("/control/commands", headers=self.bob, json={**command, "conversation_id": first}).status_code, 404)

        with TestClient(self.app) as client:
            detail = client.get(f"/control/conversations/{first}", headers=self.alice).json()
            self.assertEqual(len(detail["interactions"]), 2)
            self.assertEqual(detail["interactions"][0]["messages"][0]["content"], "//admin log-level DEBUG")
            self.assertEqual(detail["interactions"][0]["response"], "private reply")
            meta = detail["interactions"][0]["metadata"]
            self.assertEqual((meta["model"], meta["template"], meta["generation"]["max_tokens"]), ("test-model", "qwen", 19))
            self.assertEqual(client.get("/control/status", headers=self.alice).json()["user_template"], "qwen")
            self.assertEqual(client.delete(f"/control/conversations/{first}", headers=self.alice).status_code, 204)
            self.assertEqual(len(client.get("/control/commands", headers=self.alice).json()), 1)
            self.assertEqual(client.get("/control/status", headers=self.alice).json()["user_template"], "qwen")
            self.assertEqual(client.get(f"/control/conversations/{second}", headers=self.alice).status_code, 200)
            self.assertEqual(client.get(f"/control/conversations/{other}", headers=self.bob).status_code, 200)

    def test_admin_rights_and_request_precedence(self):
        with TestClient(self.app) as client:
            for headers in ({}, {"X-User-Id": "anonymous-00000000-0000-0000-0000-000000000001"}):
                self.assertEqual(client.put("/control/template", headers=headers, json={"template": "qwen"}).status_code, 403)
            self.assertEqual(client.put("/control/template", headers=self.alice, json={"template": "../bad"}).status_code, 422)
            self.assertEqual(client.put("/control/template", headers=self.alice, json={"template": "qwen"}).status_code, 200)
            payload = {"messages": [{"role": "user", "content": "hello"}]}
            client.post("/v1/chat/completions", json=payload)
            self.assertTrue(self.service.prompts[-1].startswith("qwen|"))
            client.put("/control/preferences/template", headers=self.bob, json={"template": "chromix"})
            client.post("/v1/chat/completions", headers=self.bob, json=payload)
            self.assertTrue(self.service.prompts[-1].startswith("chromix|"))
            client.post("/v1/chat/completions", headers=self.bob, json={**payload, "template": "qwen"})
            self.assertTrue(self.service.prompts[-1].startswith("qwen|"))
            self.assertEqual(client.get("/control/conversations", headers={"X-User-Id": "bad value"}).status_code, 422)
            self.assertEqual(client.get("/control/conversations", headers={"X-User-Id": "anonymous"}).status_code, 422)
            with self.assertLogs("trtllm.audit", level="INFO") as logs:
                self.assertEqual(client.put("/control/log-level", headers=self.alice, json={"level": "ERROR"}).status_code, 200)
                self.assertEqual(client.put("/control/log-level", json={"level": "DEBUG"}).status_code, 403)
            self.assertIn("denied", "\n".join(logs.output))
        with TestClient(self.app) as client:
            self.assertEqual(client.get("/control/status").json()["default_template"], "chromix")
            self.assertEqual(client.get("/control/status").json()["log_level"], "INFO")

    def test_failed_generation_does_not_store_interaction(self):
        with TestClient(self.app) as client:
            cid = client.post("/control/conversations", headers=self.alice, json={}).json()["id"]
            self.service.error = RuntimeError("private")
            response = client.post("/v1/chat/completions", headers={**self.alice, "X-Conversation-Id": cid}, json={"messages": [{"role": "user", "content": "private"}]})
            self.assertEqual(response.status_code, 500)
            self.assertEqual(client.get(f"/control/conversations/{cid}", headers=self.alice).json()["interactions"], [])

    def test_storage_failure_is_not_reported_as_success(self):
        with TestClient(self.app) as client:
            cid = client.post("/control/conversations", headers=self.alice, json={}).json()["id"]
            with patch.object(self.app.state.history, "add_interaction", side_effect=OSError("private")):
                result = client.post("/v1/chat/completions", headers={**self.alice, "X-Conversation-Id": cid}, json={"messages": [{"role": "user", "content": "test"}]})
            self.assertEqual(result.status_code, 500)
            self.assertEqual(client.get(f"/control/conversations/{cid}", headers=self.alice).json()["interactions"], [])

    def test_concurrent_repository_writes(self):
        repo = SQLiteHistoryRepository(str(Path(self.tmp.name) / "concurrent.db"))
        cid = repo.create_conversation("alice", "chat")["id"]
        def write(i):
            repo.add_interaction("alice", cid, [{"role": "user", "content": str(i)}], "reply", {})
        with concurrent.futures.ThreadPoolExecutor(max_workers=8) as pool:
            list(pool.map(write, range(24)))
        self.assertEqual(len(repo.get_conversation("alice", cid)["interactions"]), 24)

    def test_anonymous_identity_survives_restart(self):
        first = load_user_id(None, self.tmp.name)
        self.assertTrue(first.startswith("anonymous-"))
        self.assertEqual(first, load_user_id(None, self.tmp.name))
        self.assertEqual(load_user_id("alice", self.tmp.name), "alice")
        self.assertEqual(Path(self.tmp.name, "anonymous-user-id").stat().st_mode & 0o777, 0o600)

    def test_distinct_anonymous_owners(self):
        first = {"X-User-Id": "anonymous-00000000-0000-0000-0000-000000000001"}
        second = {"X-User-Id": "anonymous-00000000-0000-0000-0000-000000000002"}
        with TestClient(self.app) as client:
            cid = client.post("/control/conversations", headers=first, json={}).json()["id"]
            self.assertEqual(client.get("/control/conversations", headers=second).json(), [])
            self.assertEqual(client.get(f"/control/conversations/{cid}", headers=second).status_code, 404)
            self.assertEqual(client.put("/control/preferences/template", headers=first, json={"template": "qwen"}).status_code, 200)
            self.assertIsNone(client.get("/control/status", headers=second).json()["user_template"])

    def test_parser_and_independent_handler(self):
        parser = SlashCommandParser()
        self.assertEqual(parser.parse("//status"), Command("status"))
        self.assertEqual(parser.parse("////status"), LiteralInput("//status"))
        self.assertEqual(parser.parse("prefix //status"), LiteralInput("prefix //status"))
        with self.assertRaises(ValueError):
            parser.parse("//unknown")
        class Replacement:
            def parse(self, text):
                return Command("user_template", text)
        class Client:
            def control(self, method, path, **kwargs):
                self.call = (method, path, kwargs)
                return {}
        client = Client()
        with patch("builtins.print"):
            handle_command(client, Replacement().parse("qwen"))
        self.assertEqual(client.call, ("PUT", "/preferences/template", {"json": {"template": "qwen"}}))

    def test_client_parses_only_new_interactive_input(self):
        from unittest.mock import MagicMock
        client = MagicMock()
        client.chat.return_value = "//admin log-level DEBUG"
        client.control.return_value = {}
        parser = SlashCommandParser()
        with patch("trtllm_client.TRTLLMClient", return_value=client), \
             patch("trtllm_client.render_response"), patch("builtins.print"), \
             patch("builtins.input", side_effect=["hello", "second", "//status", "quit"]), \
             patch.object(sys, "argv", ["client"]), patch.object(parser, "parse", wraps=parser.parse) as parse:
            main(parser)
        self.assertEqual(parse.call_count, 3)
        self.assertEqual(client.chat.call_count, 2)
        history = client.chat.call_args.args[0]
        self.assertEqual(history[1]["content"], "//admin log-level DEBUG")
        self.assertEqual([call.args[:2] for call in client.control.call_args_list], [("GET", "/status"), ("POST", "/commands")])

    def test_batch_prompt_is_never_parsed(self):
        from unittest.mock import MagicMock
        client = MagicMock()
        client.chat.return_value = "answer"
        prompt_file = Path(self.tmp.name) / "prompts.json"
        prompt_file.write_text('["//admin log-level DEBUG"]', encoding="utf-8")
        parser = SlashCommandParser()
        with patch("trtllm_client.TRTLLMClient", return_value=client), \
             patch("trtllm_client.render_response"), patch("builtins.print"), \
             patch.object(sys, "argv", ["client", "--prompts", str(prompt_file)]), \
             patch.object(parser, "parse", wraps=parser.parse) as parse:
            main(parser)
        parse.assert_not_called()
        self.assertEqual(client.chat.call_args.args[0][0]["content"], "//admin log-level DEBUG")
        client.control.assert_not_called()

    def test_client_and_server_use_same_identity_and_record_interaction(self):
        cfg = SimpleNamespace(
            user_id=None, data_dir=self.tmp.name, endpoint="http://testserver/v1/chat/completions",
            timeout=10, model="test-model", temperature=0.8, max_tokens=128,
        )
        with TestClient(self.app) as server:
            def request(method, url, **kwargs):
                kwargs.pop("timeout", None)
                return server.request(method, url, **kwargs)
            def post(url, **kwargs):
                return request("POST", url, **kwargs)
            with patch("client.requests.request", side_effect=request), \
                 patch("client.requests.post", side_effect=post), patch("builtins.print"):
                client = TRTLLMClient(cfg)
                client.start_conversation()
                process_command(client, Command("user_template", "qwen"), "//template qwen")
                reply = client.chat([{"role": "user", "content": "hello"}])
            self.assertEqual(reply, "private reply")
            headers = {"X-User-Id": client.user_id}
            detail = server.get(f"/control/conversations/{client.conversation_id}", headers=headers).json()
            self.assertEqual(detail["interactions"][0]["metadata"]["template"], "qwen")
            self.assertEqual(detail["interactions"][0]["messages"][0]["content"], "hello\n")
            self.assertEqual(server.get("/control/commands", headers=headers).json()[0]["command"], "//template qwen")


if __name__ == "__main__":
    unittest.main()
