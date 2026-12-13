import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from chat_session import start_new_chat
from commands import Command, SlashCommandParser
from conversation import Conversation
from history_images import strip_client_metadata

IMG = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "photo2.jpeg")


def image_blocks(msg):
    return [b for b in msg["content"] if b["type"] == "image_url"]


def test_only_current_turn_keeps_image():
    c = Conversation()
    c.add_user_image("first?", IMG)
    assert len(image_blocks(c.messages[0])) == 1
    c.add_user("follow up")
    assert not image_blocks(c.messages[0])
    assert {"type": "text", "text": "[image: photo2.jpeg]"} in c.messages[0]["content"]


def test_keep_history_images_retains_full_block():
    c = Conversation(keep_history_images=True)
    c.add_user_image("first?", IMG)
    c.add_user_image("second?", IMG)
    assert len(image_blocks(c.messages[0])) == 1


def test_wire_content_has_no_client_metadata():
    c = Conversation()
    c.add_user_image("q", IMG)
    wire = strip_client_metadata(c.messages[0]["content"])
    assert "name" not in image_blocks({"content": wire})[0]


def test_new_chat_clears_and_restarts():
    class FakeClient:
        conversation_id = None
        def start_conversation(self):
            self.conversation_id = "new-id"
    c = Conversation(system_prompt="sys")
    c.add_user("hi")
    assert start_new_chat(FakeClient(), c) == "new-id"
    assert c.messages == [{"role": "system", "content": "sys"}]


def test_parse_new_commands():
    p = SlashCommandParser()
    assert p.parse("//new-chat") == Command("new_chat")
    assert p.parse("//history-images on") == Command("history_images_on")
    assert p.parse("//history-images off") == Command("history_images_off")
