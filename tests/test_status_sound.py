import threading

import pytest
from whatsAppAccess import statusSound
from whatsAppAccess.whatsApp import WhatsAppError

WAIT = 5


class Session:
    """The hidden browser: each status plays once its download is let through, or is stopped."""

    def __init__(self):
        self.calls = []
        self.downloads = {}
        self.current = None
        self.errors = {}

    def setPlaybackRate(self, rate):
        pass

    def setPlaybackVolume(self, volume):
        pass

    def startMessage(self, itemId):
        self.stopAudio(log=False)
        self.calls.append(f"start {itemId}")
        self.current = itemId
        self.downloads[itemId] = threading.Event()

    def messageStarted(self, itemId):
        assert self.downloads[itemId].wait(WAIT)
        if itemId in self.errors:
            raise self.errors[itemId]
        return self.current == itemId

    def stopAudio(self, log=True):
        if log:
            self.calls.append("stop")
        was, self.current = self.current, None
        if was:
            self.downloads[was].set()
        return was is not None


@pytest.fixture
def session():
    return Session()


@pytest.fixture
def failures():
    return []


@pytest.fixture
def sound(session, failures):
    sound = statusSound.StatusSound(session, failures.append)
    yield sound
    sound.close()
    session.stopAudio()


def settle(sound):
    """Wait until everything asked for so far has gone to the browser."""
    sound._orders.submit(lambda: None).result(WAIT)


def waiters():
    return [t for t in threading.enumerate() if t.name == "whatsAppAccess.statusLoading"]


def finish():
    for thread in waiters():
        thread.join(WAIT)
        assert not thread.is_alive()


def test_the_next_status_does_not_wait_for_the_one_left(session, sound):
    sound.play("a", 100)
    settle(sound)
    sound.stop()
    sound.play("b", 100)
    # Nothing of "a" has arrived: it is given up, and "b" is asked for all the same.
    settle(sound)
    assert session.calls == ["start a", "stop", "start b"]
    assert session.current == "b"


def test_statuses_passed_before_their_turn_are_not_asked_for(session, sound):
    hold = threading.Event()
    sound._orders.submit(hold.wait, WAIT)
    for itemId in "abcd":
        sound.stop()
        sound.play(itemId, 100)
    hold.set()
    settle(sound)
    assert [c for c in session.calls if c != "stop"] == ["start d"]


def test_loading_until_it_plays(session, sound):
    request = sound.play("a", 100)
    settle(sound)
    assert sound.isLoading(request)
    session.downloads["a"].set()
    finish()
    assert not sound.isLoading(request)


def test_enter_stops_and_enter_again_plays(session, sound):
    sound.play("a", 100)
    settle(sound)
    request = sound.play("a", 100, toggle=True)
    settle(sound)
    assert session.current is None
    assert not sound.isLoading(request)
    sound.play("a", 100, toggle=True)
    settle(sound)
    assert session.current == "a"


def test_a_failure_is_told_only_for_the_status_shown(session, sound, failures):
    left, shown = WhatsAppError("left"), WhatsAppError("shown")
    session.errors = {"a": left, "b": shown}
    sound.play("a", 100)
    settle(sound)
    sound.play("b", 100)
    settle(sound)
    session.downloads["b"].set()
    finish()
    assert failures == [shown]


def test_nothing_is_told_after_closing(session, failures):
    sound = statusSound.StatusSound(session, failures.append)
    session.errors = {"a": WhatsAppError("gone")}
    request = sound.play("a", 100)
    settle(sound)
    sound.stop()
    sound.close()
    finish()
    assert failures == []
    assert not sound.isLoading(request)
