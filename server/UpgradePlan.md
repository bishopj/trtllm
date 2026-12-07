# Staged plan

Each stage starts with design and review, followed by implementation only when you request it. Every implementation ends with focused tests and a clear statement of anything requiring GPU or Hermes validation.

## 1. Baseline and logging

- Establish repeatable server tests using a mocked inference backend, plus a small optional GPU smoke test.
- Add a shared logger and request wrapper: request IDs, timings, outcomes and safe error reporting.
- Default to metadata-only logs; do not log prompts, responses, images or reasoning by default.
- Preserve existing API behavior unless a change is explicitly approved.

**Done when:** startup, successful requests and failures are observable and tested without loading the model.

Run the isolated tests from `/workspace/trtllm`:

```sh
PYTHONPATH=services python -m unittest discover -s tests -p test_server_baseline.py
```

For an already running server, with approval to submit a live generation request:

```sh
python tests/smoke_server.py --confirm-live-inference
```

Server logs remain available through `scripts/logs-qwen.sh`. The smoke test does not restart the container or load another model. A server started before these changes must be restarted separately for the smoke test to exercise them. TensorRT-LLM and other dependencies may produce their own logs; their content is not controlled by the application logger.

## 2. Prompt rendering and configuration

- Inspect the two configured templates in the model directory and record their intended differences, generation-prefix behavior and required helpers before changing prompt output.
- Validate the configuration and both approved templates at startup, before loading the model; fail startup clearly if configuration is invalid or either template cannot be loaded and rendered.
- Render only the configured, approved templates. Let clients select by configured name (`chromix` or `qwen`), never pass arbitrary template paths.
- Define supported thinking/effort and per-request generation options against the installed TensorRT-LLM runtime. Validate values and ranges, use configured/template defaults when omitted, and pass accepted sampling overrides through to generation rather than ignoring them. Apply reasoning effort through the templates (`high` maps to `xhigh`; `none` disables thinking), not as an unsupported sampling parameter.
- Treat any change to rendered prompts or thinking behavior as intentional: review expected output for both templates before adopting it. If effort is omitted, preserve each template's own default.

**Done when:** CPU-only tests cover both templates' expected rendered prompts, generation prefixes and required helpers; startup/configuration failures and request-option validation are tested; tests verify selected settings reach the generation call; and a GPU smoke test confirms non-empty usable responses with each approved template. Any prompt-output changes have been reviewed.

Run the focused tests from `/workspace/trtllm`:

```sh
PYTHONPATH=services python -m unittest discover -s tests -p 'test_prompt_rendering.py'
PYTHONPATH=services python -m unittest discover -s tests -p 'test_generation_settings.py'
PYTHONPATH=services python -m unittest discover -s tests -p test_server_baseline.py
```

For an already running server, with approval to submit live generation requests, run the Stage 2 smoke test against both approved template names:

```sh
python tests/smoke_server.py --confirm-live-inference
```

The smoke test must confirm non-empty responses for both templates and exercise the supported request-level generation/thinking options. Run it from the in-container Python environment against a server running the updated code. A container restart is not required; do not start a second model-serving process if the model is already loaded.

**Current validation:** focused CPU tests pass and both configured templates were available for direct rendering tests. The Stage 2 live smoke test remains pending; the earlier attempt found a pre-Stage-2 request schema. Confirm the running process has loaded the updated code before running it.

## 3. Control API and replaceable commands

- Implemented typed control and history endpoints, a replaceable client parser, persistent user-owned histories and a per-user template preference. Authentication and real access control are **deferred by request**; consequently the original unauthorized-change protection criterion is not yet met.
- `X-User-Id` is an unverified ownership label, not authentication. Anyone with server access can impersonate another user, read/delete their history, or use a named ID to act as administrator. Do not expose this service to untrusted clients or networks. Only absent identities and `anonymous-<UUID>` identities lack the provisional administrator right.
- A missing header remains usable for ordinary stateless inference, but stored-state operations require an ID. The client uses `TRTLLM_USER_ID` when set; otherwise it creates and reuses an `anonymous-<UUID>` identity in `/workspace/trtllm/data/client/anonymous-user-id`. Set `TRTLLM_CLIENT_DATA_DIR` to change the client directory. Identity files should not be shared between users. An ID is not a secret or proof of identity.
- Conversation data is stored unencrypted in SQLite at `storage.sqlite_path` in the model YAML (initially `/workspace/trtllm/data/server/trtllm.db`), through a repository interface. Restrict access to the database, its directory, backups and client data. Conversations persist until deleted; each interaction stores the complete supplied messages and response plus the actual model, template, effective sampling and thinking settings. No model history is automatically retrieved or replayed. A future PostgreSQL implementation must implement the repository interface and migrate the data; this stage does not include that migration.
- Template precedence is explicit request `template`, then persistent per-user preference, then the in-memory administrative default initialized from YAML. Changing the admin default or `trtllm` log level affects that server process only and resets on restart. A saved preference no longer present in a changed model's approved templates causes a 422 until updated. Server application logs remain metadata-only; administrative audit events remain at INFO even when the operational level is higher. The existing developer client separately logs full payloads and responses at DEBUG in its own log files; protect those files.
- In the interactive client, `//status`, `//template NAME`, `//admin template NAME` and `//admin log-level LEVEL` are commands; `////` at the start escapes a literal `//`. Unknown commands are errors. Only fresh interactive input is parsed, never batch prompts, inference requests, model output or history. Recognized commands and outcomes are saved as user-level command history; a history write failure is reported even if the command already took effect. Conversation-linked command records are supported by the API and removed with their conversation; user-level records and preferences remain.

### API usage

The control endpoints are outside `/v1`:

- `GET /control/status` reports model, templates, default and user preference, log level and provisional administrator status.
- `PUT /control/preferences/template` with `{"template":"NAME"}` persists the caller's preference. `PUT /control/template` with the same body changes the administrative default. `PUT /control/log-level` accepts `{"level":"DEBUG|INFO|WARNING|ERROR|CRITICAL"}` (choose one value).
- `POST /control/conversations` with `{"type":"chat"}` returns a server-generated `id`; `GET /control/conversations` lists the caller's conversations, and `GET` or `DELETE /control/conversations/{id}` retrieves or removes one. A different owner receives 404.
- Supply `X-User-Id` and `X-Conversation-Id` on `/v1/chat/completions` to store an exchange. Without the conversation header the request is not stored. Only the supplied messages are used for inference. If inference succeeds but storage fails, the request returns an error rather than claiming persistence; retrying may generate a different answer.
- `POST /control/commands` accepts `{"command":"//status","outcome":"success","conversation_id":null}`; `GET /control/commands` lists the user's records. Recording or reading a command does not execute it. The client records commands after handling them.

Run the focused tests from `/workspace/trtllm`:

```sh
PYTHONPATH=services python -m unittest discover -s tests -p test_stage3.py
PYTHONPATH=services python -m unittest discover -s tests -p test_server_baseline.py
PYTHONPATH=services python -m unittest discover -s tests -p test_generation_settings.py
PYTHONPATH=services python -m unittest discover -s tests -p test_prompt_rendering.py
```

Run the interactive client from `/workspace/trtllm/client` with `python trtllm_client.py`; set `TRTLLM_USER_ID` to a named development identity if administrative commands are needed. The client creates a new stored conversation at startup. Server code changes require a server-process restart; no restart or live GPU inference was performed for Stage 3. Stage 2's live smoke test remains separately pending.

**Current validation:** 32 focused CPU tests pass across Stages 1–3, including a mocked client/server round trip and persistence across app restarts. GPU and external-client validation of Stage 3 remain pending.

## 4. Hermes and OpenAI compatibility

- Test against the Hermes version you intend to use.
- Implement the required chat request/response fields, including tool-call messages, accurate finish reasons and streaming where needed.
- Keep Hermes in charge of executing its own tools; do not introduce a hidden server-side agent loop.
- Reject unsupported capabilities explicitly.

**Done when:** Hermes can complete a text conversation and a tool-calling round trip against the server.

## 5. Vision

- Extend message handling to typed text and image content.
- Pass image data through the correct model processor and TensorRT-LLM multimodal interface.
- Validate formats, sizes and access; avoid unrestricted URL fetching.
- Verify compatibility with the actual checkpoint, runtime and hardware before committing to an implementation.

**Done when:** a real image-inference test succeeds through the API, followed by a Hermes integration test. Treat video as a separate follow-on unless explicitly included.

## 6. Caching, RAG and memory

- Design these as opt-in capabilities with explicit ownership and isolation.
- Include model, template, settings and relevant context in cache identity.
- Define retrieval provenance, memory access, retention and deletion before enabling persistence.

**Done when:** isolation, invalidation and failure behavior are tested; a request can clearly identify which capabilities were used.

## 7. Server-side tools and orchestration

- Add a separate, opt-in agent API and tool execution layer.
- Define tool permissions, approval, limits, cancellation and audit events.
- Keep this distinct from Hermes-owned tool execution to prevent duplicate or hidden actions.
- Consider an MCP adapter for selected capabilities after the permission model is established.

**Done when:** an authorized end-to-end agent run is observable, bounded and testable, including failures and cancellation.

## Working method

For each stage: inspect → propose design and acceptance tests → discuss/refine → implement on your instruction → verify. Later stages may change as the earlier work reveals runtime or Hermes constraints.