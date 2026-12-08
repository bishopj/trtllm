import os
import tempfile
from pathlib import Path
from uuid import uuid4
from typing import Optional


def load_user_id(configured: Optional[str], data_dir: str) -> str:
    if configured:
        return configured
    directory = Path(data_dir)
    directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    path = directory / "anonymous-user-id"
    if not path.exists():
        fd, temporary = tempfile.mkstemp(prefix=".anonymous-", dir=directory, text=True)
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as stream:
                stream.write(f"anonymous-{uuid4()}\n")
            try:
                os.link(temporary, path)
            except FileExistsError:
                pass
        finally:
            os.unlink(temporary)
    value = path.read_text(encoding="utf-8").strip()
    if not value.startswith("anonymous-"):
        raise ValueError("Invalid persisted anonymous identity.")
    return value
