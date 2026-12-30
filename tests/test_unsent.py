from whatsAppAccess import textPositions
from whatsAppAccess.attachments import Attachment
from whatsAppAccess.unsent import Message, Unsent, VoiceNote

LAUGH = "\U0001f602"


def test_what_did_not_go_out_comes_back_in_order_with_its_reply_and_mentions():
    unsent = Unsent()
    unsent.keep("a", Message("typed since", None, {"Tono": "3"}))
    first = Message("hi @Budi", {"id": "m1"}, {"Budi": "1"})
    unsent.putBack("a", [first, Message("second")])
    assert unsent.text("a") == "hi @Budi\nsecond\ntyped since"
    draft = unsent.takeDraft("a")
    assert draft.replyTo == {"id": "m1"}
    # Tono is not written in the text any more.
    assert draft.mentionList() == [{"id": "1", "name": "Budi"}]
    assert unsent.takeDraft("a").text == ""


def test_files_wait_for_their_chat_ahead_of_newer_ones():
    unsent = Unsent()
    told = []
    unsent.onPutBack = told.append
    old, new = Attachment("a.mp3"), Attachment("b.mp3")
    unsent.files["a"] = [new]
    unsent.putBack("a", files=[old])
    unsent.putBack("b")
    assert told == ["a"]
    assert unsent.takeFiles("a") == [old, new]
    assert unsent.takeFiles("a") == []


def test_a_chat_that_moved_takes_its_draft_and_files_along():
    unsent = Unsent()
    file = Attachment("a.mp3")
    unsent.keep("old", Message("one"))
    unsent.keep("new", Message("two"))
    unsent.files["old"] = [file]
    unsent.move("old", "new")
    assert unsent.text("old") == "" and unsent.text("new") == "one\ntwo"
    assert unsent.files == {"new": [file]}
    unsent.move("new", "new")
    assert unsent.text("new") == "one\ntwo"
    unsent.keep("new", Message("  "))
    assert unsent.drafts == {}


def test_positions_after_an_emoji_are_those_windows_counts():
    text = f"{LAUGH} @ra ok"
    assert textPositions.toIndex(text, 6) == 5
    assert text[: textPositions.toIndex(text, 6)] == f"{LAUGH} @ra"
    assert textPositions.toPosition(text, 5) == 6
    assert textPositions.length(LAUGH) == 2
    # Between the halves of an emoji is before it.
    assert textPositions.toIndex(text, 1) == 0
    assert textPositions.toIndex("plain", 3) == 3


def test_voice_notes_wait_for_their_chat_and_move_with_it():
    unsent = Unsent()
    told = []
    unsent.onPutBack = told.append
    first, second = VoiceNote("1"), VoiceNote("2", {"id": "m"})
    unsent.putBack("old", voiceNotes=[second])
    unsent.keepVoiceNote("old", first)
    assert told == ["old"]
    unsent.move("old", "new")
    assert unsent.voiceNote("old") is None
    assert unsent.voiceNote("new") is first
    assert [unsent.takeVoiceNote("new") for _ in range(3)] == [first, second, None]
    unsent.keepVoiceNote("new", first)
    unsent.clear()
    assert unsent.voiceNote("new") is None
