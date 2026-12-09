"""
Tests for database schema and multimodal support.

Tests cover:
- Migration application and rollback
- Backward compatibility
- Content blocks storage and retrieval
- Image tracking (has_images, image_count flags)
"""

import json
import pytest
import sys
import tempfile
from pathlib import Path

# Add server directory to path
sys.path.insert(0, str(Path(__file__).parent.parent / "server"))

from db_migrations import MigrationManager, Migration001_AddMultimodalSupport
from sqlite_history import SQLiteHistoryRepository


class TestMigrations:
    """Test database migration system."""
    
    @pytest.fixture
    def temp_db(self):
        """Create temporary test database."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
            path = f.name
        yield path
        Path(path).unlink(missing_ok=True)
    
    def test_migration_001_creates_columns(self, temp_db):
        """Test that migration 001 creates multimodal columns."""
        # Create database with initial schema
        repo = SQLiteHistoryRepository(temp_db)
        
        # Verify columns exist
        import sqlite3
        conn = sqlite3.connect(temp_db)
        cursor = conn.cursor()
        cursor.execute("PRAGMA table_info(interactions)")
        columns = {row[1] for row in cursor.fetchall()}
        
        assert 'content_blocks' in columns
        assert 'has_images' in columns
        assert 'image_count' in columns
        
        conn.close()
    
    def test_migration_idempotent(self, temp_db):
        """Test that migration can be applied multiple times safely."""
        manager = MigrationManager(temp_db)
        
        # Apply migrations twice
        manager.apply_migrations()
        status1 = manager.status()
        
        manager.apply_migrations()
        status2 = manager.status()
        
        # Should be idempotent
        assert status1['applied_versions'] == status2['applied_versions']
        assert len(status1['pending_versions']) == 0
        assert len(status2['pending_versions']) == 0
    
    def test_migration_tracking(self, temp_db):
        """Test that migrations are tracked in schema_migrations table."""
        manager = MigrationManager(temp_db)
        manager.apply_migrations()
        
        status = manager.status()
        assert status['applied_count'] == 1
        assert 1 in status['applied_versions']
        assert len(status['migrations']) == 1
        assert status['migrations'][0]['version'] == 1
        assert status['migrations'][0]['applied'] is True


class TestBackwardCompatibility:
    """Test backward compatibility with existing data."""
    
    @pytest.fixture
    def db_with_data(self):
        """Create database with existing conversations and interactions."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
            path = f.name
        
        # Create repo and add test data
        repo = SQLiteHistoryRepository(path)
        
        # Create conversation
        conv = repo.create_conversation("test_user", "chat")
        conversation_id = conv["id"]
        
        # Add text-only interaction
        messages = [{"role": "user", "content": "Hello"}]
        response = "Hi there!"
        metadata = {"model": "qwen38"}
        repo.add_interaction("test_user", conversation_id, messages, response, metadata)
        
        yield path, repo, conversation_id
        Path(path).unlink(missing_ok=True)
    
    def test_text_only_messages_not_affected(self, db_with_data):
        """Test that existing text-only messages are unaffected by migration."""
        path, repo, conversation_id = db_with_data
        
        # Retrieve conversation
        conv = repo.get_conversation("test_user", conversation_id)
        
        assert len(conv["interactions"]) == 1
        interaction = conv["interactions"][0]
        
        # Verify backward compatibility
        assert interaction["messages"][0]["role"] == "user"
        assert interaction["messages"][0]["content"] == "Hello"
        assert interaction["response"] == "Hi there!"
        
        # New fields should have default values
        assert interaction["has_images"] is False
        assert interaction["image_count"] == 0
        assert "content_blocks" not in interaction or interaction.get("content_blocks") is None
    
    def test_text_query_still_works(self, db_with_data):
        """Test that existing query code still works."""
        path, repo, conversation_id = db_with_data
        
        # List conversations should work
        convs = repo.list_conversations("test_user")
        assert len(convs) >= 1
        assert any(c["id"] == conversation_id for c in convs)
        
        # Has conversation should work
        assert repo.has_conversation("test_user", conversation_id) is True
        
        # Get conversation should work
        conv = repo.get_conversation("test_user", conversation_id)
        assert conv is not None
        assert len(conv["interactions"]) == 1


class TestMultimodalSupport:
    """Test new multimodal functionality."""
    
    @pytest.fixture
    def repo_with_migration(self):
        """Create repository with migrations applied."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
            path = f.name
        
        repo = SQLiteHistoryRepository(path)
        
        yield path, repo
        Path(path).unlink(missing_ok=True)
    
    def test_add_interaction_with_content_blocks(self, repo_with_migration):
        """Test adding interaction with multimodal content blocks."""
        path, repo = repo_with_migration
        
        # Create conversation
        conv = repo.create_conversation("test_user", "chat")
        conversation_id = conv["id"]
        
        # Create content blocks with image
        content_blocks = [
            {"type": "text", "text": "What is in this image?"},
            {
                "type": "image_url",
                "image_url": {"url": "data:image/jpeg;base64,/9j/4AAQSkZJRg..."}
            }
        ]
        
        # Add interaction with content blocks
        messages = [{"role": "user", "content": "What is in this image?"}]
        response = "This is a photo of a cat."
        metadata = {"model": "qwen38"}
        
        repo.add_interaction(
            "test_user", conversation_id, messages, response, metadata,
            content_blocks=content_blocks
        )
        
        # Retrieve and verify
        retrieved = repo.get_conversation("test_user", conversation_id)
        interaction = retrieved["interactions"][0]
        
        assert interaction["has_images"] is True
        assert interaction["image_count"] == 1
        assert "content_blocks" in interaction
        assert interaction["content_blocks"][1]["type"] == "image_url"
    
    def test_image_count_tracking(self, repo_with_migration):
        """Test that image count is correctly tracked."""
        path, repo = repo_with_migration
        
        conv = repo.create_conversation("test_user", "chat")
        conversation_id = conv["id"]
        
        # Test: 1 image
        content_blocks_1 = [
            {"type": "text", "text": "Single image"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,...1"}}
        ]
        repo.add_interaction("test_user", conversation_id, [], "Response", {}, 
                           content_blocks=content_blocks_1)
        
        retrieved = repo.get_conversation("test_user", conversation_id)
        assert retrieved["interactions"][0]["image_count"] == 1
        
        # Test: Multiple images (Phase 3B support)
        content_blocks_2 = [
            {"type": "text", "text": "Multiple images"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,...2"}},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,...3"}}
        ]
        repo.add_interaction("test_user", conversation_id, [], "Response", {}, 
                           content_blocks=content_blocks_2)
        
        retrieved = repo.get_conversation("test_user", conversation_id)
        assert retrieved["interactions"][1]["image_count"] == 2
    
    def test_content_blocks_json_serialization(self, repo_with_migration):
        """Test that content blocks are properly JSON serialized."""
        path, repo = repo_with_migration
        
        conv = repo.create_conversation("test_user", "chat")
        conversation_id = conv["id"]
        
        # Create complex content blocks
        content_blocks = [
            {
                "type": "text",
                "text": "What about this image with metadata?"
            },
            {
                "type": "image_url",
                "image_url": {
                    "url": "data:image/png;base64,iVBORw0KGgoAAAANS..."
                },
                "image_metadata": {
                    "filename": "test.png",
                    "size": 12345,
                    "dimensions": [1920, 1080]
                }
            }
        ]
        
        repo.add_interaction("test_user", conversation_id, [], "Response", {}, 
                           content_blocks=content_blocks)
        
        retrieved = repo.get_conversation("test_user", conversation_id)
        retrieved_blocks = retrieved["interactions"][0]["content_blocks"]
        
        # Verify JSON was properly deserialized
        assert isinstance(retrieved_blocks, list)
        assert retrieved_blocks[1]["image_metadata"]["filename"] == "test.png"
        assert retrieved_blocks[1]["image_metadata"]["dimensions"] == [1920, 1080]
    
    def test_has_images_flag(self, repo_with_migration):
        """Test has_images flag is set correctly."""
        path, repo = repo_with_migration
        
        conv = repo.create_conversation("test_user", "chat")
        conversation_id = conv["id"]
        
        # Text-only: has_images should be False
        repo.add_interaction("test_user", conversation_id, [], "Text response", {}, 
                           content_blocks=None)
        
        # With image: has_images should be True
        content_blocks = [
            {"type": "text", "text": "Image question"},
            {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
        ]
        repo.add_interaction("test_user", conversation_id, [], "Image response", {}, 
                           content_blocks=content_blocks)
        
        retrieved = repo.get_conversation("test_user", conversation_id)
        assert retrieved["interactions"][0]["has_images"] is False
        assert retrieved["interactions"][1]["has_images"] is True


class TestSchemaSanity:
    """Test basic database schema sanity."""
    
    @pytest.fixture
    def db(self):
        """Create test database."""
        with tempfile.NamedTemporaryFile(delete=False, suffix=".db") as f:
            path = f.name
        
        repo = SQLiteHistoryRepository(path)
        
        yield path
        Path(path).unlink(missing_ok=True)
    
    def test_full_conversation_lifecycle(self, db):
        """Test complete conversation lifecycle with multimodal support."""
        repo = SQLiteHistoryRepository(db)
        
        # 1. Create conversation
        conv = repo.create_conversation("alice", "chat")
        conv_id = conv["id"]
        
        # 2. Add text-only message
        repo.add_interaction(
            "alice", conv_id,
            [{"role": "user", "content": "Hello"}],
            "Hi there!",
            {"model": "qwen38"}
        )
        
        # 3. Add multimodal message
        repo.add_interaction(
            "alice", conv_id,
            [{"role": "user", "content": "What is this?"}],
            "It's a cat!",
            {"model": "qwen38"},
            content_blocks=[
                {"type": "text", "text": "What is this?"},
                {"type": "image_url", "image_url": {"url": "data:image/jpeg;base64,..."}}
            ]
        )
        
        # 4. Retrieve and verify
        conv = repo.get_conversation("alice", conv_id)
        assert conv is not None
        assert len(conv["interactions"]) == 2
        
        # First interaction: text only
        assert conv["interactions"][0]["has_images"] is False
        assert conv["interactions"][0]["image_count"] == 0
        
        # Second interaction: with image
        assert conv["interactions"][1]["has_images"] is True
        assert conv["interactions"][1]["image_count"] == 1
        assert len(conv["interactions"][1]["content_blocks"]) == 2
        
        # 5. List conversations
        convs = repo.list_conversations("alice")
        assert len(convs) == 1
        assert convs[0]["id"] == conv_id


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
