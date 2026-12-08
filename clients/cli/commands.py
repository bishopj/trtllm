from dataclasses import dataclass
from typing import Literal, Protocol, Optional, Union


@dataclass(frozen=True)
class Command:
    action: Literal[
        "status", 
        "user_template", 
        "admin_template", 
        "admin_log_level",
        "tool_result",
        "pp_on",
        "pp_off"
    ]
    argument: Optional[str] = None
    extra: Optional[dict] = None


@dataclass(frozen=True)
class LiteralInput:
    text: str


class CommandParser(Protocol):
    def parse(self, text: str) -> Union[Command, LiteralInput]: ...


class SlashCommandParser:
    def parse(self, text: str) -> Union[Command, LiteralInput]:
        if text.startswith("////"):
            return LiteralInput(text[2:])
        if not text.startswith("//"):
            return LiteralInput(text)
        parts = text[2:].split(maxsplit=2)
        
        if parts == ["status"]:
            return Command("status")
        
        if len(parts) == 2 and parts[0] == "template":
            return Command("user_template", parts[1])
        
        if len(parts) == 3 and parts[:2] == ["admin", "template"]:
            return Command("admin_template", parts[2])
        
        if len(parts) == 3 and parts[:2] == ["admin", "log-level"]:
            return Command("admin_log_level", parts[2].upper())
        
        if len(parts) >= 2 and parts[0] == "tool_result":
            # Format: //tool_result <call_id> [<result_content...>]
            call_id = parts[1]
            result_content = parts[2] if len(parts) > 2 else ""
            return Command("tool_result", call_id, {"content": result_content})
        
        if len(parts) == 2 and parts[0] == "pp" and parts[1] == "on":
            return Command("pp_on")
        
        if len(parts) == 2 and parts[0] == "pp" and parts[1] == "off":
            return Command("pp_off")
        
        raise ValueError("Unknown or invalid command.")

