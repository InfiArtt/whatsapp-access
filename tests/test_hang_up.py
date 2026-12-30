"""Hanging up: the call window goes at once, and "Call ended" is said only once WhatsApp has ended the call."""

import importlib.util
import sys
import types

import pytest
from conftest import PACKAGE_DIR

CALL = {"id": "call1", "name": "Budi", "connected": True}
RINGING = {"id": "call1", "name": "Budi", "incoming": True, "ringing": True}


class Window:
    def __init__(self):
        self.shown = True
        self.focused = 0

    def IsShown(self):
        return self.shown

    def Hide(self):
        self.shown = False

    def update(self, call, connectedAt):
        pass


@pytest.fixture
def calls(monkeypatch):
    class Dialog:
        pass

    said, later, threads, asked = [], [], [], []
    stubs = {
        "config": {"conf": {"whatsAppAccess": {"ringSound": ""}}},
        "ui": {"message": said.append},
        "wx": {
            "CallAfter": lambda f, *args: f(*args),
            "CallLater": lambda delay, f, *args: later.append((delay, f, args)),
            "Dialog": Dialog,
            "Window": Dialog,
            "KeyEvent": Dialog,
            "CloseEvent": Dialog,
        },
        "logHandler": {"log": types.SimpleNamespace(exception=lambda *a: None)},
        "whatsAppAccess.sounds": {
            "play": lambda *a: None,
            "stopRing": lambda: None,
            "startRing": lambda *a: None,
            "DISCARD": "",
            "SENT": "",
        },
        "whatsAppAccess.volumes": {},
    }
    for name, attributes in stubs.items():
        module = types.ModuleType(name)
        module.__dict__.update(attributes)
        monkeypatch.setitem(sys.modules, name, module)
        if "." in name:
            monkeypatch.setattr(sys.modules["whatsAppAccess"], name.split(".")[1], module, raising=False)
    spec = importlib.util.spec_from_file_location("whatsAppAccess.callWindow", PACKAGE_DIR / "callWindow.py")
    module = importlib.util.module_from_spec(spec)
    monkeypatch.setitem(sys.modules, "whatsAppAccess.callWindow", module)
    spec.loader.exec_module(module)
    monkeypatch.setattr(
        module.threading,
        "Thread",
        lambda target, **kwargs: types.SimpleNamespace(start=lambda: threads.append(target)),
    )
    monkeypatch.setattr(module, "_", lambda text: text)
    announcer = module.CallAnnouncer(
        types.SimpleNamespace(
            endCall=lambda: asked.append("end"), declineCall=lambda: asked.append("decline")
        ),
        lambda: False,
    )
    announcer.window = Window()

    def show(focus):
        announcer.window.shown = True
        announcer.window.focused += focus

    monkeypatch.setattr(announcer, "_showWindow", show)
    announcer.said, announcer.later, announcer.asked = said, later, asked
    announcer.error = module.WhatsAppError

    def runThreads():
        while threads:
            threads.pop(0)()

    def runLater():
        for _delay, f, args in later:
            f(*args)
        later.clear()

    announcer.runThreads, announcer.runLater = runThreads, runLater
    return announcer


def test_the_window_goes_at_once_and_the_end_is_said_when_whatsapp_ends_it(calls):
    calls.onCall(CALL)
    calls.said.clear()
    assert calls.hangUp()
    # Before WhatsApp was even asked.
    assert not calls.window.shown
    assert calls.asked == []
    assert calls.said == []
    # Pressed again meanwhile, it is asked once.
    assert calls.hangUp()
    calls.runThreads()
    assert calls.asked == ["end"]
    assert calls.inCall
    calls.onCall({**CALL, "connected": False, "ended": True})
    assert not calls.inCall
    ends = [args[0] for _delay, f, args in calls.later if args]
    assert len(ends) == 1
    assert ends[0].startswith("Call ended, ")


def test_declining_a_ringing_call_says_declined(calls):
    calls.onCall(RINGING)
    calls.said.clear()
    assert calls.hangUp()
    calls.runThreads()
    assert calls.asked == ["decline"]
    calls.onCall({**RINGING, "ringing": False, "ended": True})
    assert [args for _delay, f, args in calls.later if args] == [("Declined",)]


def test_the_window_comes_back_when_the_call_could_not_be_ended(calls):
    def fail():
        raise calls.error("timeout")

    calls.onCall(CALL)
    calls.said.clear()
    calls.window.focused = 0
    calls.session.endCall = fail
    calls.hangUp()
    calls.runThreads()
    assert calls.window.shown
    assert calls.window.focused == 1
    assert calls.inCall
    calls.runLater()
    assert calls.said == ["The call did not respond. timeout"]
    # And it can be tried again.
    calls.session.endCall = lambda: calls.asked.append("end")
    calls.hangUp()
    calls.runThreads()
    assert calls.asked == ["end"]


def test_an_error_after_the_call_ended_is_not_reported(calls):
    def fail():
        calls.onCall({**CALL, "connected": False, "ended": True})
        raise calls.error("timeout")

    calls.onCall(CALL)
    calls.said.clear()
    calls.session.endCall = fail
    calls.hangUp()
    calls.runThreads()
    assert not calls.window.shown
    assert not any("did not respond" in str(args) for _delay, f, args in calls.later)


def test_nothing_to_hang_up(calls):
    assert not calls.hangUp()
    calls.onCall({**CALL, "connected": False, "ended": True})
    assert not calls.hangUp()


def test_a_call_the_user_joins_does_not_ring(calls, monkeypatch):
    rings = []
    monkeypatch.setattr(sys.modules["whatsAppAccess.sounds"], "startRing", lambda *a: rings.append(1))
    joined = {**CALL, "incoming": True, "ringing": False, "connected": False}
    calls.joining()
    calls.onCall(joined)
    assert rings == [] and calls.said == []
    assert calls.window.focused == 1
    calls.onCall({**joined, "connected": True})
    assert calls.said == ["Connected"]
    calls.onCall(None)
    # The next one rings again, once, also when WhatsApp tells of it a moment before it rings.
    calls.onCall({**joined, "id": "c2"})
    assert rings == []
    calls.onCall({**joined, "id": "c2", "ringing": True})
    calls.onCall({**joined, "id": "c2", "ringing": True})
    assert rings == [1]
