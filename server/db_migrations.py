"""
Database migrations for TRT-LLM server.

Handles schema changes in a backward-compatible way with rollback support.
"""

import sqlite3
import json
import logging
from pathlib import Path
from typing import Generator
from contextlib import contextmanager
from datetime import datetime, timezone

logger = logging.getLogger("trtllm.migrations")


class Migration:
    """Base class for database migrations."""
    
    name: str
    version: int
    description: str
    
    def up(self, db: sqlite3.Connection) -> None:
        """Apply migration (schema change)."""
        raise NotImplementedError
    
    def down(self, db: sqlite3.Connection) -> None:
        """Rollback migration (restore previous schema)."""
        raise NotImplementedError


class Migration001_AddMultimodalSupport(Migration):
    """
    Migration 001: Add multimodal content support to interactions table.
    
    Phase 3A: Image Input Support
    
    Changes:
    - Add `content_blocks` JSON column to store structured content (text + images)
    - Add `has_images` BOOLEAN flag for quick filtering
    - Add `image_count` INTEGER to count images per interaction
    
    Backward Compatibility:
    - Existing `messages` column unchanged (still stored as TEXT JSON)
    - New columns are NULLABLE (NULL = text-only message)
    - Migration script can be safely applied multiple times
    - No existing data modification
    """
    
    name = "add_multimodal_support"
    version = 1
    description = "Add multimodal content support (Phase 3A image input)"
    
    def up(self, db: sqlite3.Connection) -> None:
        """Add columns for multimodal support."""
        logger.info(f"Applying migration {self.version}: {self.description}")
        
        # Check if columns already exist (idempotent)
        cursor = db.cursor()
        cursor.execute("PRAGMA table_info(interactions)")
        columns = {row[1] for row in cursor.fetchall()}
        
        # Add content_blocks column if not exists
        if 'content_blocks' not in columns:
            logger.debug("Adding content_blocks column")
            db.execute("""
                ALTER TABLE interactions 
                ADD COLUMN content_blocks JSON DEFAULT NULL
            """)
        
        # Add has_images column if not exists
        if 'has_images' not in columns:
            logger.debug("Adding has_images column")
            db.execute("""
                ALTER TABLE interactions 
                ADD COLUMN has_images BOOLEAN DEFAULT FALSE
            """)
        
        # Add image_count column if not exists
        if 'image_count' not in columns:
            logger.debug("Adding image_count column")
            db.execute("""
                ALTER TABLE interactions 
                ADD COLUMN image_count INTEGER DEFAULT 0
            """)
        
        # Create indexes for performance
        logger.debug("Creating indexes for multimodal support")
        try:
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_interactions_has_images 
                ON interactions(conversation_id, has_images) 
                WHERE has_images = TRUE
            """)
        except sqlite3.OperationalError as e:
            # Index might already exist, that's OK
            logger.debug(f"Index creation note: {e}")
        
        try:
            db.execute("""
                CREATE INDEX IF NOT EXISTS idx_interactions_image_count 
                ON interactions(conversation_id, image_count) 
                WHERE image_count > 0
            """)
        except sqlite3.OperationalError as e:
            logger.debug(f"Index creation note: {e}")
        
        db.commit()
        logger.info(f"Migration {self.version} applied successfully")
    
    def down(self, db: sqlite3.Connection) -> None:
        """Remove multimodal support columns (rollback)."""
        logger.warning(f"Rolling back migration {self.version}")
        
        cursor = db.cursor()
        cursor.execute("PRAGMA table_info(interactions)")
        columns = {row[1] for row in cursor.fetchall()}
        
        # Drop columns if they exist
        # Note: SQLite doesn't support DROP COLUMN in older versions
        # We'll use a schema rebuild approach for compatibility
        
        if any(col in columns for col in ['content_blocks', 'has_images', 'image_count']):
            logger.debug("Rebuilding interactions table without multimodal columns")
            
            # Create backup
            db.execute("ALTER TABLE interactions RENAME TO interactions_backup")
            
            # Recreate original schema
            db.execute("""
                CREATE TABLE interactions (
                    id INTEGER PRIMARY KEY,
                    conversation_id TEXT NOT NULL,
                    user_id TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    messages TEXT NOT NULL,
                    response TEXT NOT NULL,
                    metadata TEXT NOT NULL,
                    FOREIGN KEY (conversation_id, user_id)
                        REFERENCES conversations(id, user_id) ON DELETE CASCADE
                )
            """)
            
            # Copy data back (excluding new columns)
            db.execute("""
                INSERT INTO interactions (id, conversation_id, user_id, created_at, messages, response, metadata)
                SELECT id, conversation_id, user_id, created_at, messages, response, metadata
                FROM interactions_backup
            """)
            
            # Drop backup
            db.execute("DROP TABLE interactions_backup")
            
            # Drop indexes
            try:
                db.execute("DROP INDEX IF EXISTS idx_interactions_has_images")
                db.execute("DROP INDEX IF EXISTS idx_interactions_image_count")
            except sqlite3.OperationalError:
                pass
        
        db.commit()
        logger.info(f"Migration {self.version} rolled back successfully")


class MigrationManager:
    """Manage database migrations."""
    
    # Registry of all migrations in order
    MIGRATIONS = [
        Migration001_AddMultimodalSupport(),
    ]
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._ensure_migration_table()
    
    @contextmanager
    def _connection(self) -> Generator[sqlite3.Connection, None, None]:
        """Get database connection with proper setup."""
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON")
        try:
            yield conn
        finally:
            conn.close()
    
    def _ensure_migration_table(self) -> None:
        """Create migrations tracking table if not exists."""
        with self._connection() as db:
            # Ensure base tables exist first
            db.execute("""
                CREATE TABLE IF NOT EXISTS conversations (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, kind TEXT NOT NULL,
                    created_at TEXT NOT NULL, UNIQUE (id, user_id)
                )
            """)
            
            db.execute("""
                CREATE TABLE IF NOT EXISTS interactions (
                    id INTEGER PRIMARY KEY, conversation_id TEXT NOT NULL,
                    user_id TEXT NOT NULL, created_at TEXT NOT NULL,
                    messages TEXT NOT NULL, response TEXT NOT NULL, metadata TEXT NOT NULL,
                    FOREIGN KEY (conversation_id, user_id)
                        REFERENCES conversations(id, user_id) ON DELETE CASCADE
                )
            """)
            
            db.execute("""
                CREATE TABLE IF NOT EXISTS commands (
                    id TEXT PRIMARY KEY, user_id TEXT NOT NULL, conversation_id TEXT,
                    created_at TEXT NOT NULL, command TEXT NOT NULL, outcome TEXT NOT NULL,
                    FOREIGN KEY (conversation_id, user_id)
                        REFERENCES conversations(id, user_id) ON DELETE CASCADE
                )
            """)
            
            db.execute("""
                CREATE TABLE IF NOT EXISTS user_preferences (
                    user_id TEXT PRIMARY KEY, template TEXT NOT NULL
                )
            """)
            
            # Create migrations tracking table
            db.execute("""
                CREATE TABLE IF NOT EXISTS schema_migrations (
                    id INTEGER PRIMARY KEY,
                    name TEXT NOT NULL UNIQUE,
                    version INTEGER NOT NULL UNIQUE,
                    applied_at TEXT NOT NULL,
                    description TEXT
                )
            """)
            db.commit()
    
    def get_applied_migrations(self) -> set[int]:
        """Get set of applied migration versions."""
        with self._connection() as db:
            cursor = db.execute("SELECT version FROM schema_migrations")
            return {row[0] for row in cursor.fetchall()}
    
    def apply_migrations(self) -> None:
        """Apply all pending migrations in order."""
        applied = self.get_applied_migrations()
        
        with self._connection() as db:
            for migration in self.MIGRATIONS:
                if migration.version not in applied:
                    logger.info(f"Applying migration {migration.version}: {migration.name}")
                    
                    try:
                        migration.up(db)
                        
                        # Record in tracking table
                        db.execute("""
                            INSERT INTO schema_migrations (name, version, applied_at, description)
                            VALUES (?, ?, ?, ?)
                        """, (
                            migration.name,
                            migration.version,
                            datetime.now(timezone.utc).isoformat(),
                            migration.description
                        ))
                        db.commit()
                        
                        logger.info(f"Migration {migration.version} completed successfully")
                    
                    except Exception as e:
                        logger.error(f"Migration {migration.version} failed: {e}")
                        db.rollback()
                        raise
                
                else:
                    logger.debug(f"Migration {migration.version} already applied, skipping")
    
    def rollback_migration(self, version: int) -> None:
        """Rollback a specific migration."""
        applied = self.get_applied_migrations()
        
        if version not in applied:
            raise ValueError(f"Migration {version} has not been applied")
        
        # Find migration
        migration = next((m for m in self.MIGRATIONS if m.version == version), None)
        if not migration:
            raise ValueError(f"Migration {version} not found in registry")
        
        with self._connection() as db:
            try:
                logger.warning(f"Rolling back migration {version}: {migration.name}")
                migration.down(db)
                
                # Remove from tracking table
                db.execute("DELETE FROM schema_migrations WHERE version = ?", (version,))
                db.commit()
                
                logger.info(f"Migration {version} rolled back successfully")
            
            except Exception as e:
                logger.error(f"Rollback of migration {version} failed: {e}")
                db.rollback()
                raise
    
    def status(self) -> dict:
        """Get migration status."""
        applied = self.get_applied_migrations()
        
        return {
            "applied_count": len(applied),
            "total_migrations": len(self.MIGRATIONS),
            "applied_versions": sorted(applied),
            "pending_versions": sorted(m.version for m in self.MIGRATIONS if m.version not in applied),
            "migrations": [
                {
                    "version": m.version,
                    "name": m.name,
                    "description": m.description,
                    "applied": m.version in applied
                }
                for m in self.MIGRATIONS
            ]
        }


def run_migrations(db_path: str) -> None:
    """
    Main entry point for running migrations.
    
    Usage:
        from db_migrations import run_migrations
        run_migrations('/path/to/database.db')
    """
    manager = MigrationManager(db_path)
    
    logger.info("=" * 70)
    logger.info("Database Migration Runner")
    logger.info("=" * 70)
    
    # Show current status
    status = manager.status()
    logger.info(f"\nMigration Status:")
    logger.info(f"  Applied: {status['applied_count']}/{status['total_migrations']}")
    logger.info(f"  Pending: {len(status['pending_versions'])}")
    
    if status['pending_versions']:
        logger.info(f"\nPending migrations: {status['pending_versions']}")
        logger.info("\nApplying pending migrations...")
        manager.apply_migrations()
        
        # Show updated status
        status = manager.status()
        logger.info(f"\nMigration Status After Apply:")
        logger.info(f"  Applied: {status['applied_count']}/{status['total_migrations']}")
        logger.info(f"  Pending: {len(status['pending_versions'])}")
        logger.info("\n✅ All migrations completed successfully")
    else:
        logger.info("\n✅ Database is up to date")
    
    logger.info("=" * 70 + "\n")


if __name__ == "__main__":
    import sys
    
    # Configure logging
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s | %(levelname)-8s | %(name)-20s | %(message)s'
    )
    
    # Run migrations on default database
    db_path = "/workspace/trtllm/data/server/trtllm.db"
    
    if len(sys.argv) > 1:
        # Support custom database path
        db_path = sys.argv[1]
    
    run_migrations(db_path)
