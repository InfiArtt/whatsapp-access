"""DevTools over a pipe: the framing, a connection over it, and the add-on's own browser for real."""

import json
import os
import shutil
import subprocess
import sys
import threading
import time

import pytest
from whatsAppAccess import browserBroker, browserLauncher, cdp


def pipePair():
    """Our transport, and the far end as the browser would hold it: (its read fd, its write fd)."""
    toFarRead, toFarWrite = os.pipe()
    fromFarRead, fromFarWrite = os.pipe()
    return cdp.PipeTransport(fromFarRead, toFarWrite), (toFarRead, fromFarWrite)


def test_messages_end_with_a_nul_byte():
    transport, (farRead, farWrite) = pipePair()
    transport.send('{"id":1}')
    assert os.read(farRead, 100) == b'{"id":1}\0'
    # Two messages in one write, and one message in two writes.
    os.write(farWrite, b'{"a":1}\0{"b":')
    os.write(farWrite, b"2}\0")
    assert transport.receive() == '{"a":1}'
    assert transport.receive() == '{"b":2}'
    transport.close()
    transport.closeReader()
    os.close(farRead)
    os.close(farWrite)


def test_the_browser_closing_its_end_ends_the_transport():
    transport, (farRead, farWrite) = pipePair()
    os.close(farWrite)
    with pytest.raises(cdp.WebSocketError):
        transport.receive()
    assert transport.closed
    with pytest.raises(cdp.WebSocketError):
        transport.send("{}")
    transport.closeReader()
    os.close(farRead)


class _PiecesOs:
    """os for cdp, with read() giving out the pipe's bytes in small pieces, as a busy pipe does."""

    def __init__(self, data: bytes, piece: int) -> None:
        self.pieces = [data[i : i + piece] for i in range(0, len(data), piece)]
        self.count = len(self.pieces)
        self.reads = 0

    def read(self, fd, size):
        self.reads += 1
        return self.pieces.pop(0) if self.pieces else b""

    def __getattr__(self, name):
        return getattr(os, name)


def test_a_large_message_in_many_pieces(monkeypatch):
    big = json.dumps({"id": 1, "result": {"data": "x" * (4 * 2**20)}}).encode()
    fakeOs = _PiecesOs(b'{"id":0}\0' + big + b'\0{"id":2}\0', 1000)
    monkeypatch.setattr(cdp, "os", fakeOs)
    transport = cdp.PipeTransport(100, 101)
    assert transport.receive() == '{"id":0}'
    started = time.monotonic()
    assert transport.receive() == big.decode()
    # Searching the whole message again for each piece took many seconds.
    assert time.monotonic() - started < 3
    assert transport.receive() == '{"id":2}'
    # Read once per piece, not again for messages already in hand.
    assert fakeOs.reads == fakeOs.count
    with pytest.raises(cdp.WebSocketError):
        transport.receive()


def test_a_message_too_large_ends_the_transport(monkeypatch):
    monkeypatch.setattr(cdp, "MAX_MESSAGE_BYTES", 5000)
    monkeypatch.setattr(cdp, "os", _PiecesOs(b"y" * 6000 + b"\0", 1000))
    transport = cdp.PipeTransport(100, 101)
    with pytest.raises(cdp.WebSocketError, match="too large"):
        transport.receive()
    assert transport.closed


def test_a_connection_over_a_pipe():
    transport, (farRead, farWrite) = pipePair()

    def farBrowser():
        buffer = b""
        while True:
            chunk = os.read(farRead, 65536)
            if not chunk:
                break
            buffer += chunk
            while b"\0" in buffer:
                message, _, buffer = buffer.partition(b"\0")
                request = json.loads(message)
                answer = {"id": request["id"], "result": {"method": request["method"]}}
                os.write(farWrite, json.dumps(answer).encode() + b"\0")
        # Our end closed: the browser exits, which closes its end too.
        os.close(farWrite)
        os.close(farRead)

    thread = threading.Thread(target=farBrowser, daemon=True)
    thread.start()
    closed = threading.Event()
    target = cdp.PipeBrowser(cdp.Browser("Fake", None, "fake.exe", ""), transport)
    connection = cdp.CdpConnection.open(target, onClose=closed.set)
    assert connection.call("Browser.getVersion") == {"method": "Browser.getVersion"}
    connection.close()
    assert closed.wait(5)
    thread.join(5)
    assert not thread.is_alive()
    # A pipe serves one connection only.
    with pytest.raises(cdp.Disconnected):
        cdp.CdpConnection.open(target)


def _listeningPorts(pid: int) -> list[str]:
    output = subprocess.run(
        ["netstat", "-ano", "-p", "TCP"], capture_output=True, text=True, check=True
    ).stdout
    return [line for line in output.splitlines() if "LISTENING" in line and line.split()[-1] == str(pid)]


INSTALLED = browserLauncher.chooseBrowser(browserLauncher.findBrowsers()) if sys.platform == "win32" else None


@pytest.mark.skipif(INSTALLED is None, reason="No Chromium browser, version 120 or newer, is installed")
def test_the_hidden_browser_answers_on_its_pipe_and_opens_no_port(tmp_path):
    hidden = browserLauncher.HiddenBrowser(INSTALLED, str(tmp_path / "profile"))
    try:
        target = hidden.start()
        assert isinstance(target, cdp.PipeBrowser)
        connection = cdp.CdpConnection.open(target)
        version = connection.call("Browser.getVersion")
        assert version["product"]
        assert _listeningPorts(hidden.process.pid) == []
        connection.close()
        # The next start finds the pipe closed and starts a new browser, closing the old one if it is still
        # there, so this does not wait for the browser to exit by itself (see the test below).
        again = hidden.start()
        assert again.transport is not target.transport
        assert hidden.running
        # Its id is kept while it runs, to close it if NVDA cannot, and forgotten once it is stopped.
        pidFile = tmp_path / "profile" / browserLauncher.PID_FILE
        assert pidFile.read_text(encoding="ascii") == str(hidden.process.pid)
        hidden.stop()
        assert not pidFile.exists()
    finally:
        hidden.stop()
        time.sleep(0.5)
        shutil.rmtree(tmp_path / "profile", ignore_errors=True)


INSTALLED_ALL = browserLauncher.findBrowsers() if sys.platform == "win32" else []
# Measured on Brave 157, 10 runs each with a fresh profile: after its pipe closed it exited in 4 to 5 runs and
# was still running after 30 seconds in the others, also after an explicit Browser.close. Chrome 157 exited in
# all 10, within 2 to 6 seconds. So after an NVDA crash a Brave hidden browser can stay; the next start's
# closeLeftovers closes it. Not strict: should Brave fix it, the test simply passes.
BRAVE_SHUTDOWN_HANG = "Brave sometimes hangs while closing after its pipe closes, even on Browser.close"


@pytest.mark.parametrize(
    "browser",
    [
        pytest.param(
            b,
            id=b.key,
            marks=[pytest.mark.xfail(reason=BRAVE_SHUTDOWN_HANG, strict=False)] if b.key == "brave" else [],
        )
        for b in INSTALLED_ALL
        if b.major >= browserLauncher.MINIMUM_MAJOR_VERSION and b.key in ("brave", "chrome")
    ],
)
def test_the_browser_exits_by_itself_when_its_pipe_closes(tmp_path, browser):
    """The safety net when NVDA crashes and nothing closes the hidden browser."""
    hidden = browserLauncher.HiddenBrowser(browser, str(tmp_path / "profile"))
    try:
        connection = cdp.CdpConnection.open(hidden.start())
        connection.call("Browser.getVersion")
        process = hidden.process
        connection.close()
        process.wait(timeout=20)
    finally:
        hidden.stop()
        time.sleep(0.5)
        shutil.rmtree(tmp_path / "profile", ignore_errors=True)


@pytest.mark.skipif(
    INSTALLED is None or browserBroker.findCompiler() is None,
    reason="No Chromium browser, version 120 or newer, or no C# compiler of .NET Framework 4",
)
def test_the_hidden_browser_under_the_broker_outlives_its_connection(tmp_path):
    """What an NVDA restart does to the real browser: the add-on lets go, and takes it up again."""
    dataDir = str(tmp_path / "data")
    os.makedirs(dataDir)
    hidden = browserLauncher.HiddenBrowser(INSTALLED, str(tmp_path / "profile"), dataDir)
    again = None
    try:
        target = hidden.start()
        state = hidden.brokerState
        assert state is not None and not target.resumed
        connection = cdp.CdpConnection.open(target)
        assert connection.call("Browser.getVersion")["product"]
        assert _listeningPorts(state.browserPid) == []
        connection.close()
        assert hidden.detach()
        time.sleep(1)
        again = browserLauncher.HiddenBrowser(INSTALLED, str(tmp_path / "profile"), dataDir)
        resumed = again.start()
        assert resumed.resumed and again.brokerState == state
        connection = cdp.CdpConnection.open(resumed)
        assert connection.call("Browser.getVersion")["product"]
        connection.close()
    finally:
        (again or hidden).stop()
        hidden.stop()
        time.sleep(0.5)
        shutil.rmtree(tmp_path / "profile", ignore_errors=True)
    assert browserBroker.readState(dataDir) is None
