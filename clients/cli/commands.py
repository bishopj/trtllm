from dataclasses import dataclass
from typing import Literal, Protocol


@dataclass(frozen=True)
class Command:
    action: Literal["status", "user_template", "admin_template", "admin_log_level"]
    argument: str | None = None


@dataclass(frozen=True)
class LiteralInput:
    text: str


class CommandParser(Protocol):
    def parse(self, text: str) -> Command | LiteralInput: ...


class SlashCommandParser:
    def parse(self, text: str) -> Command | LiteralInput:
        if text.startswith("////"):
            return LiteralInput(text[2:])
        if not text.startswith("//"):
            return LiteralInput(text)
        parts = text[2:].split()
        if parts == ["status"]:
            return Command("status")
        if len(parts) == 2 and parts[0] == "template":
            return Command("user_template", parts[1])
        if len(parts) == 3 and parts[:2] == ["admin", "template"]:
            return Command("admin_template", parts[2])
        if len(parts) == 3 and parts[:2] == ["admin", "log-level"]:
            return Command("admin_log_level", parts[2].upper())
        raise ValueError("Unknown or invalid command.")
