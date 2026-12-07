import logging
import re
from threading import RLock
from typing import Literal
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException, Request
from pydantic import BaseModel, ConfigDict, Field

from history_repository import ConversationNotFound, HistoryRepository

audit = logging.getLogger("trtllm.audit")
router = APIRouter(prefix="/control")
LogLevel = Literal["DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"]


class ControlState:
    def __init__(self, default_template: str):
        self.lock = RLock()
        self.default_template = default_template


def identity(value: str | None) -> str | None:
    if value is not None and not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,127}", value):
        raise HTTPException(422, "Invalid X-User-Id.")
    if value is not None and value.lower() == "anonymous":
        raise HTTPException(422, "Use a unique anonymous-UUID identity.")
    if value is not None and value.lower().startswith("anonymous-"):
        try:
            anonymous_id = UUID(value[10:])
        except ValueError:
            raise HTTPException(422, "Use a unique anonymous-UUID identity.") from None
        if value != f"anonymous-{anonymous_id}":
            raise HTTPException(422, "Use a canonical anonymous-UUID identity.")
    return value


def require_identity(value: str | None) -> str:
    user_id = identity(value)
    if user_id is None:
        raise HTTPException(400, "X-User-Id is required for stored state.")
    return user_id


def require_admin(value: str | None) -> str:
    user_id = identity(value)
    if user_id is None or user_id.lower().startswith("anonymous-") or user_id.lower() == "anonymous":
        audit.info("Administrative action denied")
        raise HTTPException(403, "Administrator rights required.")
    return user_id


def repository(request: Request) -> HistoryRepository:
    return request.app.state.history


def validate_template(request: Request, name: str) -> None:
    if name not in request.app.state.service.cfg["model"]["chat_templates"]:
        raise HTTPException(422, "template must name one of the configured approved templates.")


class StrictModel(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TemplateChange(StrictModel):
    template: str = Field(min_length=1, max_length=128)


class LogLevelChange(StrictModel):
    level: LogLevel


class ConversationCreate(StrictModel):
    type: Literal["chat"] = "chat"


class CommandCreate(StrictModel):
    command: str = Field(min_length=1, max_length=1024)
    outcome: Literal["success", "error"]
    conversation_id: UUID | None = None


class ConversationSummary(BaseModel):
    id: UUID
    type: str
    created_at: str


class Interaction(BaseModel):
    created_at: str
    messages: list[dict[str, str]]
    response: str
    metadata: dict


class ConversationDetail(ConversationSummary):
    interactions: list[Interaction]


class CommandRecord(BaseModel):
    id: UUID
    conversation_id: UUID | None
    created_at: str
    command: str
    outcome: Literal["success", "error"]


class Status(BaseModel):
    service: str
    model: str
    templates: list[str]
    default_template: str
    user_template: str | None
    log_level: LogLevel
    administrator: bool


@router.get("/status", response_model=Status)
def status(request: Request, x_user_id: str | None = Header(default=None)):
    user_id = identity(x_user_id)
    cfg = request.app.state.service.cfg
    state = request.app.state.control
    with state.lock:
        default = state.default_template
        level = logging.getLevelName(logging.getLogger("trtllm").level)
    return {
        "service": cfg["service"]["name"], "model": cfg["model"]["name"],
        "templates": list(cfg["model"]["chat_templates"]), "default_template": default,
        "user_template": repository(request).get_template(user_id) if user_id else None,
        "log_level": level,
        "administrator": bool(user_id and user_id.lower() != "anonymous"
                              and not user_id.lower().startswith("anonymous-")),
    }


@router.put("/template", response_model=TemplateChange)
def set_default_template(change: TemplateChange, request: Request, x_user_id: str | None = Header(default=None)):
    require_admin(x_user_id)
    validate_template(request, change.template)
    with request.app.state.control.lock:
        request.app.state.control.default_template = change.template
    audit.info("Administrative template changed")
    return change


@router.put("/log-level", response_model=LogLevelChange)
def set_log_level(change: LogLevelChange, request: Request, x_user_id: str | None = Header(default=None)):
    require_admin(x_user_id)
    with request.app.state.control.lock:
        logging.getLogger("trtllm").setLevel(change.level)
    audit.info("Administrative log level changed")
    return change


@router.put("/preferences/template", response_model=TemplateChange)
def set_user_template(change: TemplateChange, request: Request, x_user_id: str | None = Header(default=None)):
    user_id = require_identity(x_user_id)
    validate_template(request, change.template)
    repository(request).set_template(user_id, change.template)
    return change


@router.post("/conversations", response_model=ConversationSummary, status_code=201)
def create_conversation(body: ConversationCreate, request: Request, x_user_id: str | None = Header(default=None)):
    return repository(request).create_conversation(require_identity(x_user_id), body.type)


@router.get("/conversations", response_model=list[ConversationSummary])
def list_conversations(request: Request, x_user_id: str | None = Header(default=None)):
    return repository(request).list_conversations(require_identity(x_user_id))


@router.get("/conversations/{conversation_id}", response_model=ConversationDetail)
def get_conversation(conversation_id: UUID, request: Request, x_user_id: str | None = Header(default=None)):
    result = repository(request).get_conversation(require_identity(x_user_id), str(conversation_id))
    if result is None:
        raise HTTPException(404, "Conversation not found.")
    return result


@router.delete("/conversations/{conversation_id}", status_code=204)
def delete_conversation(conversation_id: UUID, request: Request, x_user_id: str | None = Header(default=None)):
    if not repository(request).delete_conversation(require_identity(x_user_id), str(conversation_id)):
        raise HTTPException(404, "Conversation not found.")


@router.post("/commands", response_model=CommandRecord, status_code=201)
def record_command(body: CommandCreate, request: Request, x_user_id: str | None = Header(default=None)):
    try:
        return repository(request).add_command(
            require_identity(x_user_id), str(body.conversation_id) if body.conversation_id else None,
            body.command, body.outcome,
        )
    except ConversationNotFound:
        raise HTTPException(404, "Conversation not found.") from None


@router.get("/commands", response_model=list[CommandRecord])
def list_commands(request: Request, x_user_id: str | None = Header(default=None)):
    return repository(request).list_commands(require_identity(x_user_id))
