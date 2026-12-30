# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""Keeps the hidden browser, and a call in it, running while NVDA restarts or reloads its add-ons.

Without it, NVDA holds the browser's DevTools pipes, and the browser exits with NVDA. The broker
(broker.cs) is a small program started apart from NVDA that holds them instead and offers them to the
add-on through a Windows named pipe: only this Windows user may open it, never from another computer,
one client at a time, and only with the secret made for this start, kept in the add-on's data folder.
No port is opened, so other programs still cannot reach WhatsApp.

NVDA comes with no Python interpreter that could run the broker as a separate program, so the broker is
C#, compiled the first time it is needed by the C# compiler that is part of Windows (.NET Framework 4,
in every Windows 10 and 11), into the add-on's data folder. Where that compiler is missing, the add-on
holds the pipes itself as before.
It imports nothing from NVDA, so it can be tested on its own.
"""

import ctypes
import hashlib
import json
import os
import random
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from dataclasses import asdict, dataclass

from .webSocket import MAX_MESSAGE_BYTES, WebSocketError

SOURCE_PATH = os.path.join(os.path.dirname(__file__), "broker.cs")
BROKER_FOLDER = "broker"
STATE_FILE = "broker.json"
EXECUTABLE_PREFIX = "whatsAppAccessBroker-"
# Replaced by the broker with the browser's two pipe handles, which only it knows.
PIPES_PLACEHOLDER = "__WA_PIPES__"
# How long the broker waits for the add-on to come back before it closes a browser with no call in it.
# NVDA restarting, then starting WhatsApp a few seconds later, fits well within it.
GRACE_SECONDS = 120
# While a call goes on without the add-on, how often the broker looks whether it has ended.
CALL_CHECK_SECONDS = 20
START_TIMEOUT_SECONDS = 20.0
CONNECT_TIMEOUT_SECONDS = 10.0
COMPILE_TIMEOUT_SECONDS = 120.0
# The broker's own DevTools ids start here (see broker.cs); the add-on's stay below.
CLIENT_MAX_ID = 1_000_000_000

_ERROR_BROKEN_PIPE = 109
_ERROR_PIPE_BUSY = 231
_ERROR_IO_PENDING = 997
_ERROR_OPERATION_ABORTED = 995
_WAIT_TIMEOUT = 0x102
_GENERIC_READ = 0x80000000
_GENERIC_WRITE = 0x40000000
_OPEN_EXISTING = 3
_FILE_FLAG_OVERLAPPED = 0x40000000
# The broker learns who connected, but may not act as them.
_SECURITY_SQOS_PRESENT = 0x00100000
_SECURITY_IDENTIFICATION = 0x00010000
_CREATE_NO_WINDOW = 0x08000000
_CREATE_NEW_PROCESS_GROUP = 0x00000200
_CREATE_BREAKAWAY_FROM_JOB = 0x01000000


class BrokerError(OSError):
	"""The broker could not be started, reached or trusted."""


class BrokerBusy(BrokerError):
	"""Another connection still holds the broker's pipe. The broker is left alone: a call may run in it."""


@dataclass(frozen=True)
class BrokerState:
	"""What the add-on keeps of the broker it started, to find it again after NVDA restarts."""

	pipe: str
	token: str
	brokerPid: int
	browserPid: int
	executable: str
	"""The broker program's file name, to recognise its process."""
	browserExecutable: str
	"""The browser program's file name, such as brave.exe."""


def statePath(dataDir: str) -> str:
	return os.path.join(dataDir, STATE_FILE)


def readState(dataDir: str) -> BrokerState | None:
	try:
		with open(statePath(dataDir), encoding="utf-8") as file:
			values = json.load(file)
		return BrokerState(
			str(values["pipe"]),
			str(values["token"]),
			int(values["brokerPid"]),
			int(values["browserPid"]),
			str(values["executable"]),
			str(values["browserExecutable"]),
		)
	except (OSError, ValueError, KeyError, TypeError):
		return None


def writeState(dataDir: str, state: BrokerState) -> None:
	path = statePath(dataDir)
	partial = path + ".new"
	with open(partial, "w", encoding="utf-8") as file:
		json.dump(asdict(state), file)
	os.replace(partial, path)


def forgetState(dataDir: str, state: BrokerState | None = None) -> None:
	"""Remove the note of the broker; with state, only if it is still that broker's."""
	if state is not None and readState(dataDir) != state:
		return
	try:
		os.remove(statePath(dataDir))
	except OSError:
		pass


def newPipeName() -> str:
	"""A name nobody can guess, so no other program can take it before the broker does."""
	return f"whatsAppAccess-{os.urandom(16).hex()}"


# Compiling the broker ---------------------------------------------------------------------------------


def findCompiler(systemRoot: str | None = None) -> str | None:
	"""The C# compiler of .NET Framework 4, which comes with Windows; 64-bit first."""
	root = systemRoot or os.environ.get("SystemRoot", r"C:\Windows")
	for framework in ("Framework64", "Framework"):
		path = os.path.join(root, "Microsoft.NET", framework, "v4.0.30319", "csc.exe")
		if os.path.isfile(path):
			return path
	return None


def sourceHash(sourcePath: str = SOURCE_PATH) -> str:
	with open(sourcePath, "rb") as file:
		return hashlib.sha256(file.read()).hexdigest()[:16]


_compileLock = threading.Lock()


def brokerExecutable(dataDir: str, sourcePath: str = SOURCE_PATH, compiler: str | None = None) -> str | None:
	"""The broker program for this version of broker.cs, compiled now if it is not there yet.

	:return: Its path, or None when it cannot be made, as without the C# compiler.
	"""
	if sys.platform != "win32":
		return None
	try:
		name = f"{EXECUTABLE_PREFIX}{sourceHash(sourcePath)}.exe"
	except OSError:
		return None
	folder = os.path.join(dataDir, BROKER_FOLDER)
	path = os.path.join(folder, name)
	with _compileLock:
		if os.path.isfile(path):
			return path
		compiler = compiler or findCompiler()
		if compiler is None:
			return None
		os.makedirs(folder, exist_ok=True)
		partial = os.path.join(folder, f"{name}.{os.getpid()}.new")
		try:
			result = subprocess.run(
				[
					compiler,
					"/nologo",
					"/target:winexe",
					"/optimize+",
					"/r:System.Web.Extensions.dll",
					f"/out:{partial}",
					sourcePath,
				],
				stdin=subprocess.DEVNULL,
				capture_output=True,
				creationflags=_CREATE_NO_WINDOW,
				timeout=COMPILE_TIMEOUT_SECONDS,
				check=False,
			)
			if result.returncode != 0 or not os.path.isfile(partial):
				raise BrokerError(
					"Compiling the broker failed: " + result.stdout.decode("utf-8", "replace")[-500:]
				)
			os.replace(partial, path)
		finally:
			try:
				os.remove(partial)
			except OSError:
				pass
		# Brokers of earlier versions; one still running keeps its file until it exits.
		for entry in os.listdir(folder):
			if entry.startswith(EXECUTABLE_PREFIX) and entry != name:
				try:
					os.remove(os.path.join(folder, entry))
				except OSError:
					pass
		return path


# Processes ------------------------------------------------------------------------------------------------


def processImage(pid: int) -> str | None:
	"""The full path of the program a process runs, or None when it is gone or cannot be asked."""
	if sys.platform != "win32" or pid <= 0:
		return None
	kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
	kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
	kernel32.OpenProcess.restype = wintypes.HANDLE
	kernel32.QueryFullProcessImageNameW.argtypes = [
		wintypes.HANDLE,
		wintypes.DWORD,
		wintypes.LPWSTR,
		ctypes.POINTER(wintypes.DWORD),
	]
	kernel32.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.DWORD)]
	kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
	# PROCESS_QUERY_LIMITED_INFORMATION
	handle = kernel32.OpenProcess(0x1000, False, pid)
	if not handle:
		return None
	try:
		code = wintypes.DWORD()
		# STILL_ACTIVE: an exited process can still be opened while someone holds a handle to it.
		if kernel32.GetExitCodeProcess(handle, ctypes.byref(code)) and code.value != 259:
			return None
		size = wintypes.DWORD(32768)
		buffer = ctypes.create_unicode_buffer(size.value)
		if not kernel32.QueryFullProcessImageNameW(handle, 0, buffer, ctypes.byref(size)):
			return None
		return buffer.value
	finally:
		kernel32.CloseHandle(handle)


def isBroker(pid: int, executable: str) -> bool:
	"""Whether the process with this id is the broker; Windows reuses ids."""
	image = processImage(pid)
	return bool(image) and os.path.basename(image).lower() == executable.lower()


def killTree(pid: int) -> None:
	"""Close a process and the processes it started, as the broker and its browser."""
	taskkill = os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32", "taskkill.exe")
	try:
		subprocess.run(
			[taskkill, "/F", "/T", "/PID", str(int(pid))],
			stdin=subprocess.DEVNULL,
			stdout=subprocess.DEVNULL,
			stderr=subprocess.DEVNULL,
			creationflags=_CREATE_NO_WINDOW,
			timeout=15,
			check=False,
		)
	except (OSError, subprocess.SubprocessError):
		pass


def waitUntilGone(pid: int, executable: str, seconds: float) -> bool:
	deadline = time.monotonic() + seconds
	while isBroker(pid, executable):
		if time.monotonic() > deadline:
			return False
		time.sleep(0.2)
	return True


# Starting the broker ------------------------------------------------------------------------------------


def startBroker(
	executable: str,
	commandLine: str,
	dataDir: str,
	browserExecutable: str,
	env: dict[str, str] | None = None,
	graceSeconds: int = GRACE_SECONDS,
) -> BrokerState:
	"""Start the broker, which starts the browser with commandLine, and note it in the data folder.

	:param commandLine: The browser's whole command line, with PIPES_PLACEHOLDER where its pipe handles go.
	"""
	state = {
		"pipe": newPipeName(),
		"token": os.urandom(32).hex(),
	}
	config = {
		**state,
		"commandLine": commandLine,
		"stateFile": statePath(dataDir),
		"graceSeconds": int(graceSeconds),
		"callCheckSeconds": CALL_CHECK_SECONDS,
	}
	flags = _CREATE_NO_WINDOW | _CREATE_NEW_PROCESS_GROUP
	info = subprocess.STARTUPINFO()
	process = None
	# Apart from NVDA: not in a job of NVDA's that would close it with NVDA, where Windows allows it.
	for extra in (_CREATE_BREAKAWAY_FROM_JOB, 0):
		try:
			process = subprocess.Popen(
				[executable],
				stdin=subprocess.PIPE,
				stdout=subprocess.PIPE,
				stderr=subprocess.DEVNULL,
				close_fds=True,
				startupinfo=info,
				# Not the add-on's folder, which an update replaces.
				cwd=os.path.join(os.environ.get("SystemRoot", r"C:\Windows"), "System32"),
				env=env,
				creationflags=flags | extra,
			)
			break
		except PermissionError:
			if not extra:
				raise
	assert process is not None
	answer: dict = {}

	def read() -> None:
		try:
			process.stdin.write((json.dumps(config) + "\n").encode("utf-8"))
			process.stdin.close()
			answer.update(json.loads(process.stdout.readline() or b"{}"))
		except (OSError, ValueError) as e:
			answer["detail"] = str(e)

	reader = threading.Thread(target=read, name="whatsAppAccess.brokerStart", daemon=True)
	reader.start()
	reader.join(START_TIMEOUT_SECONDS)
	try:
		process.stdout.close()
	except OSError:
		pass
	if answer.get("broker") != "ready":
		if process.poll() is None:
			killTree(process.pid)
		raise BrokerError(f"The broker did not start: {answer.get('detail') or 'no answer'}")
	result = BrokerState(
		state["pipe"],
		state["token"],
		int(answer["brokerPid"]),
		int(answer["browserPid"]),
		os.path.basename(executable),
		browserExecutable,
	)
	writeState(dataDir, result)
	return result


# Connecting to the broker -------------------------------------------------------------------------------


class NamedPipeTransport:
	"""DevTools through the broker's named pipe: the same framing and methods as cdp.PipeTransport.

	Overlapped I/O, so one thread can wait for the next message while another sends.
	"""

	def __init__(self, handle: int) -> None:
		self._handle: int | None = handle
		self._buffer = b""
		self._sendLock = threading.Lock()
		self._closeLock = threading.Lock()
		self.closed = False
		# A command the last connection sent may still be answered after this one began.
		self.firstId = random.randrange(1, CLIENT_MAX_ID // 2)

	@classmethod
	def connect(cls, pipe: str, timeout: float = CONNECT_TIMEOUT_SECONDS) -> "NamedPipeTransport":
		import _winapi

		path = rf"\\.\pipe\{pipe}"
		deadline = time.monotonic() + timeout
		while True:
			try:
				handle = _winapi.CreateFile(
					path,
					_GENERIC_READ | _GENERIC_WRITE,
					0,
					0,
					_OPEN_EXISTING,
					_FILE_FLAG_OVERLAPPED | _SECURITY_SQOS_PRESENT | _SECURITY_IDENTIFICATION,
					0,
				)
				return cls(handle)
			except OSError as e:
				# Busy: the last connection, as of the add-on before NVDA reloaded it, is still letting go.
				left = deadline - time.monotonic()
				if getattr(e, "winerror", None) != _ERROR_PIPE_BUSY or left <= 0:
					raise
				try:
					_winapi.WaitNamedPipe(path, max(1, min(1000, int(left * 1000))))
				except OSError:
					# Timed out, or the pipe is gone: the next try says which.
					pass

	def serverPid(self) -> int:
		"""The id of the process that serves the pipe."""
		pid = wintypes.ULONG()
		kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
		kernel32.GetNamedPipeServerProcessId.argtypes = [wintypes.HANDLE, ctypes.POINTER(wintypes.ULONG)]
		if self._handle is None or not kernel32.GetNamedPipeServerProcessId(self._handle, ctypes.byref(pid)):
			return 0
		return pid.value

	def send(self, text: str) -> None:
		import _winapi

		with self._sendLock:
			if self.closed or self._handle is None:
				raise WebSocketError("Connection closed")
			data = text.encode("utf-8") + b"\0"
			try:
				while data:
					overlapped, _ = _winapi.WriteFile(self._handle, data, overlapped=True)
					written, error = overlapped.GetOverlappedResult(True)
					if error or not written:
						raise OSError(error, "The broker's pipe closed")
					data = data[written:]
			except OSError as e:
				self.closed = True
				raise WebSocketError(str(e)) from e

	def _read(self, timeout: float | None) -> bytes:
		import _winapi

		handle = self._handle
		if handle is None or self.closed:
			raise WebSocketError("Connection closed")
		try:
			overlapped, error = _winapi.ReadFile(handle, 65536, overlapped=True)
			if error == _ERROR_IO_PENDING and timeout is not None:
				waited = _winapi.WaitForSingleObject(overlapped.event, int(timeout * 1000))
				if waited == _WAIT_TIMEOUT:
					overlapped.cancel()
					overlapped.GetOverlappedResult(True)
					raise TimeoutError("The broker did not answer")
			read, error = overlapped.GetOverlappedResult(True)
		except OSError as e:
			self.closed = True
			raise WebSocketError(str(e)) from e
		if error in (_ERROR_BROKEN_PIPE, _ERROR_OPERATION_ABORTED) or (not read and error):
			self.closed = True
			raise WebSocketError("The broker's pipe closed")
		chunk = overlapped.getbuffer()
		if not chunk:
			self.closed = True
			raise WebSocketError("The broker's pipe closed")
		return bytes(chunk)

	def receive(self, timeout: float | None = None) -> str:
		"""The next message. Raises WebSocketError when the broker has gone."""
		end = self._buffer.find(b"\0")
		if end >= 0:
			message, self._buffer = self._buffer[:end], self._buffer[end + 1 :]
			return message.decode("utf-8", errors="replace")
		pieces = [self._buffer]
		size = len(self._buffer)
		self._buffer = b""
		while True:
			chunk = self._read(timeout)
			end = chunk.find(b"\0")
			size += len(chunk) if end < 0 else end
			if size > MAX_MESSAGE_BYTES:
				self.closed = True
				raise WebSocketError("Message too large")
			if end >= 0:
				pieces.append(chunk[:end])
				self._buffer = chunk[end + 1 :]
				return b"".join(pieces).decode("utf-8", errors="replace")
			pieces.append(chunk)

	def close(self) -> None:
		"""Stop: a read waiting in another thread ends, and that thread then closes the handle."""
		self.closed = True
		handle = self._handle
		if handle is not None and sys.platform == "win32":
			kernel32 = ctypes.WinDLL("kernel32")
			kernel32.CancelIoEx.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
			kernel32.CancelIoEx(handle, None)

	def closeReader(self) -> None:
		"""Let go of the pipe; the broker then waits for the add-on to come back."""
		import _winapi

		with self._closeLock:
			handle, self._handle = self._handle, None
		self.closed = True
		if handle is not None:
			try:
				_winapi.CloseHandle(handle)
			except OSError:
				pass

	def shutdown(self) -> None:
		"""Ask the broker to close the browser and exit, then let go."""
		try:
			self.send(json.dumps({"broker": "shutdown"}))
		except WebSocketError:
			pass
		self.close()
		self.closeReader()


def connect(state: BrokerState, timeout: float = CONNECT_TIMEOUT_SECONDS) -> tuple[NamedPipeTransport, dict]:
	"""Connect to the broker, check it is the one that was started, and show it the secret.

	:return: The transport, ready for DevTools, and the broker's welcome: its and the browser's ids.
	"""
	if not isBroker(state.brokerPid, state.executable):
		raise BrokerError("The broker is not running")
	try:
		transport = NamedPipeTransport.connect(state.pipe, timeout)
	except OSError as e:
		if getattr(e, "winerror", None) == _ERROR_PIPE_BUSY:
			raise BrokerBusy(f"The broker's pipe is in use: {e}") from e
		raise BrokerError(f"The broker's pipe: {e}") from e
	try:
		# Another program serving a pipe of that name, after the broker went, gets nothing.
		if transport.serverPid() != state.brokerPid:
			raise BrokerError("The pipe is not the broker's")
		transport.send(json.dumps({"broker": "hello", "token": state.token}))
		welcome = json.loads(transport.receive(timeout))
		if not isinstance(welcome, dict) or welcome.get("broker") != "welcome":
			raise BrokerError("The broker did not take the secret")
	except (WebSocketError, TimeoutError, ValueError) as e:
		transport.close()
		transport.closeReader()
		raise BrokerError(f"The broker did not answer: {e}") from e
	except BaseException:
		transport.close()
		transport.closeReader()
		raise
	return transport, welcome


def stopBroker(state: BrokerState, dataDir: str, transport: NamedPipeTransport | None = None) -> None:
	"""Have the broker close the browser and exit; force it when it does not."""
	if transport is not None and not transport.closed:
		transport.shutdown()
	elif isBroker(state.brokerPid, state.executable):
		try:
			# The broker lets go of the last connection first, which a busy page makes slow. Without being asked it
			# would not close the browser, and the browser would be ended the hard way below.
			other, _ = connect(state, timeout=10)
			other.shutdown()
		except OSError:
			pass
	# Browser.close, then up to twelve seconds for the browser to exit by itself, then taskkill.
	if not waitUntilGone(state.brokerPid, state.executable, 22):
		killTree(state.brokerPid)
		waitUntilGone(state.brokerPid, state.executable, 5)
	forgetState(dataDir, state)
