"""Methods of the chat window, run without NVDA: taken from the source and given a window made of stand-ins."""

import ast
import re
import uuid
from types import SimpleNamespace
from unittest.mock import MagicMock

import pytest
from conftest import PACKAGE_DIR
from whatsAppAccess.unsent import Message, Unsent, VoiceNote, mentionsIn
from whatsAppAccess.whatsApp import WhatsAppError

METHODS = {
    "_failed", "_sendRecording", "_leaveRecording", "_keepVoiceNote", "_takeVoiceNote", "_takeUnsent", "_onPutBack",
    "_discardRecording", "_showContactInfo", "_insertMention", "_edit", "_cancelEdit",
    "_schedule",
    "_pickLocked", "_lockAgain", "_setLocked", "_withCode",
}  # fmt: skip


@pytest.fixture
def world():
    said, dialogs = [], []
    names = {
        "ui": SimpleNamespace(message=said.append),
        "_": lambda text: text,
        "withHint": lambda text, hint: text,
        "errorText": lambda error, browser="": error.code,
        "ignoreError": lambda error: None,
        "_mayStillGo": lambda error: error.code == "sendPending",
        "_logGroupAnswer": lambda abilities: None,
        "ContactInfoDialog": lambda *args, **kwargs: "dialog",
        "showThenAct": lambda dialog, **kwargs: dialogs.append(dialog),
        "beforeCaret": lambda box: box.GetValue(),
        "length": len,
        "messageText": SimpleNamespace(mentionText=lambda person: person["name"]),
        "_MENTION_PATTERN": re.compile(r"@(\S*)$"),
        **{name: MagicMock() for name in ("wx", "sounds", "log")},
        "uuid": uuid,
        "VoiceNote": VoiceNote,
        "Message": Message,
        "mentionsIn": mentionsIn,
        "WhatsAppError": WhatsAppError,
    }
    tree = ast.parse((PACKAGE_DIR / "chatWindow.py").read_text(encoding="utf-8"))
    window = next(n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == "ChatWindow")
    methods = [n for n in window.body if isinstance(n, ast.FunctionDef) and n.name in METHODS]
    assert {n.name for n in methods} == METHODS
    future = ast.parse("from __future__ import annotations").body
    exec(compile(ast.Module([*future, *methods], []), "chatWindow.py", "exec"), names)  # noqa: S102 - the add-on's own source

    class Window(MagicMock):
        alive = True

        def __bool__(self):
            return self.alive

        def _get_child_mock(self, **kwargs):
            return MagicMock(**kwargs)

    for name in METHODS:
        setattr(Window, name, names[name])
    window = Window()
    window.jobs = []
    window._run = lambda work, onDone=None, onError=None, onLost=None: window.jobs.append(
        SimpleNamespace(work=work, done=onDone, error=onError, lost=onLost)
    )
    window._unsent = Unsent()
    window._unsent.onPutBack = window._onPutBack
    window._sendingIn = set()
    window._unlockedId = ""
    window._attachments = []
    window._mentions = {}
    window._mentionsBeforeEdit = {}
    window._editing = window._replyTo = window._voiceNote = None
    window._recording = window._recordingStarting = False
    window._hasRecording = True
    window._recordingChatId = "a"
    window._recordingGeneration = 1
    window.chat = {"id": "a", "title": "Ana", "isGroup": True}
    window.composeBox.GetValue.return_value = ""
    window.said, window.dialogs = said, dialogs
    return window


def _fail(window, code="sendFailed"):
    job = window.jobs.pop(0)
    window._failed(WhatsAppError(code), job.error, job.lost)


def _answerWhetherThere(window, isThere=True):
    jobs, window.jobs = window.jobs, []
    for job in jobs:
        job.done(isThere)


def _open(window, chatId):
    window.chat = {"id": chatId, "title": chatId}
    window._takeUnsent(chatId)


def test_a_voice_note_that_fails_can_be_sent_again_in_the_open_chat(world):
    world._sendRecording()
    assert not world._hasRecording
    _fail(world)
    _answerWhetherThere(world)
    assert world._hasRecording and world._recordingChatId == "a"
    note = world._voiceNote
    world.session.reset_mock()
    world._sendRecording()
    world.jobs[-1].work()
    world.session.sendRecording.assert_called_once_with("a", "", note.id)


@pytest.mark.parametrize("closed", [False, True])
def test_a_voice_note_that_fails_later_waits_in_its_chat(world, closed):
    world._sendRecording()
    if closed:
        # As _onClose does.
        world.alive, world._unsent.onPutBack = False, None
    else:
        world.chat = {"id": "b", "title": "Budi"}
    _fail(world)
    assert not world._hasRecording and world._unsent.voiceNote("a")
    assert ("The voice note waits in Ana" in world.said) != closed
    world.alive = True
    _open(world, "b")
    assert not world.jobs
    _open(world, "a")
    _answerWhetherThere(world)
    assert world._hasRecording and world._recordingChatId == "a"
    assert world._unsent.voiceNote("a") is None
    # Left again, it waits again; another one is thrown away as before.
    world._leaveRecording()
    assert not world._hasRecording and world._unsent.voiceNote("a")
    assert "Voice note discarded" not in world.said


def test_a_voice_note_still_going_out_or_gone_is_not_offered(world):
    world._sendRecording()
    _fail(world, "sendPending")
    assert world._unsent.voiceNote("a") is None
    world._unsent.keepVoiceNote("a", VoiceNote("lost"))
    _open(world, "a")
    _answerWhetherThere(world, False)
    assert not world._hasRecording and world._unsent.voiceNote("a") is None
    assert world.said[-1] == "The voice note that was not sent is gone"


def test_a_failed_voice_note_does_not_take_the_place_of_a_new_one(world):
    world._sendRecording()
    world._recording, world._recordingChatId = True, "a"
    _fail(world)
    assert not world.jobs and world._unsent.voiceNote("a")


def test_a_new_voice_note_is_thrown_away_when_its_chat_is_left(world):
    world._leaveRecording()
    assert not world._hasRecording and world._unsent.voiceNote("a") is None
    assert world.said == ["Voice note discarded"]


def test_group_info_asked_twice_opens_once(world):
    world._showContactInfo()
    world._showContactInfo()
    assert world.said == ["Loading…", "Loading…"]
    for job in world.jobs:
        job.done({"abilities": {}})
    assert len(world.dialogs) == 1


def test_mentioning_someone_in_an_edit_keeps_the_drafts_mentions(world):
    world._hasRecording = False
    world._mentions = {"Budi": "1"}
    world._edit({"id": "m"}, {"edit": True, "text": "hi"})
    world.composeBox.GetValue.return_value = "hi @Sa"
    world._mentionMatches, world._mentionIndex = [{"id": "2", "name": "Sari"}], 0
    world._insertMention()
    assert world._mentions == {"Sari": "2"}
    world._cancelEdit()
    assert world._mentions == {"Budi": "1"}


def test_a_message_that_was_not_scheduled_comes_back_to_the_box(world):
    world._hasRecording = False
    message = Message("besok ya")
    world._schedule(world.chat, message, "", 2000000000)
    world.jobs[0].work()
    world.session.scheduleText.assert_called_once_with("a", "besok ya", 2000000000, "", [])
    world._unsent.onPutBack = None
    _fail(world, "scheduleFailed")
    assert world._unsent.text("a") == "besok ya"


def test_a_message_that_may_still_be_scheduled_does_not_come_back(world):
    world._schedule(world.chat, Message("besok ya"), "", 2000000000)
    _fail(world, "sendPending")
    assert world._unsent.text("a") == ""


def test_leaving_a_locked_chat_locks_it_again(world):
    world._unlockedId = "a"
    world._lockAgain()
    world._lockAgain()
    world.jobs.pop().work()
    world.session.lockChats.assert_called_once_with()
    assert world.jobs == []


def test_locked_chats_are_locked_again_when_there_are_none(world):
    world._pickLocked([])
    world.jobs.pop().work()
    world.session.lockChats.assert_called_once_with()
    assert world.said == ["No locked chats"]


def test_without_a_code_on_the_phone_none_is_asked_for(world):
    world._withCode(MagicMock())
    world.jobs.pop().done(False)
    assert world.said == ["lockNoCode"]
    world._askCode.assert_not_called()


def test_a_chat_that_was_locked_closes(world):
    world._setLocked(world.chat, True)
    world._askCode.return_value = "1234"
    world.jobs.pop().done(True)
    job = world.jobs.pop()
    job.work()
    world.session.setChatLocked.assert_called_once_with("a", True, "1234")
    world.showChats.assert_not_called()
    job.done(None)
    world.showChats.assert_called_once_with()
