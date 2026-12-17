"""The broker that keeps the hidden browser through an NVDA restart: compiled and run for real, with a fake
browser behind it (fakePipeBrowser.py)."""

import ctypes
import subprocess
import sys
import time
from ctypes import wintypes
from pathlib import Path

import pytest
from whatsAppAccess import browserBroker, browserLauncher, cdp

FAKE = Path(__file__).with_name("fakePipeBrowser.py")
COMPILER = browserBroker.findCompiler() if sys.platform == "win32" else None
needsBroker = pytest.mark.skipif(COMPILER is None, reason="No C# compiler of .NET Framework 4")


@pytest.fixture(scope="module")
def brokerExe(tmp_path_factory):
    return browserBroker.brokerExecutable(str(tmp_path_factory.mktemp("brokerData")))


def fakeCommandLine(inCall: bool = False) -> str:
    arguments = [sys.executable, str(FAKE), f"--remote-debugging-io-pipes={browserBroker.PIPES_PLACEHOLDER}"]
    return subprocess.list2cmdline(arguments + (["--in-call"] if inCall else []))


def alive(pid: int) -> bool:
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.OpenProcess.restype = wintypes.HANDLE
    handle = kernel32.OpenProcess(0x1000, False, pid)
    if not handle:
        return False
    try:
        code = wintypes.DWORD()
        kernel32.GetExitCodeProcess(handle, ctypes.byref(code))
        return code.value == 259
    finally:
        kernel32.CloseHandle(handle)


def waitFor(condition, seconds: float) -> bool:
    deadline = time.monotonic() + seconds
    while not condition():
        if time.monotonic() > deadline:
            return False
        time.sleep(0.1)
    return True


@pytest.fixture
def started(brokerExe, tmp_path, request):
    marker = request.node.get_closest_marker("broker")
    options = marker.kwargs if marker else {}
    state = browserBroker.startBroker(
        brokerExe,
        fakeCommandLine(options.get("inCall", False)),
        str(tmp_path),
        "python.exe",
        graceSeconds=options.get("grace", 60),
    )
    yield state
    if alive(state.brokerPid):
        browserBroker.killTree(state.brokerPid)


def command(connection: cdp.CdpConnection, method: str, **params) -> dict:
    return connection.call(method, params, timeout=10)


@needsBroker
def test_the_broker_is_compiled_once_per_version(tmp_path):
    first = browserBroker.brokerExecutable(str(tmp_path))
    assert first and Path(first).is_file()
    stamp = Path(first).stat().st_mtime_ns
    assert browserBroker.brokerExecutable(str(tmp_path)) == first
    assert Path(first).stat().st_mtime_ns == stamp
    # One of an earlier version goes.
    old = Path(first).with_name(browserBroker.EXECUTABLE_PREFIX + "0000000000000000.exe")
    old.write_bytes(b"")
    Path(first).unlink()
    browserBroker.brokerExecutable(str(tmp_path))
    assert not old.exists()


@needsBroker
def test_devtools_through_the_broker_and_the_secret_it_wants(started, tmp_path):
    state = started
    assert browserBroker.readState(str(tmp_path)) == state
    assert alive(state.browserPid)
    transport, welcome = browserBroker.connect(state)
    assert welcome["browserPid"] == state.browserPid
    connection = cdp.CdpConnection(transport)
    assert command(connection, "Target.getTargets")["targetInfos"][0]["targetId"] == "PAGE"
    # One client at a time: a second one waits, then is turned away, and the broker is left alone.
    with pytest.raises(browserBroker.BrokerBusy):
        browserBroker.connect(state, timeout=1)
    connection.close()
    assert waitFor(lambda: transport.closed, 5)
    # Without the secret, nothing.
    wrong = browserBroker.BrokerState(**{**state.__dict__, "token": "0" * 64})
    with pytest.raises(browserBroker.BrokerError):
        browserBroker.connect(wrong)
    transport, _ = browserBroker.connect(state)
    connection = cdp.CdpConnection(transport)
    assert command(connection, "Browser.getVersion") == {}
    connection.close()


@needsBroker
def test_a_client_that_leaves_has_its_sessions_detached_and_the_next_starts_clean(started):
    transport, _ = browserBroker.connect(started)
    first = cdp.CdpConnection(transport)
    assert command(first, "Target.attachToTarget", targetId="PAGE", flatten=True) == {"sessionId": "S1"}
    first.close()
    time.sleep(0.5)
    transport, _ = browserBroker.connect(started)
    events = []
    second = cdp.CdpConnection(transport, onEvent=lambda method, params, session: events.append(method))
    methods = command(second, "Test.received")["methods"]
    assert methods[-1] == "Target.detachFromTarget"
    # Ids of the next connection differ from the last one's, so a late answer cannot be taken for another.
    assert transport.firstId != 1
    command(second, "Test.event")
    assert waitFor(lambda: events == ["Test.happened"], 5)
    second.close()


@needsBroker
@pytest.mark.broker(grace=1)
def test_with_nobody_back_and_no_call_the_broker_closes_the_browser(started, tmp_path):
    assert waitFor(lambda: not alive(started.brokerPid), 20)
    assert waitFor(lambda: not alive(started.browserPid), 10)
    # Its note goes with it.
    assert browserBroker.readState(str(tmp_path)) is None


@needsBroker
@pytest.mark.broker(grace=1, inCall=True)
def test_a_call_keeps_the_browser_while_nobody_is_connected(started):
    time.sleep(5)
    assert alive(started.brokerPid)
    assert alive(started.browserPid)
    transport, _ = browserBroker.connect(started)
    connection = cdp.CdpConnection(transport)
    # The broker looked, in a session of its own, and let go of it.
    methods = command(connection, "Test.received")["methods"]
    assert "Runtime.evaluate" in methods
    assert methods.count("Target.attachToTarget") == methods.count("Target.detachFromTarget")
    connection.close()


@needsBroker
def test_shutdown_closes_the_browser_and_the_broker(started, tmp_path):
    transport, _ = browserBroker.connect(started)
    browserBroker.stopBroker(started, str(tmp_path), transport)
    assert not alive(started.brokerPid)
    assert waitFor(lambda: not alive(started.browserPid), 10)
    assert browserBroker.readState(str(tmp_path)) is None


@needsBroker
def test_the_broker_must_serve_the_pipe_itself(started):
    # A note naming a pipe served by someone else: the broker's process id does not match.
    other = browserBroker.BrokerState(**{**started.__dict__, "brokerPid": started.browserPid})
    with pytest.raises(browserBroker.BrokerError):
        browserBroker.connect(other)


def test_state_is_kept_and_only_its_own_broker_forgets_it(tmp_path):
    state = browserBroker.BrokerState("p", "t", 1, 2, "b.exe", "brave.exe")
    browserBroker.writeState(str(tmp_path), state)
    assert browserBroker.readState(str(tmp_path)) == state
    browserBroker.forgetState(str(tmp_path), browserBroker.BrokerState("q", "t", 1, 2, "b.exe", "brave.exe"))
    assert browserBroker.readState(str(tmp_path)) == state
    browserBroker.forgetState(str(tmp_path), state)
    assert browserBroker.readState(str(tmp_path)) is None
    (tmp_path / browserBroker.STATE_FILE).write_text("{not json", encoding="utf-8")
    assert browserBroker.readState(str(tmp_path)) is None


def test_pipe_names_cannot_be_guessed():
    names = {browserBroker.newPipeName() for _ in range(20)}
    assert len(names) == 20
    assert all(len(name) > 40 for name in names)


def test_no_compiler_means_no_broker(tmp_path):
    assert browserBroker.findCompiler(str(tmp_path)) is None


def test_the_broker_command_line_keeps_a_place_for_the_pipes():
    browser = browserLauncher.InstalledBrowser("brave", "Brave", r"C:\Program Files\Brave\brave.exe", (157,))
    arguments = browserLauncher.launchArguments(browser, r"C:\data\browser", browserBroker.PIPES_PLACEHOLDER)
    assert f"--remote-debugging-io-pipes={browserBroker.PIPES_PLACEHOLDER}" in arguments
    assert not any("remote-debugging-port" in a for a in arguments)


@needsBroker
def test_the_hidden_browser_is_taken_up_again_after_a_restart(brokerExe, tmp_path, monkeypatch):
    """What NVDA restarting looks like to HiddenBrowser: detach, then a new one finds the same browser."""
    dataDir = tmp_path / "data"
    dataDir.mkdir()
    monkeypatch.setattr(browserBroker, "brokerExecutable", lambda data: brokerExe)
    monkeypatch.setattr(browserLauncher, "closeLeftovers", lambda profile, exe: "")
    fakeArguments = [sys.executable, str(FAKE)]
    monkeypatch.setattr(
        browserLauncher,
        "launchArguments",
        lambda browser, profile, pipes: fakeArguments + [f"--remote-debugging-io-pipes={pipes}"],
    )
    browser = browserLauncher.InstalledBrowser("python", "Python", sys.executable, (157,))
    first = browserLauncher.HiddenBrowser(browser, str(tmp_path / "profile"), str(dataDir))
    target = first.start()
    assert first.brokered and not target.resumed
    state = first.brokerState
    connection = cdp.CdpConnection.open(target)
    command(connection, "Target.getTargets")
    connection.close()
    assert first.detach()
    # NVDA exiting again before it took the browser up leaves it alone too.
    browserLauncher.HiddenBrowser(browser, str(tmp_path / "profile"), str(dataDir)).stop(kept=False)
    assert alive(state.brokerPid)
    # NVDA is back: the same broker and browser, not a new one.
    second = browserLauncher.HiddenBrowser(browser, str(tmp_path / "profile"), str(dataDir))
    again = second.start()
    assert again.resumed
    assert second.brokerState == state
    assert alive(state.browserPid)
    connection = cdp.CdpConnection.open(again)
    assert command(connection, "Browser.getVersion") == {}
    connection.close()
    # Closing WhatsApp fully closes it for good.
    second.stop()
    assert not alive(state.brokerPid)
    assert waitFor(lambda: not alive(state.browserPid), 10)
    assert browserBroker.readState(str(dataDir)) is None
