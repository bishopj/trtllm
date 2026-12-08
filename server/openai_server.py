import json
import logging
import os
import re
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


class ToolDefinition(BaseModel):
    """OpenAI tool definition format."""
    type: Literal["function"]
    function: dict[str, Any]


class ToolCall(BaseModel):
    """Parsed tool call from response."""
    id: str
    type: Literal["function"] = "function"
    function: dict[str, str]  # name and arguments


def parse_tool_calls(response_text: str) -> list[ToolCall]:
    """
    Extract tool calls from response text.
    
    Expects format:
    <tool_call>
    <function=function_name>
    <parameter=param_name>value</parameter>
    ...
    </function>
    </tool_call>
    
    Or simplified format without parameters.
    """
    tool_calls = []
    call_id = 0
    
    # Match <tool_call>...</tool_call> blocks
    pattern = r'<tool_call>\s*(.*?)\s*</tool_call>'
    matches = re.finditer(pattern, response_text, re.DOTALL)
    
    for match in matches:
        content = match.group(1).strip()
        
        # Extract function name
        func_match = re.search(r'<function=([^>]+)>', content)
        if not func_match:
            continue
        
        func_name = func_match.group(1).strip()
        
        # Extract parameters
        parameters = {}
        param_pattern = r'<parameter=([^>]+)>\s*(.*?)\s*</parameter>'
        param_matches = re.finditer(param_pattern, content, re.DOTALL)
        
        for param_match in param_matches:
            param_name = param_match.group(1).strip()
            param_value = param_match.group(2).strip()
            parameters[param_name] = param_value
        
        # Build arguments JSON
        try:
            arguments_json = json.dumps(parameters)
        except (TypeError, ValueError):
            arguments_json = json.dumps({})
        
        tool_calls.append(ToolCall(
            id=f"call_{call_id}",
            type="function",
            function={
                "name": func_name,
                "arguments": arguments_json
            }
        ))
        call_id += 1
    
    return tool_calls


def extract_content_without_tool_calls(response_text: str) -> str:
    """Remove tool call blocks from response text, preserving other content."""
    pattern = r'<tool_call>\s*.*?\s*</tool_call>'
    result = re.sub(pattern, '', response_text, flags=re.DOTALL).strip()
    return result if result else None



class ChatCompletionRequest(SamplingOverrides):
    model_config = ConfigDict(extra="forbid")
    
    model: str | None = None
    messages: list[Message] = Field(min_length=1)
    template: str | None = None
    enable_thinking: StrictBool | None = None
    reasoning_effort: ReasoningEffort | None = None
    tools: list[ToolDefinition] | None = None
    tool_choice: Literal["auto", "none"] | str | None = None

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
        
        # Validate tool_choice if tools are provided
        if self.tools and self.tool_choice:
            if self.tool_choice not in ("auto", "none"):
                # Check if it's a valid function name
                valid_names = {tool.function.get("name") for tool in self.tools}
                if self.tool_choice not in valid_names:
                    raise ValueError(
                        f"tool_choice '{self.tool_choice}' does not match any tool name."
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

        # Convert tool definitions to dict format for template
        tools_for_template = None
        if req.tools:
            tools_for_template = [tool.model_dump() for tool in req.tools]

        prompt = request.app.state.prompt_renderer.render(
            [m.model_dump() for m in req.messages],
            template_name,
            add_generation_prompt=True,
            enable_thinking=enable_thinking,
            reasoning_effort=template_effort,
            tools=tools_for_template,
        )
        response_data = svc.generate(
            prompt,
            sampling_settings=sampling_settings,
        )
        
        # Extract text and finish_reason from response
        response_text = response_data["text"]
        finish_reason = response_data["finish_reason"]
        
        # Parse tool calls from response
        tool_calls_list = parse_tool_calls(response_text)
        
        # Extract content without tool call markers
        content = extract_content_without_tool_calls(response_text)
        
        # Set finish_reason to "tool_calls" if tool calls were detected
        if tool_calls_list:
            finish_reason = "tool_calls"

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

        # Build response message
        message: dict[str, Any] = {
            "role": "assistant",
        }
        
        # Add content if present (may be None if only tool calls)
        if content:
            message["content"] = content
        else:
            message["content"] = None
        
        # Add tool_calls if present
        if tool_calls_list:
            message["tool_calls"] = [tc.model_dump() for tc in tool_calls_list]

        return {
            "id": "chatcmpl-local",
            "object": "chat.completion",
            "choices": [
                {
                    "index": 0,
                    "message": message,
                    "finish_reason": finish_reason
                }
            ]
        }

    return app


app = create_app()
