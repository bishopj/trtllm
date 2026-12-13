"""
chat_session.py

Session-level operations independent of any user interface (no printing or
input), so the CLI and a future web client can share them.
"""


def start_new_chat(client, conversation):
    """Discard the current conversation and open a fresh one on the server."""
    client.start_conversation()
    conversation.clear()
    return client.conversation_id


def set_history_images(conversation, cfg, enabled):
    """Choose whether images from earlier turns are kept in the history."""
    conversation.keep_history_images = enabled
    if cfg is not None:
        cfg.keep_history_images = enabled
