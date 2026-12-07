import logging
import os
from contextlib import asynccontextmanager
from time import perf_counter
from typing import Any, Callable, Literal, Mapping, Protocol
from uuid import UUID, uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel, ConfigDict, Field, StrictBool, model_validator

from config_loader import ReasoningEffort, SamplingOverrides, SamplingSettings
from control_api import ControlState, identity, require_identity, router
from history_repository import ConversationNotFound, HistoryRepository
from prompt_renderer import PromptRenderer
from server_logging import configure_logging
from qwen_service import QwenService
from sqlite_history import SQLiteHistoryRepository

CONFIG_FILE = os.environ.get(
    "CONFIG_FILE",
    "/workspace/trtllm/configs/qwen38.yaml"
)

logger = logging.getLogger("trtllm.server")


class InferenceService(Protocol):
    cfg: dict[str, Any]
    prompt_renderer: PromptRenderer

    def generate(
        self,
        prompt: str,
        sampling_settings: Mapping[str, int | float] | None = None,
    ) -> str: ...


def create_service(config_file: str) -> InferenceService:
    return QwenService(config_file)


class Message(BaseModel):
    role: Literal["user", "assistant", "tool"]
    content: str | None = None
    tool_call_id: str | None = None

    @model_validator(mode="after")
    def validate_message_structure(self):
        if self.role == "tool":
            if self.tool_call_id is None:
                raise ValueError("tool_call_id is required when role is 'tool'.")
            if self.content is None:
                raise ValueError("content is required for tool messages.")
        elif self.role in ("user", "assistant"):
            if self.content is None:
                raise ValueError(f"content is required for {self.role} messages.")
        return self


class ChatCompletionRequest(SamplingOverrides):
    model_config = ConfigDict(extra="forbid")
    
    model: str | None = None
    messages: list[Message] = Field(min_length=1)
    template: str | None = None
    enable_thinking: StrictBool | None = None
    reasoning_effort: ReasoningEffort | None = None

    @model_validator(mode="after")
    def validate_thinking_settings(self):
        if self.reasoning_effort == "none" and self.enable_thinking is True:
            raise ValueError("reasoning_effort='none' conflicts with enable_thinking=true.")
        if (
            self.enable_thinking is False
            and self.reasoning_effort not in (None, "none")
        ):
            raise ValueError(
                "A reasoning_effort cannot be set when enable_thinking is false."
            )
        return self


def create_app(
    service_factory: Callable[[str], InferenceService] = create_service,
    config_file: str = CONFIG_FILE,
    repository_factory: Callable[[str], HistoryRepository] = SQLiteHistoryRepository,
) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        configure_logging()
        logger.info("Starting TensorRT-LLM service")
        try:
            app.state.service = service_factory(config_file)
            app.state.prompt_renderer = app.state.service.prompt_renderer
            app.state.history = repository_factory(app.state.service.cfg["storage"]["sqlite_path"])
            app.state.control = ControlState(app.state.service.cfg["model"]["default_chat_template"])
        except Exception as exc:
            logger.error("Service startup failed error_type=%s", type(exc).__name__)
            raise RuntimeError("Service startup failed") from None
        logger.info("TensorRT-LLM service ready")
        yield

    app = FastAPI(title="TRT-LLM OpenAI Compatible API", lifespan=lifespan)
    app.include_router(router)

    @app.middleware("http")
    async def log_request(request: Request, call_next):
        request_id = uuid4().hex
        start = perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            logger.error(
                "Request failed request_id=%s error_type=%s",
                request_id,
                type(exc).__name__,
            )
            response = PlainTextResponse("Internal Server Error", status_code=500)

        route = request.scope.get("route")
        route_path = getattr(route, "path", "<unmatched>")
        method = request.method if request.method in {
            "GET", "POST", "PUT", "PATCH", "DELETE", "HEAD", "OPTIONS", "TRACE"
        } else "OTHER"
        logger.info(
            "Request completed request_id=%s method=%s route=%s status=%s duration_ms=%.2f",
            request_id,
            method,
            route_path,
            response.status_code,
            (perf_counter() - start) * 1000,
        )
        response.headers["X-Request-ID"] = request_id
        return response

    @app.get("/")
    def root(request: Request):
        svc = request.app.state.service
        return {
            "status": "running",
            "service": svc.cfg["service"]["name"]
        }

    @app.get("/v1/models")
    def models(request: Request):
        svc = request.app.state.service
        return {
            "object": "list",
            "data": [
                {
                    "id": svc.cfg["model"]["name"],
                    "object": "model",
                    "owned_by": "local"
                }
            ]
        }

    @app.post("/v1/chat/completions")
    def chat(req: ChatCompletionRequest, request: Request):
        svc = request.app.state.service
        model_cfg = svc.cfg["model"]
        user_id = identity(request.headers.get("X-User-Id"))
        conversation_id = request.headers.get("X-Conversation-Id")
        if conversation_id is not None:
            user_id = require_identity(user_id)
            try:
                conversation_id = str(UUID(conversation_id))
            except ValueError:
                raise HTTPException(422, "Invalid X-Conversation-Id.") from None
            if not request.app.state.history.has_conversation(user_id, conversation_id):
                raise HTTPException(404, "Conversation not found.")
        with request.app.state.control.lock:
            default_template = request.app.state.control.default_template
        preferred_template = request.app.state.history.get_template(user_id) if user_id else None
        template_name = req.template if req.template is not None else (preferred_template or default_template)
        if template_name not in model_cfg["chat_templates"]:
            raise HTTPException(
                status_code=422,
                detail="template must name one of the configured approved templates.",
            )

        generation_cfg = svc.cfg["generation"]
        overrides = req.model_dump(
            include={
                "max_tokens",
                "temperature",
                "top_p",
                "repetition_penalty",
            },
            exclude_none=True,
        )
        sampling_settings = SamplingSettings.model_validate({
            key: overrides.get(key, generation_cfg[key])
            for key in SamplingSettings.model_fields
        }).model_dump()

        reasoning_effort = req.reasoning_effort or generation_cfg["reasoning_effort"]
        if reasoning_effort == "none":
            enable_thinking = False
        elif req.enable_thinking is not None:
            enable_thinking = req.enable_thinking
        elif req.reasoning_effort is not None:
            enable_thinking = True
        else:
            enable_thinking = generation_cfg["expose_thinking"]
        template_effort = "xhigh" if reasoning_effort == "high" else reasoning_effort

        prompt = request.app.state.prompt_renderer.render(
            [m.model_dump() for m in req.messages],
            template_name,
            add_generation_prompt=True,
            enable_thinking=enable_thinking,
            reasoning_effort=template_effort,
        )
        response_data = svc.generate(
            prompt,
            sampling_settings=sampling_settings,
        )
        
        # Extract text and finish_reason from response
        response_text = response_data["text"]
        finish_reason = response_data["finish_reason"]

        if conversation_id is not None:
            try:
                request.app.state.history.add_interaction(
                    user_id, conversation_id, [m.model_dump() for m in req.messages], response_text,
                    {
                        "model": model_cfg["name"], "template": template_name,
                        "generation": sampling_settings, "enable_thinking": enable_thinking,
                        "reasoning_effort": reasoning_effort, "template_effort": template_effort,
                    },
                )
            except ConversationNotFound:
                raise HTTPException(404, "Conversation not found.") from None

        return {
            "id": "chatcmpl-local",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": {
                        "role": "assistant",
                        "content": response_text
                    },
                    "finish_reason": finish_reason
                }
            ]
        }

    return app


app = create_app()
