# Data Storage & Database Documentation

## Overview

The TRT-LLM project uses SQLite for persistent storage of conversations, interactions, commands, and user preferences. The database is automatically initialized on first run with no manual setup required.

**Image privacy:** The CLI's default placeholder policy only compacts its
in-memory history before a later user turn. Successful requests associated
with a conversation are stored by the server with their submitted messages,
so an image's original Base64 data can remain in the database even after the
client replaces it with a placeholder. Starting `//new-chat` does not delete
the earlier conversation. The CLI also logs request payloads at debug level,
including any image data, under its `logs/` directory. See
[CLI images and conversations](README.md#cli-images-and-conversations) for
the resend setting and its limitations.

---

## Directory Structure

```
trtllm/
├── data/
│   ├── server/
│   │   ├── .gitkeep
│   │   └── trtllm.db              # Server-side SQLite database
│   └── client/
│       ├── .gitkeep
│       └── anonymous-user-id      # Client user ID file
```

### Directory Purposes

**`data/server/`**
- Contains `trtllm.db` - SQLite database with conversations, interactions, commands
- Auto-created by `SQLiteHistoryRepository` on first server startup
- Excluded from git via `.gitignore`
- `.gitkeep` ensures directory exists in repository

**`data/client/`**
- Contains `anonymous-user-id` - Persistent user identifier
- Auto-created by `identity.py` on first client run
- Excluded from git via `.gitignore`
- `.gitkeep` ensures directory exists in repository

---

## Database Schema

### Auto-Generated Tables

The database is automatically initialized with the following schema:

#### Table: `conversations`
```sql
CREATE TABLE conversations (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    kind TEXT NOT NULL,
    created_at TEXT NOT NULL,
    UNIQUE (id, user_id)
);
```

**Purpose:** Store conversation metadata
- `id`: Unique conversation identifier
- `user_id`: User who owns the conversation
- `kind`: Type of conversation (e.g., "chat")
- `created_at`: ISO 8601 timestamp

#### Table: `interactions`
```sql
CREATE TABLE interactions (
    id INTEGER PRIMARY KEY,
    conversation_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    created_at TEXT NOT NULL,
    messages TEXT NOT NULL,              -- JSON array
    response TEXT NOT NULL,              -- LLM response text
    metadata TEXT NOT NULL,              -- JSON object
    FOREIGN KEY (conversation_id, user_id)
        REFERENCES conversations(id, user_id) ON DELETE CASCADE
);
```

**Purpose:** Store turns in a conversation
- `messages`: JSON array of message objects (see below)
- `response`: LLM response text (stripped of thinking blocks)
- `metadata`: JSON object with additional data

#### Table: `commands`
```sql
CREATE TABLE commands (
    id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    conversation_id TEXT,                -- Can be NULL
    created_at TEXT NOT NULL,
    command TEXT NOT NULL,
    outcome TEXT NOT NULL,               -- "success" or "error"
    FOREIGN KEY (conversation_id, user_id)
        REFERENCES conversations(id, user_id) ON DELETE CASCADE
);
```

**Purpose:** Store server commands executed by user
- `command`: The command text (e.g., "/status")
- `outcome`: Success/failure indicator

#### Table: `user_preferences`
```sql
CREATE TABLE user_preferences (
    user_id TEXT PRIMARY KEY,
    template TEXT NOT NULL              -- JSON template configuration
);
```

**Purpose:** Store per-user preferences
- `template`: JSON-serialized template configuration

---

## Message Format in Database

Messages are stored as JSON arrays in the `interactions.messages` field. With Phase 1 Part 2 (Tool Role Support), messages now include:

### User Message
```json
{
  "role": "user",
  "content": "What's the weather?"
}
```

### Assistant Message
```json
{
  "role": "assistant",
  "content": "I'll check the weather for you.",
  "thinking": "I need to call the get_weather tool..."
}
```

**Note:** The `thinking` field is stored for debugging/logging but excluded from payloads sent back to the LLM.

### Tool Result Message (NEW in Phase 1 Part 2)
```json
{
  "role": "tool",
  "tool_call_id": "call_123",
  "content": "Weather in SF: 72°F, sunny"
}
```

**New Fields:**
- `tool_call_id`: Links tool result to the tool call that generated it
- `role`: "tool" (new value, previously only "user"/"assistant")

### Full Conversation Example
```json
[
  {
    "role": "user",
    "content": "What's the weather in San Francisco?"
  },
  {
    "role": "assistant",
    "content": "I'll check the weather for you.",
    "thinking": "Need to call get_weather with location=SF"
  },
  {
    "role": "tool",
    "tool_call_id": "call_123",
    "content": "Weather in SF: 72°F, sunny, light breeze"
  },
  {
    "role": "assistant",
    "content": "The weather in San Francisco is 72°F and sunny!"
  }
]
```

---

## Automatic Initialization

### Server Database Initialization

**File:** `server/sqlite_history.py`

```python
class SQLiteHistoryRepository:
    def __init__(self, path: str):
        # Create parent directories if needed
        directory = Path(path).parent
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
        
        # Create database file if it doesn't exist
        try:
            fd = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            pass  # Already exists
        else:
            os.close(fd)
        
        # Create tables if they don't exist
        with self._connection() as db:
            db.executescript("""
                CREATE TABLE IF NOT EXISTS conversations (...)
                CREATE TABLE IF NOT EXISTS interactions (...)
                CREATE TABLE IF NOT EXISTS commands (...)
                CREATE TABLE IF NOT EXISTS user_preferences (...)
            """)
```

**When:** Database is created on first server startup
**How:** No manual action required - automatic
**Location:** Specified in server configuration (default: `data/server/trtllm.db`)

### Client User ID Initialization

**File:** `clients/cli/identity.py`

```python
def load_user_id(user_id: str | None, data_dir: str) -> str:
    if user_id:
        return user_id  # Explicit user ID provided
    
    # Create data directory if needed
    Path(data_dir).mkdir(mode=0o700, parents=True, exist_ok=True)
    
    id_file = Path(data_dir) / "anonymous-user-id"
    
    if id_file.exists():
        return id_file.read_text().strip()  # Read existing ID
    else:
        user_id = str(uuid4())  # Generate new ID
        id_file.write_text(user_id)  # Save it
        return user_id
```

**When:** First time client runs
**How:** Automatic - generates and persists anonymous user ID
**Location:** `data/client/anonymous-user-id`

---

## Tool Support & Database

### No Schema Changes Required

The Phase 1 Part 2 (Tool Role Support) implementation **does not require any database schema changes** because:

1. **Messages are stored as JSON**: The `interactions.messages` field stores a JSON array, so new message fields like `tool_call_id` and new roles like `"tool"` are automatically preserved

2. **Backward Compatible**: Existing messages (user/assistant) continue to work unchanged

3. **Transparent Upgrade**: Conversations can mix old-format and new-format messages without issues

### Stored Information

The database automatically preserves:
- ✅ Tool role messages with `tool_call_id`
- ✅ Thinking fields in assistant messages
- ✅ Multi-turn tool conversations
- ✅ Full conversation history

### Example Query

```python
# Retrieve a conversation (automatically handles all message types)
repo = SQLiteHistoryRepository("data/server/trtllm.db")
conversation = repo.get_conversation(user_id, conversation_id)

# Access messages - works for user, assistant, and tool messages
for interaction in conversation["interactions"]:
    messages = interaction["messages"]
    for msg in messages:
        role = msg["role"]  # "user", "assistant", or "tool"
        if role == "tool":
            tool_id = msg["tool_call_id"]
            result = msg["content"]
        elif role == "assistant":
            thinking = msg.get("thinking")  # May be None
            response = msg["content"]
        else:  # user
            user_text = msg["content"]
```

---

## Setup Instructions

### For New Users

**No setup required!** The system automatically:

1. Creates `data/server/` directory on first server run
2. Creates `trtllm.db` with schema on first server startup
3. Creates `data/client/` directory on first client run
4. Generates persistent user ID on first client run

### For Development/Testing

**To start fresh:**
```bash
# Remove existing database (WARNING: deletes conversation history!)
rm data/server/trtllm.db

# Server will recreate it on next startup with fresh schema
python3 server/openai_server.py
```

**To preserve data:**
```bash
# Backup before testing
cp data/server/trtllm.db data/server/trtllm.db.backup

# Restore after testing
mv data/server/trtllm.db.backup data/server/trtllm.db
```

---

## Git Ignore Strategy

The `.gitignore` configuration:

```
# Runtime data
data/server/*
data/client/*

!data/client/.gitkeep
!data/server/.gitkeep
```

**Purpose:**
- Exclude runtime data files from git (database, user IDs, logs)
- Include `.gitkeep` files to ensure directories exist in clone
- Prevents accidental commit of user data

**Result:**
- Empty directories preserved in repository
- Database auto-created on first run
- No data pollution in git history

---

## Persistence Across Runs

### Server
- Conversations persist in `data/server/trtllm.db`
- Commands persist in `data/server/trtllm.db`
- User preferences persist in `data/server/trtllm.db`

### Client
- User ID persists in `data/client/anonymous-user-id`
- Conversation history persists in `data/server/trtllm.db` (server-side)
- Saved conversations in `clients/cli/conversations/saved/` (optional)

---

## Database Integrity

### Constraints

- **Foreign Keys**: Enabled for referential integrity
  - Interactions must reference valid conversations
  - Commands can reference conversations (optional)
  - Cascading deletes when conversation is deleted

- **Unique Constraints**:
  - Each conversation has unique (id, user_id) pair
  - User can only have one preferences row

### PRAGMA Settings

```python
db.execute("PRAGMA foreign_keys = ON")  # Enable foreign keys
```

---

## Performance Considerations

### Indexes (Future Optimization)

The current schema could benefit from these indexes:
```sql
CREATE INDEX idx_conversations_user ON conversations(user_id);
CREATE INDEX idx_interactions_conversation ON interactions(conversation_id);
CREATE INDEX idx_commands_user ON commands(user_id);
```

(Not currently implemented but could be added for large datasets)

### Timeout

Database connection timeout: 30 seconds
- Prevents deadlocks
- Allows concurrent operations
- Suitable for single-server deployments

---

## Summary

✅ **Database is fully automatic:**
- No manual setup required
- Schema created on first run
- Data persists across restarts

✅ **Tool support already integrated:**
- Messages stored as JSON
- tool_call_id automatically preserved
- thinking field automatically stored
- Multi-turn conversations work seamlessly

✅ **Data directories managed:**
- `.gitkeep` files ensure directory structure
- `.gitignore` prevents data leaks
- No action needed on clone/checkout

✅ **Ready for Phase 2:**
- Database can store tool call definitions
- Messages support arbitrary fields
- Schema scalable for future features
