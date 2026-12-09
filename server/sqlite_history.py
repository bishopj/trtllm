import json
import os
import sqlite3
from contextlib import closing, contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Generator
from uuid import uuid4

from history_repository import ConversationNotFound
from db_migrations import MigrationManager


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


class SQLiteHistoryRepository:
    def __init__(self, path: str):
        self.path = path
        directory = Path(path).parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass
        else:
            os.close(fd)
        
        # Initialize database schema (creates tables if needed)
        with self._connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL,
                    created_at TEXT NOT NULL, UNIQUE (id, user_id)
                );
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY, conversation_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, created_at TEXT NOT NULL,
                    messages TEXT NOT NULL, response TEXT NOT NULL, metadata TEXT NOT NULL,
                    FOREIGN KEY (conversation_id, user_id)
                        REFERENCES conversations(id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS commands (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, conversation_id TEXT,
                    created_at TEXT NOT NULL, command TEXT NOT NULL, outcome TEXT NOT NULL,
                    FOREIGN KEY (conversation_id, user_id)
                        REFERENCES conversations(id, user_id) ON DELETE CASCADE
                );
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY, template TEXT NOT NULL
                );
            """)
        
        # Apply any pending migrations (Phase 3A: multimodal support)
        migration_manager = MigrationManager(path)
        migration_manager.apply_migrations()

    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        with closing(sqlite3.connect(self.path, timeout=30)) as db:
            db.row_factory = sqlite3.Row
            db.execute("PRAGMA foreign_keys = ON")
            with db:
                yield db

    def create_conversation(self, user_id: str, kind: str) -> dict[str, Any]:
        result = {"id": str(uuid4()), "type": kind, "created_at": _now()}
        with self._connection() as db:
            db.execute(
                "INSERT INTO conversations VALUES (?, ?, ?, ?)",
                (result["id"], user_id, kind, result["created_at"]),
            )
        return result

    def list_conversations(self, user_id: str) -> list[dict[str, Any]]:
        with self._connection() as db:
            rows = db.execute(
                "SELECT id, kind AS type, created_at FROM conversations "
                "WHERE user_id = ? ORDER BY created_at, id", (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def has_conversation(self, user_id: str, conversation_id: str) -> bool:
        with self._connection() as db:
            return db.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone() is not None

    def get_conversation(self, user_id: str, conversation_id: str) -> dict[str, Any] | None:
        with self._connection() as db:
            row = db.execute(
                "SELECT id, kind AS type, created_at FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone()
            if row is None:
                return None
            rows = db.execute(
                """SELECT created_at, messages, response, metadata, content_blocks, has_images, image_count 
                   FROM interactions 
                   WHERE conversation_id = ? AND user_id = ? ORDER BY id""",
                (conversation_id, user_id),
            ).fetchall()
        result = dict(row)
        result["interactions"] = []
        
        for r in rows:
            interaction = {
                "created_at": r["created_at"],
                "messages": json.loads(r["messages"]),
                "response": r["response"],
                "metadata": json.loads(r["metadata"]),
                "has_images": bool(r["has_images"]),
                "image_count": r["image_count"] or 0,
            }
            
            # Include content_blocks if present (Phase 3A multimodal support)
            if r["content_blocks"]:
                interaction["content_blocks"] = json.loads(r["content_blocks"])
            
            result["interactions"].append(interaction)
        
        return result

    def delete_conversation(self, user_id: str, conversation_id: str) -> bool:
        with self._connection() as db:
            cursor = db.execute(
                "DELETE FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            )
            return cursor.rowcount == 1

    def add_interaction(
        self, user_id: str, conversation_id: str, messages: list[dict[str, Any]],
        response: str, metadata: dict[str, Any], content_blocks: list[dict[str, Any]] | None = None,
    ) -> None:
        """
        Add interaction to conversation with optional multimodal content blocks.
        
        Args:
            user_id: User identifier
            conversation_id: Conversation identifier
            messages: List of message dicts (kept for backward compatibility)
            response: LLM response text
            metadata: Interaction metadata
            content_blocks: Optional structured content (Phase 3A: images + text)
        """
        with self._connection() as db:
            # Analyze content blocks for image tracking
            has_images = False
            image_count = 0
            
            if content_blocks:
                for block in content_blocks:
                    if block.get('type') == 'image_url' or 'image_url' in block:
                        has_images = True
                        image_count += 1
            
            # Insert interaction with multimodal support
            cursor = db.execute(
                """INSERT INTO interactions 
                   (conversation_id, user_id, created_at, messages, response, metadata, 
                    content_blocks, has_images, image_count) 
                   SELECT id, user_id, ?, ?, ?, ?, ?, ?, ? 
                   FROM conversations WHERE id = ? AND user_id = ?""",
                (
                    _now(),
                    json.dumps(messages),
                    response,
                    json.dumps(metadata),
                    json.dumps(content_blocks) if content_blocks else None,
                    has_images,
                    image_count,
                    conversation_id,
                    user_id
                ),
            )
            if cursor.rowcount != 1:
                raise ConversationNotFound

    def add_command(
        self, user_id: str, conversation_id: str | None, command: str, outcome: str,
    ) -> dict[str, Any]:
        result = {"id": str(uuid4()), "conversation_id": conversation_id,
                  "created_at": _now(), "command": command, "outcome": outcome}
        with self._connection() as db:
            if conversation_id is not None and db.execute(
                "SELECT 1 FROM conversations WHERE id = ? AND user_id = ?",
                (conversation_id, user_id),
            ).fetchone() is None:
                raise ConversationNotFound
            db.execute(
                "INSERT INTO commands VALUES (?, ?, ?, ?, ?, ?)",
                (result["id"], user_id, conversation_id, result["created_at"], command, outcome),
            )
        return result

    def list_commands(self, user_id: str) -> list[dict[str, Any]]:
        with self._connection() as db:
            rows = db.execute(
                "SELECT id, conversation_id, created_at, command, outcome FROM commands "
                "WHERE user_id = ? ORDER BY created_at, id", (user_id,),
            ).fetchall()
        return [dict(row) for row in rows]

    def get_template(self, user_id: str) -> str | None:
        with self._connection() as db:
            row = db.execute("SELECT template FROM user_preferences WHERE user_id = ?", (user_id,)).fetchone()
        return row["template"] if row else None

    def set_template(self, user_id: str, template: str) -> None:
        with self._connection() as db:
            db.execute(
                "INSERT INTO user_preferences (user_id, template) VALUES (?, ?) "
                "ON CONFLICT(user_id) DO UPDATE SET template = excluded.template",
                (user_id, template),
            )
