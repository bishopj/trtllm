from dataclasses import dataclass
import re
import shlex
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
        "pp_off",
        "image",
        "new_chat",
        "history_images_on",
        "history_images_off"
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
        parts = text[2:].split(maxsplit=1)
        
        if parts == ["status"]:
            return Command("status")
        
        if parts == ["new-chat"]:
            return Command("new_chat")

        if len(parts) == 2 and parts[0] == "history-images" and parts[1] in ("on", "off"):
            return Command(f"history_images_{parts[1]}")

        if len(parts) >= 2 and parts[0] == "template":
            # Format: //template NAME
            remaining = parts[1].split(maxsplit=1)
            return Command("user_template", remaining[0])
        
        if len(parts) >= 2 and parts[0] == "admin":
            admin_parts = parts[1].split(maxsplit=1)
            if len(admin_parts) >= 2 and admin_parts[0] == "template":
                return Command("admin_template", admin_parts[1])
            if len(admin_parts) >= 2 and admin_parts[0] == "log-level":
                return Command("admin_log_level", admin_parts[1].upper())
        
        if len(parts) >= 2 and parts[0] == "tool_result":
            # Format: //tool_result <call_id> [<result_content...>]
            tool_parts = parts[1].split(maxsplit=1)
            call_id = tool_parts[0]
            result_content = tool_parts[1] if len(tool_parts) > 1 else ""
            return Command("tool_result", call_id, {"content": result_content})
        
        if len(parts) >= 2 and parts[0] == "pp":
            pp_parts = parts[1].split(maxsplit=1)
            if pp_parts[0] == "on":
                return Command("pp_on")
            if pp_parts[0] == "off":
                return Command("pp_off")
        
        if len(parts) >= 2 and parts[0] == "image":
            separator = re.search(r"(?<!\S)--(?=\s|$)", parts[1])
            if separator:
                question = parts[1][:separator.start()].strip()
                paths = shlex.split(parts[1][separator.end():])
                if not paths or any(not path for path in paths):
                    raise ValueError("At least one image path is required after --.")
                return Command("image", question, {"paths": paths})

            # Preserve the original single-image syntax.
            remaining = parts[1].split()
            if len(remaining) >= 2:
                image_path = remaining[-1]
                question = " ".join(remaining[:-1])
                return Command("image", question, {"path": image_path})
            elif len(remaining) == 1:
                # Only image path given, no question
                return Command("image", "", {"path": remaining[0]})
        
        raise ValueError("Unknown or invalid command.")

