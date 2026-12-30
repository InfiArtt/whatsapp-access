# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""The connection to WhatsApp Web: finds its tab, installs pageBridge.js there and calls it.

Calls block until WhatsApp answers, so run them on a background thread, never on NVDA's main thread.
It imports nothing from NVDA, so it can be tested on its own.
"""

import base64
import contextlib
import hashlib
import json
import logging
import os
import re
import tempfile
import threading
import time
import uuid
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from typing import Any

from . import cdp, fileSafety
from .unsent import Unsent

EVENT_BINDING = "__waAccessEvent"
READY_TIMEOUT_SECONDS = 60.0
# How long WhatsApp must ask to be linked, while it still knows an account, before the user is asked.
LINK_SETTLES_SECONDS = 15
# Once WhatsApp is connected, it may still be loading the chats, which on a slow computer or a first
# sync of many chats takes minutes: the wait goes on this long while it does, within the plugin's
# CONNECT_STALE_SECONDS, after which it would start again.
LOADING_CHATS_TIMEOUT_SECONDS = 200.0
# What the page shows when it never becomes ready, for NVDA's log: no messages or names, only where the
# page is, whether WhatsApp's code loaded, and the start of what the page says, such as an error.
PAGE_DIAGNOSIS = """(() => {
	const out = { url: location.host + location.pathname, title: document.title, require: typeof window.require };
	try {
		out.socket = String(window.require("WAWebSocketModel").Socket.state);
	} catch (e) {
		out.socket = "error: " + String((e && e.message) || e).slice(0, 80);
	}
	try {
		const names = Object.keys(window.require("__debug").modulesMap);
		out.modules = names.length;
		out.socketModules = names.filter((n) => /Socket(Model)?$/.test(n)).slice(0, 8);
	} catch (e) {}
	try {
		out.chats = window.require("WAWebCollections").Chat.getModelsArray().length;
	} catch (e) {}
	out.bridge = !!window.__waAccess;
	out.text = String((document.body && document.body.innerText) || "").replace(/\\s+/g, " ").slice(0, 200);
	return out;
})()"""
UPLOAD_CHUNK_BYTES = 512 * 1024
# Files go through the browser's memory; WhatsApp's own limit for documents is higher.
MAX_FILE_BYTES = 200 * 2**20
# How often to ask the page how far a download or upload is.
PROGRESS_SECONDS = 1.0
# How often the add-on tells the page it is still there. The page gives up after 60 seconds.
HEARTBEAT_SECONDS = 20.0
# WhatsApp Web keeps about 100 to 300 MB of JavaScript. Every few minutes the add-on looks, and above
# this it asks the browser to give memory back, as Chromium does by itself when the computer runs low.
# Nothing is reloaded, so calls, recordings and uploads go on undisturbed.
MEMORY_CHECK_SECONDS = 300.0
MEMORY_TRIM_BYTES = 300 * 1024 * 1024
# While the WhatsApp window is closed nobody waits for WhatsApp, so memory is looked at more often and given back
# much sooner: whenever it grew this much since the last time, and once this long after the window closed.
IDLE_CHECK_SECONDS = 60.0
# A video's sound comes with the whole video, which on a slow connection takes minutes. Going on to another
# status, or closing them, ends the wait at once.
SOUND_DOWNLOAD_SECONDS = 600.0
IDLE_TRIM_GROWTH_BYTES = 30 * 1024 * 1024
IDLE_TRIM_DELAY_SECONDS = 10.0
# The same while WhatsApp is in use: giving memory back stops its page for a moment, which a call lets the user hear.
IN_USE_TRIM_GROWTH_BYTES = 100 * 1024 * 1024
# In the hidden browser nobody sees pictures, such as everyone's profile photo, so they are neither downloaded
# nor kept in memory. Each is answered with a one-pixel GIF rather than refused: WhatsApp asks its server for a
# new address when a photo fails. Only <img> pictures from the internet match; the photos, videos and voice
# messages the add-on opens are fetched another way, and pictures being sent never come from the internet.
PICTURE_PATTERNS = [{"urlPattern": "https://*", "resourceType": "Image"}]
BLANK_PICTURE = {
	"responseCode": 200,
	"responseHeaders": [
		{"name": "Content-Type", "value": "image/gif"},
		{"name": "Access-Control-Allow-Origin", "value": "*"},
	],
	"body": "R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7",
}
# On a slow connection WhatsApp's own code, several megabytes, takes minutes the first time. While parts of
# the page keep arriving, none taking longer than this, the wait goes on, as while the chats load.
PAGE_STALLED_SECONDS = 60.0
PAGE_PROGRESS = (
	'document.readyState + " " + performance.getEntriesByType("resource").length'
	' + " " + document.scripts.length + " " + typeof window.require'
)
BRIDGE_PATH = os.path.join(os.path.dirname(__file__), "pageBridge.js")
_BRIDGE_MISSING = 'typeof window.__waAccess === "undefined"'
# Video previews: a link to a video site, such as YouTube or TikTok, played in a tab of the hidden browser
# beside WhatsApp's, as WhatsApp plays them in a chat. Only these fixed scripts run there; nothing from the
# page reaches NVDA but the video's title, time and state.
PREVIEW_TIMEOUT_SECONDS = 25.0
# How long a video plays before its title is taken as it is, when the page still has only the site's name.
PREVIEW_TITLE_WAIT_SECONDS = 4.0
# What sites call their pages before, or besides, the video's own name.
_SITE_TITLES = {"tiktok - make your day", "tiktok", "youtube", "instagram", "facebook", "x", "vimeo"}
_TITLE_ENDINGS = (
	" | tiktok",
	" - youtube",
	" | instagram",
	" | facebook",
	" / x",
	" on vimeo",
	" - video dailymotion",
)
# Finds the page's video once it can play, plays it with sound once, through to its end, and keeps it. The
# page's other videos, as a feed's, are paused. A YouTube advert's end is not the video's.
_PREVIEW_START = """((volume) => {
	const videos = [...document.querySelectorAll("video")];
	let video = window.__waAccessPreview;
	if (!video || !video.isConnected) {
		video = videos.find((v) => v.readyState > 0 && v.duration > 0) || null;
		if (!video) return { found: false };
		window.__waAccessPreview = video;
		video.loop = false;
		video.addEventListener("ended", () => {
			if (!document.querySelector(".ad-showing")) window.__waAccessPreviewEnded = true;
		});
	}
	for (const other of videos) if (other !== video && !other.paused) other.pause();
	video.muted = false;
	video.volume = volume;
	if (video.paused && !window.__waAccessPreviewStarted) {
		window.__waAccessPreviewStarted = true;
		video.play().catch(() => {});
	}
	return { found: true, title: document.title };
})(%s)"""
# Where the video is: ended once it played to its end, when the page may go on to another video.
_PREVIEW_STATE = """(() => {
	const video = window.__waAccessPreview;
	if (!video) return { found: false };
	const ended = !!window.__waAccessPreviewEnded;
	if (ended && !video.paused) video.pause();
	return { found: true, ended: ended, paused: video.paused, time: video.currentTime || 0,
		duration: Number.isFinite(video.duration) ? video.duration : 0 };
})()"""
_PREVIEW_TOGGLE = """(() => {
	const video = window.__waAccessPreview;
	if (!video || window.__waAccessPreviewEnded) return "stopped";
	if (video.paused) { video.play().catch(() => {}); return "playing"; }
	video.pause();
	return "paused";
})()"""
_PREVIEW_VOLUME = """((volume) => {
	const video = window.__waAccessPreview;
	if (video) video.volume = volume;
	return !!video;
})(%s)"""
_PREVIEW_SEEK = """((seconds) => {
	const video = window.__waAccessPreview;
	if (!video) return false;
	const end = Number.isFinite(video.duration) ? video.duration : Infinity;
	video.currentTime = Math.max(0, Math.min(video.currentTime + seconds, end));
	return true;
})(%s)"""

_log = logging.getLogger(__name__)


class WhatsAppError(Exception):
	"""Something went wrong. code says what, for the add-on to explain to the user.

	Codes: noBrowser, refused, approvalTimedOut, noWhatsAppTab, notReady, disconnected, chatNotFound, emptyMessage, sendFailed,
	sendPending (it may still go out), notAccepted, timedOut, microphone, notRecording, noRecording, emptyRecording, mediaGone, noDownload, downloadTooLarge, saveFailed,
	notMarked, failed.
	"""

	def __init__(self, code: str, detail: str = "") -> None:
		super().__init__(f"{code}: {detail}" if detail else code)
		self.code = code
		self.detail = detail


def _codeFromPageError(description: str) -> WhatsAppError:
	"""pageBridge.js throws Error("code") or Error("code:detail"); the browser adds "Error: " and a stack."""
	firstLine = description.splitlines()[0] if description else ""
	firstLine = firstLine.removeprefix("Error: ")
	code, _, detail = firstLine.partition(":")
	known = {
		"chatNotFound",
		"emptyMessage",
		"sendFailed",
		"notAccepted",
		"microphone",
		"notRecording",
		"noRecording",
		"emptyRecording",
		"mediaGone",
		"noMedia",
		"messageNotFound",
		"alreadyRecording",
		"recording",
		"sampleRate",
		"cannotRevoke",
		"cannotForward",
		"notAPoll",
		"fileTooLarge",
		"noDownload",
		"notMine",
		"groupCall",
		"callNotStarted",
		"badNumber",
		"notOnWhatsApp",
		"noUpload",
		"oneOptionOnly",
		"inviteInvalid",
		"pageNotLoaded",
		"noMetaAi",
		"aiTimeout",
		"joinFailed",
		"channelNotFound",
		"callInProgress",
		"callLinkFailed",
		"noOngoingCall",
		"notReady",
		"notAdmin",
		"requestsUnavailable",
		"scheduleOff",
		"scheduleNotHere",
		"scheduleTime",
		"scheduleLimit",
		"scheduleFailed",
		"pollOptionOff",
		"pollEnded",
		"chatLocked",
		"lockNoCode",
		"lockWrongCode",
		"privacyFailed",
		"tagOff",
		"tagBad",
		"gifFailed",
	}
	if code in known:
		return WhatsAppError(code, detail)
	return WhatsAppError("failed", description[:500])


def uploadSeconds(size: int) -> float:
	"""How long to wait for a file of this many bytes to be sent, on a connection of about 0.5 Mbit/s."""
	return 300 + size / 60_000


def stillLoadingChats(state: dict, waited: float) -> bool:
	"""Whether WhatsApp is connected and only its chats are still loading, within the longer wait for that."""
	socket = str(state.get("socket") or "")
	connected = socket not in ("", "LOADING", "PAIRING") and not socket.startswith("UN")
	return connected and waited < LOADING_CHATS_TIMEOUT_SECONDS


def needsTrim(used: int, trimmedAt: int, idle: bool) -> bool:
	"""Whether to give memory back, with used bytes of JavaScript now and trimmedAt after the last time.

	Only growth counts: an account whose chats alone take more than the limit would otherwise pause every
	minute, or every few minutes of a call, for nothing.

	:param idle: The window is closed and there is no call, so a short pause bothers nobody.
	"""
	if idle:
		return used > trimmedAt + IDLE_TRIM_GROWTH_BYTES
	return used > MEMORY_TRIM_BYTES and used > trimmedAt + IN_USE_TRIM_GROWTH_BYTES


def stillLoadingPage(waited: float, sinceProgress: float) -> bool:
	"""Whether parts of WhatsApp's page still arrive, as on a slow connection, within the longer wait."""
	return sinceProgress < PAGE_STALLED_SECONDS and waited < LOADING_CHATS_TIMEOUT_SECONDS


def _bridgeWasMissing(error: WhatsAppError, function: str) -> bool:
	"""Whether a bridge call failed only because window.__waAccess was not there, so its function never ran.

	The page's own error for reading a function of undefined, thrown by the call's own expression: no
	stack frame but the expression itself, so not from inside the bridge.
	"""
	if error.code != "failed":
		return False
	lines = error.detail.splitlines()
	if not lines or lines[0] != f"TypeError: Cannot read properties of undefined (reading '{function}')":
		return False
	frames = [line.strip() for line in lines[1:] if line.strip()]
	return len(frames) <= 1 and all(frame.startswith("at <anonymous>:1:") for frame in frames)


def previewTitle(title: str) -> str:
	"""The video's name from its page's title, without the site's name; "" when the page has only that."""
	title = " ".join(title.split())
	lowered = title.lower()
	for ending in _TITLE_ENDINGS:
		if lowered.endswith(ending):
			title = title[: -len(ending)].rstrip()
			break
	return "" if title.lower() in _SITE_TITLES else title


@dataclass(frozen=True)
class HiddenOptions:
	"""How to set up the add-on's own hidden browser when connecting to it."""

	userAgent: str
	userAgentMetadata: dict
	url: str


def bridgeReferences(source: str) -> tuple[list[str], list[list]]:
	"""The WhatsApp code bundles pageBridge.js loads, and the WhatsApp modules and members each of its
	functions uses: [function, module, [member, ...]]. For checking that WhatsApp still has them all.
	"""
	bundles = sorted(
		set(re.findall(r'loadBundle\("([\w.]+)"\)', source))
		| set(re.findall(r'JSResourceForInteraction"\)\("([\w.]+)"\)', source))
		# Flows loaded with req("...Loadable").requireBundle(), which bring modules such as Forward's.
		| set(re.findall(r'req\("(\w+Loadable)"\)\.requireBundle\(\)', source))
	)
	refs: dict[tuple[str, str], set[str]] = {}
	function = ""
	for line in source.splitlines():
		found = re.match(r"	(?:async )?function (\w+)\(", line)
		if found:
			function = found.group(1)
		for module, chain in re.findall(r'req\("(\w+)"\)((?:\.[A-Za-z_$][\w$]*){0,2})', line):
			if module == "__debug":
				continue
			members = refs.setdefault((function, module), set())
			if chain:
				members.add(chain[1:])
	return bundles, [[f, m, sorted(c)] for (f, m), c in sorted(refs.items())]


class WhatsAppSession:
	"""One connection to the WhatsApp Web tab. Listeners run on the connection's reader thread."""

	def __init__(
		self,
		onEvent: Callable[[dict], None] | None = None,
		onDisconnect: Callable[[], None] | None = None,
		findBrowsers: Callable[[], list[cdp.DebuggableBrowser]] = cdp.findDebuggableBrowsers,
		openConnection: Callable[..., cdp.CdpConnection] = cdp.CdpConnection.open,
	) -> None:
		self._onEvent = onEvent
		self._onDisconnect = onDisconnect
		self._findBrowsers = findBrowsers
		self._openConnection = openConnection
		self._connection: cdp.CdpConnection | None = None
		self._sessionId: str | None = None
		self._targetId: str | None = None
		self._mainContextId: int | None = None
		"""The JavaScript context of WhatsApp's own page, once known. Events are taken only from it."""
		self._lock = threading.Lock()
		self.browserName = ""
		self._closing = False
		self._bridgeSource: str | None = None
		self._bridgeHash = ""
		"""A hash of pageBridge.js, kept in the page, so a copy from an older version of the add-on is replaced."""
		self.missingFeatures: list[str] = []
		"""What the bridge could not hook because WhatsApp changed it, such as "reactions: ..."."""
		self.quietWhatsAppNotifications = False
		self.showNumbers = False
		self._hiddenBrowser = False
		"""Connected to the add-on's own hidden browser, whose other tabs are closed."""
		self.notContactWords = "not a contact"
		self.unknownPersonWords = "unknown person"
		"""Said after the name of someone outside the contacts; the plugin sets it in the user's language."""
		self.linked = False
		self.callAudio: tuple[str, str] = ("", "whatsapp")
		self.speaker = ""
		# How loud the other person is in calls, in percent; kept for the next connection.
		self.callVolume = 100
		self._heartbeat: threading.Thread | None = None
		self._memoryGuard: threading.Thread | None = None
		self._inCall = False
		self._windowOpen = False
		self._trimmedAt = 0
		"""The bytes of JavaScript in use after memory was last given back."""
		# The tab playing a video from a link, its session, and while it is being opened.
		self._previewTargetId: str | None = None
		self._previewSessionId: str | None = None
		self._openingPreview = False
		self.unsent = Unsent()
		"""What the user wrote or chose and has not sent; here, so it outlives the window."""
		self._previewLock = threading.Lock()
		# Counts videos opened and closed, so that closing one never closes a later one.
		self._previewGeneration = 0

	@property
	def connected(self) -> bool:
		return self._connection is not None and not self._connection.closed and self._sessionId is not None

	def debuggableBrowsers(self) -> list[cdp.DebuggableBrowser]:
		return self._findBrowsers()

	def connect(
		self, target: cdp.DebuggableBrowser | cdp.PipeBrowser, hidden: HiddenOptions | None = None
	) -> str:
		"""Connect to the browser, which may ask the user first, then attach to WhatsApp Web.

		target is the user's own browser, reached through its debugging port, or the add-on's hidden
		browser, reached through its pipe.

		With hidden, the browser is the add-on's own: it may still be on a blank page, and it gets
		Chrome's user agent before WhatsApp opens. Returns "ready", or "needsLink" when WhatsApp waits
		to be linked to a phone.
		"""
		with self._lock:
			if self.connected:
				return "ready" if self.linked else "needsLink"
			self._closing = False
			self._hiddenBrowser = False
			try:
				connection = self._openConnection(
					target, onEvent=self._handleEvent, onClose=self._handleClose
				)
			except cdp.HandshakeRefused as e:
				raise WhatsAppError("refused", e.status) from e
			except TimeoutError as e:
				raise WhatsAppError("approvalTimedOut") from e
			except cdp.WebSocketError as e:
				# Brave closes the connection when the user chooses Cancel.
				raise WhatsAppError("refused", str(e)) from e
			except OSError as e:
				raise WhatsAppError("noBrowser", str(e)) from e
			except cdp.Disconnected as e:
				# The browser closed before the connection was made, as when it is stopped meanwhile.
				raise WhatsAppError("disconnected", str(e)) from e
			self.browserName = target.browser.name
			try:
				pages = []
				# A hidden browser on a new profile may not have opened its first page yet.
				for _attempt in range(20 if hidden is not None else 1):
					targets = connection.call("Target.getTargets")["targetInfos"]
					pages = [
						t for t in targets if t.get("type") == "page" and cdp.isWhatsAppUrl(t.get("url", ""))
					]
					if not pages and hidden is not None:
						pages = [t for t in targets if t.get("type") == "page"]
					if pages or hidden is None:
						break
					time.sleep(0.5)
				if not pages:
					raise WhatsAppError("noWhatsAppTab")
				# The hidden browser, kept by the broker while NVDA restarted, still has WhatsApp open, perhaps
				# with a call in it: it is taken up as it is, never loaded again.
				resumed = bool(getattr(target, "resumed", False)) and cdp.isWhatsAppUrl(
					pages[0].get("url", "")
				)
				self._targetId = pages[0]["targetId"]
				self._mainContextId = None
				attached = connection.call(
					"Target.attachToTarget", {"targetId": self._targetId, "flatten": True}
				)
				self._sessionId = attached["sessionId"]
				self._connection = connection
				self._call("Runtime.addBinding", {"name": EVENT_BINDING})
				self._call("Runtime.enable")
				if hidden is not None:
					# The hidden browser cannot ask the user; WhatsApp may use the microphone, nothing else may.
					connection.call(
						"Browser.grantPermissions",
						{
							"origin": hidden.url.rstrip("/"),
							# durableStorage: WhatsApp asks the browser to keep its data, the login among it, and a
							# hidden browser says no by itself. Data not kept may be removed when the disk is full.
							"permissions": ["audioCapture", "notifications", "durableStorage"],
						},
					)
					# WhatsApp's tab must be the one in front: Chromium does not load media in a tab behind
					# another, so voice messages never started. Blank tabs gathered in the profile (it reopens
					# them on start) and from pages WhatsApp opened; nobody can see them in a hidden browser.
					self._hiddenBrowser = True
					self._closeOtherTabs(connection)
					connection.call("Target.setDiscoverTargets", {"discover": True})
					# Emulation, not Network: the Network domain, once enabled, would keep response bodies and send
					# every WebSocket frame over the pipe for as long as WhatsApp runs.
					self._call(
						"Emulation.setUserAgentOverride",
						{"userAgent": hidden.userAgent, "userAgentMetadata": hidden.userAgentMetadata},
					)
					try:
						self._call("Fetch.enable", {"patterns": PICTURE_PATTERNS})
					except WhatsAppError as e:
						# WhatsApp works with its pictures too, only heavier.
						_log.info(f"WhatsApp Access: pictures are not held back: {e}")
					# The override applies from the next load, so WhatsApp always opens with it.
					if not resumed:
						self._call("Page.navigate", {"url": hidden.url})
			except WhatsAppError:
				self._sessionId = None
				self._connection = None
				connection.close()
				raise
			except cdp.CdpError as e:
				self._sessionId = None
				self._connection = None
				connection.close()
				raise WhatsAppError("failed", str(e)) from e
		if self._memoryGuard is None or not self._memoryGuard.is_alive():
			self._memoryGuard = threading.Thread(
				target=self._guardMemory, name="whatsAppAccess.memory", daemon=True
			)
			self._memoryGuard.start()
		try:
			return self.installBridge()
		except BaseException:
			# Otherwise the session would count as connected with no bridge: the next connect would answer
			# "needsLink" at once, and a retry that stops the browser would be reported as a lost connection.
			self.close()
			raise

	def _applySettings(self) -> None:
		"""Tell a page that was just loaded what the user's settings are. One that WhatsApp changed so that it
		cannot be set does not keep the rest from working."""
		sound = {
			"microphone": self.callAudio[0],
			"processing": self.callAudio[1],
			"speaker": self.speaker,
			"volume": self.callVolume / 100,
		}
		for name, apply in (
			("notifications", lambda: self.setQuietNotifications(self.quietWhatsAppNotifications)),
			("numbers", lambda: self.setShowNumbers(self.showNumbers)),
			("low data", lambda: self._hiddenBrowser and self._bridge("setLowData", True)),
			("lasting storage", lambda: self._hiddenBrowser and self._keepLogin()),
			("call sound", lambda: self._bridge("setCallAudio", sound)),
		):
			try:
				apply()
			except WhatsAppError as e:
				if e.code == "disconnected":
					raise
				_log.warning(f"WhatsApp Access: could not set {name}: {e}")

	def _keepLogin(self) -> None:
		"""Have the browser keep WhatsApp's data, with the login in it, also when the disk is nearly full."""
		if not self._bridge("keepStorage"):
			_log.warning("WhatsApp Access: the browser does not promise to keep the WhatsApp login")

	def storageState(self) -> dict:
		"""What is left of WhatsApp's data in the browser, for the log when it asks to be linked: the names of
		its databases, whether the browser promised to keep them, and whether it knows an account."""
		try:
			return self._evaluate("window.__waAccess.storageState()") or {}
		except WhatsAppError as e:
			return {"error": e.code}

	def installBridge(self) -> str:
		"""Install pageBridge.js and wait until WhatsApp has loaded its chats.

		Returns "ready", or "needsLink" when WhatsApp is waiting to be linked to a phone.
		"""
		if self._bridgeSource is None:
			with open(BRIDGE_PATH, encoding="utf-8") as file:
				self._bridgeSource = file.read()
			self._bridgeHash = hashlib.sha256(self._bridgeSource.encode("utf-8")).hexdigest()[:16]
		hashLiteral = json.dumps(self._bridgeHash)
		started = time.monotonic()
		deadline = started + READY_TIMEOUT_SECONDS
		progress, progressAt = None, started
		linkAskedAt: float | None = None
		while True:
			# The page may still be loading, or loading again: install the bridge until it is there. A bridge
			# from another version of the add-on, left in a page that stayed open, is replaced: the new
			# copy unhooks the old one first.
			try:
				if not self._evaluate(
					f"!!(window.__waAccess && window.__waAccess.sourceHash === {hashLiteral})"
				):
					self._evaluate(self._bridgeSource)
					self._evaluate(f"window.__waAccess.sourceHash = {hashLiteral}")
				state = self._evaluate("window.__waAccess.authState()") or {}
			except WhatsAppError as e:
				if e.code == "disconnected":
					raise
				state = {}
			if not state.get("needsLink"):
				linkAskedAt = None
			else:
				# With an account still noted here, WhatsApp may only be passing through its login page on the way
				# to the chats: the user is asked to link again only when it stays there.
				linkAskedAt = linkAskedAt or time.monotonic()
				if not state.get("account") or time.monotonic() - linkAskedAt >= LINK_SETTLES_SECONDS:
					self.linked = False
					return "needsLink"
			if state.get("ready") and self._evaluate("window.__waAccess.install()"):
				self.linked = True
				self.missingFeatures = list(self._evaluate("window.__waAccess.missingFeatures()") or [])
				if self.missingFeatures:
					_log.warning(
						f"WhatsApp Access: WhatsApp changed; turned off: {'; '.join(self.missingFeatures)}"
					)
				self._applySettings()
				return "ready"
			try:
				latest = self._evaluate(PAGE_PROGRESS)
			except WhatsAppError as e:
				if e.code == "disconnected":
					raise
				latest = progress
			now = time.monotonic()
			if latest != progress:
				progress, progressAt = latest, now
			if (
				now > deadline
				and not stillLoadingChats(state, now - started)
				and not stillLoadingPage(now - started, now - progressAt)
			):
				diagnosis = self._diagnosePage()
				# What the page shows may be chats: names and messages stay out of NVDA's log, which users
				# attach to bug reports.
				shown = {key: value for key, value in diagnosis.items() if key != "text"}
				_log.warning(f"WhatsApp Access: WhatsApp Web did not become ready: {state} {shown}")
				if not str(diagnosis.get("url") or "").startswith("web.whatsapp.com"):
					# The page is not WhatsApp at all: the browser's error page, such as no connection or a
					# firewall blocking it. What it says is passed on, rather than "still loading".
					raise WhatsAppError(
						"pageNotLoaded", str(diagnosis.get("text") or diagnosis.get("url") or "")[:200]
					)
				raise WhatsAppError("notReady", str(shown)[:500])
			time.sleep(0.5)

	def _diagnosePage(self) -> dict:
		"""What the page shows, for the log when it never becomes ready; see PAGE_DIAGNOSIS."""
		try:
			return self._evaluate(PAGE_DIAGNOSIS) or {}
		except WhatsAppError as e:
			return {"error": e.code}

	def requestLinkCode(self, phone: str) -> str:
		"""The code to type on the phone to link this browser to WhatsApp. The phone shows a notification."""
		return self._bridge("requestLinkCode", phone, timeout=60)

	def waitUntilLinked(self, timeout: float) -> bool:
		"""After the code was typed on the phone: wait for WhatsApp to load the chats, then install."""
		deadline = time.monotonic() + timeout
		while time.monotonic() < deadline:
			try:
				state = self._evaluate("window.__waAccess ? window.__waAccess.authState() : null") or {}
			except WhatsAppError as e:
				if e.code == "disconnected":
					raise
				state = {}
			if not state:
				# The page reloads once linked; put the bridge back.
				try:
					self._evaluate(self._bridgeSource or "")
				except WhatsAppError:
					pass
			elif state.get("ready"):
				return self.installBridge() == "ready"
			time.sleep(1)
		return False

	def logout(self) -> None:
		"""Unlink this browser from the phone, as WhatsApp Web's Log out does."""
		self._bridge("logout", timeout=60)

	def setQuietNotifications(self, quiet: bool) -> None:
		"""Hold back WhatsApp's own banner and sound for new messages while the add-on reads them out.

		The page lets them through again if the add-on stops checking in, for example when NVDA exits.
		"""
		self.quietWhatsAppNotifications = quiet
		if not self.connected:
			return
		self._bridge("quietNotifications", quiet)
		if quiet and (self._heartbeat is None or not self._heartbeat.is_alive()):
			self._heartbeat = threading.Thread(
				target=self._beat, name="whatsAppAccess.heartbeat", daemon=True
			)
			self._heartbeat.start()

	def setShowNumbers(self, show: bool) -> None:
		"""Name people outside the contacts with their phone number before "~" and their own name, or not."""
		self.showNumbers = show
		if self.connected:
			self._bridge("setShowNumbers", show, self.notContactWords, self.unknownPersonWords)

	def _beat(self) -> None:
		while self.connected and self.quietWhatsAppNotifications:
			try:
				self._bridge("heartbeat")
			except WhatsAppError:
				pass
			time.sleep(HEARTBEAT_SECONDS)

	def _guardMemory(self) -> None:
		"""Keep the hidden browser's memory down through long sessions, such as a call all night."""
		waited = 0.0
		while not self._closing:
			time.sleep(5)
			waited += 5
			idle = not self._windowOpen and not self._inCall
			if waited < (IDLE_CHECK_SECONDS if idle else MEMORY_CHECK_SECONDS) or not self.connected:
				continue
			waited = 0.0
			try:
				used = self.memoryInUse()
				if needsTrim(used, self._trimmedAt, idle):
					self.trimMemory()
			except WhatsAppError:
				pass

	def memoryInUse(self) -> int:
		"""The bytes of JavaScript WhatsApp Web uses now."""
		return int(self._call("Runtime.getHeapUsage").get("usedSize", 0))

	def trimMemory(self) -> None:
		"""Ask the browser to free what it can: caches, and memory nothing uses any more."""
		if not self._windowOpen and not self._inCall:
			try:
				self._bridge("releaseCaches")
			except WhatsAppError:
				# Not linked yet, or WhatsApp changed: the rest still helps.
				pass
		self._call("Memory.simulatePressureNotification", {"level": "critical"})
		self._call("HeapProfiler.collectGarbage")
		self._trimmedAt = self.memoryInUse()

	def setWindowOpen(self, isOpen: bool) -> None:
		"""Whether the WhatsApp window is open. Shortly after it closes, WhatsApp's memory is given back."""
		self._windowOpen = isOpen
		if isOpen:
			return

		def trim() -> None:
			time.sleep(IDLE_TRIM_DELAY_SECONDS)
			if self._windowOpen or self._inCall or not self.connected:
				return
			try:
				self.trimMemory()
			except WhatsAppError:
				pass

		threading.Thread(target=trim, name="whatsAppAccess.trimIdle", daemon=True).start()

	def _trimSoon(self) -> None:
		def trim() -> None:
			try:
				self.trimMemory()
			except WhatsAppError:
				pass

		threading.Thread(target=trim, name="whatsAppAccess.trim", daemon=True).start()

	def close(self) -> None:
		self._closing = True
		connection = self._connection
		self._connection = None
		self._sessionId = None
		if connection is not None:
			connection.close()

	# Events ---------------------------------------------------------------------------------------------

	def _closeOtherTabs(self, connection: Any) -> None:
		"""In the hidden browser, close every tab but WhatsApp's and bring WhatsApp's to the front."""
		for target in connection.call("Target.getTargets")["targetInfos"]:
			if target.get("type") == "page" and target.get("targetId") != self._targetId:
				try:
					connection.call("Target.closeTarget", {"targetId": target["targetId"]})
				except cdp.CdpError:
					pass
		self._call("Page.bringToFront")

	def _closeNewTab(self, targetId: str) -> None:
		def close() -> None:
			connection = self._connection
			if connection is None:
				return
			try:
				connection.call("Target.closeTarget", {"targetId": targetId})
				self._call("Page.bringToFront")
			except (cdp.CdpError, WhatsAppError, OSError):
				pass

		# Not on the thread that delivers events, which would wait for its own answer.
		threading.Thread(target=close, name="whatsAppAccess.closeTab", daemon=True).start()

	def _handleEvent(self, method: str, params: dict, sessionId: str | None) -> None:
		if (
			method == "Target.targetCreated"
			and self._hiddenBrowser
			and params.get("targetInfo", {}).get("type") == "page"
			and params["targetInfo"].get("targetId") != self._targetId
			and not self._openingPreview
			and params["targetInfo"].get("targetId") != self._previewTargetId
		):
			# A tab WhatsApp opened in the hidden browser would put WhatsApp's behind it.
			self._closeNewTab(params["targetInfo"]["targetId"])
			return
		if sessionId != self._sessionId:
			if method == "Target.detachedFromTarget" and params.get("sessionId") == self._sessionId:
				self._lost()
			return
		if method == "Fetch.requestPaused":
			connection = self._connection
			if connection is not None:
				connection.notify(
					"Fetch.fulfillRequest", {"requestId": params.get("requestId"), **BLANK_PICTURE}, sessionId
				)
			return
		if method == "Runtime.bindingCalled" and params.get("name") == EVENT_BINDING:
			contextId = params.get("executionContextId")
			if self._mainContextId is None or contextId != self._mainContextId:
				# A frame inside the page, or a script in another world, called the binding: whatever it
				# says, such as a message or a call, did not come from the bridge, so NVDA must not say it.
				# Until WhatsApp's own context is known, nothing can be told apart, so nothing is taken.
				return
			try:
				event = json.loads(params.get("payload", ""))
			except ValueError:
				return
			if event.get("type") == "call":
				inCall = bool(event.get("call"))
				if self._inCall and not inCall:
					# A call leaves much behind it, the longer it was the more; give it back at once.
					self._trimSoon()
				self._inCall = inCall
			if self._onEvent is not None:
				self._onEvent(event)
		elif method == "Runtime.executionContextCreated":
			context = params.get("context", {})
			auxData = context.get("auxData", {})
			isWhatsApp = cdp.isWhatsAppOrigin(context.get("origin", ""))
			if auxData.get("isDefault") and isWhatsApp and auxData.get("frameId") == self._targetId:
				# The page's own frame: in Chromium a page's main frame has the page target's id.
				self._mainContextId = context.get("id")
				isPage = True
			else:
				isPage = False
			if auxData.get("isDefault") and isWhatsApp:
				# The page was loaded again: install the bridge again, off the reader thread.
				threading.Thread(
					target=self._reinstall, args=(isPage,), name="whatsAppAccess.reinstall", daemon=True
				).start()

	def _reinstall(self, isPage: bool) -> None:
		"""
		:param isPage: The page itself was loaded, not only a frame in it.
		"""
		if isPage and self._inCall:
			# A call does not outlive the page it was in, and the new page knows nothing of it.
			self._inCall = False
			if self._onEvent is not None:
				self._onEvent({"type": "call", "call": None})
		try:
			state = self.installBridge()
		except (WhatsAppError, cdp.CdpError) as e:
			if self.connected:
				_log.warning(
					f"WhatsApp Access: WhatsApp loaded its page again, and the add-on could not follow: {e}"
				)
			return
		self.linked = state == "ready"
		if self._onEvent is not None:
			if isPage:
				self._onEvent({"type": "pageReloaded", "ready": self.linked})
			self._onEvent({"type": "chatsChanged"})

	def _handleClose(self) -> None:
		self._lost()

	def _lost(self) -> None:
		wasConnected = self._sessionId is not None
		self._sessionId = None
		self._inCall = False
		connection, self._connection = self._connection, None
		if connection is not None and not connection.closed:
			# WhatsApp's page detached while the browser stayed: let go of the connection rather than leave
			# its reader thread behind. For the hidden browser this closes the pipe, and the next start
			# brings a fresh browser.
			connection.close()
		if wasConnected and not self._closing and self._onDisconnect is not None:
			self._onDisconnect()

	# Calls ----------------------------------------------------------------------------------------------

	def _call(
		self, method: str, params: dict | None = None, timeout: float = cdp.COMMAND_TIMEOUT_SECONDS
	) -> dict:
		connection, sessionId = self._connection, self._sessionId
		if connection is None or sessionId is None:
			raise WhatsAppError("disconnected")
		try:
			return connection.call(method, params, sessionId, timeout)
		except cdp.Disconnected as e:
			raise WhatsAppError("disconnected", str(e)) from e
		except cdp.TimedOut as e:
			raise WhatsAppError("timedOut", str(e)) from e
		except cdp.CdpError as e:
			raise WhatsAppError("failed", str(e)) from e

	def _evaluate(self, expression: str, timeout: float = cdp.COMMAND_TIMEOUT_SECONDS) -> Any:
		result = self._call(
			"Runtime.evaluate",
			{"expression": expression, "awaitPromise": True, "returnByValue": True, "userGesture": True},
			timeout,
		)
		details = result.get("exceptionDetails")
		if details:
			description = details.get("exception", {}).get("description") or details.get("text", "")
			raise _codeFromPageError(description)
		return result.get("result", {}).get("value")

	def _bridge(self, function: str, *args: Any, timeout: float = cdp.COMMAND_TIMEOUT_SECONDS) -> Any:
		arguments = ", ".join(json.dumps(a) for a in args)
		expression = f"window.__waAccess.{function}({arguments})"
		try:
			return self._evaluate(expression, timeout)
		except WhatsAppError as e:
			# The page was reloaded and the bridge was not back yet when the call started. Only then is the
			# call tried again: the function never ran, so nothing can be sent twice. The same when WhatsApp's
			# own code was not loaded yet (notReady): the function stopped before it could do anything. A page
			# that reloaded while the function ran ("Execution context was destroyed") may have sent already.
			missing = e.code == "notReady" or (
				_bridgeWasMissing(e, function) and self._evaluate(_BRIDGE_MISSING)
			)
			if missing and self.installBridge() == "ready":
				return self._evaluate(expression, timeout)
			raise

	def _send(self, function: str, *args: Any, timeout: float) -> Any:
		"""A bridge call that sends something. WhatsApp goes on with it when the add-on stops waiting, such as
		without a connection: that is sendPending, not a failure, or the user would send it twice."""
		try:
			return self._bridge(function, *args, timeout=timeout)
		except WhatsAppError as e:
			if e.code == "timedOut":
				raise WhatsAppError("sendPending") from e
			if e.code == "sendFailed":
				# WhatsApp's reasons, which name nobody; the user hears them in short.
				_log.warning(f"WhatsApp Access: {function}: WhatsApp did not send it: {e.detail}")
			raise

	def chats(self, archived: bool = False) -> list[dict]:
		return self._bridge("chats", {"archived": archived})

	def closeInWhatsApp(self, chatId: str) -> None:
		"""Close the chat in WhatsApp Web's own hidden view, which keeps it drawn and in memory until then."""
		self._bridge("closeInWhatsApp", chatId)

	def messages(self, chatId: str, count: int = 50) -> list[dict]:
		return self._bridge("messages", chatId, count, timeout=60)

	def loadEarlier(self, chatId: str, beforeId: str, beforeTime: float = 0) -> list[dict]:
		"""beforeTime is the time of that message, for when it is gone meanwhile."""
		return self._bridge("loadEarlier", chatId, beforeId, beforeTime, timeout=60)

	def sendText(
		self, chatId: str, text: str, quotedId: str = "", mentions: list[dict] | None = None
	) -> None:
		"""Send text, as a reply to quotedId if given. mentions are {id, name} of people written as "@name"."""
		self._send("sendText", chatId, text, quotedId, mentions or [], timeout=60)

	def mentionChoices(self, chatId: str) -> dict:
		"""people: a group's people, for @mentions; everyone: whether the user may write @all."""
		return self._bridge("mentionChoices", chatId)

	def participants(self, chatId: str, includeAbout: bool = False) -> list[dict]:
		"""The people in a group other than the user: id, name (as saved in contacts) and pushname."""
		return self._bridge("participants", chatId, includeAbout)

	def messageActions(self, messageId: str) -> dict:
		"""Which of WhatsApp's message menu items apply: star, starred, forward, edit, deleteForEveryone, react,
		text."""
		return self._bridge("messageActions", messageId)

	def setTyping(self, chatId: str, state: str) -> None:
		"""Show the other person that the user is typing ("composing"), recording, or stopped ("paused")."""
		self._bridge("setTyping", chatId, state)

	def forward(self, messageIds: list[str], chatIds: list[str]) -> dict:
		"""Forward the messages WhatsApp lets be forwarded: forwarded and skipped say how many of each.

		Fails with cannotForward when none of them may be.
		"""
		return self._send("forward", messageIds, chatIds, timeout=120)

	def messageReceipts(self, messageId: str) -> dict:
		"""For one of the user's messages: who received, read and played it, and when."""
		return self._bridge("messageReceipts", messageId)

	def chatWithNumber(self, phone: str) -> dict:
		"""The chat with a phone number, made if needed. Fails with notOnWhatsApp."""
		return self._bridge("chatWithNumber", phone, timeout=60)

	def chatWithGroupMember(self, groupId: str, memberId: str) -> dict:
		"""Find or create the direct chat with the selected group member."""
		return self._bridge("chatWithGroupMember", groupId, memberId, timeout=60)

	def chatWithContact(self, contactId: str) -> dict:
		"""The chat with a saved contact from contactChoices whose number WhatsApp does not show."""
		return self._bridge("chatWithContact", contactId, timeout=60)

	def saveContact(self, phone: str, firstName: str, lastName: str, toPhone: bool) -> dict:
		"""Save a contact, also in the phone's contacts when toPhone is set; returns the chat with them.

		Fails with badNumber or notOnWhatsApp.
		"""
		return self._bridge("saveContact", phone, firstName, lastName, toPhone, timeout=60)

	def groupMemberInfo(self, groupId: str, memberId: str) -> dict:
		"""Read a member's profile from the group without opening a direct chat."""
		return self._bridge("groupMemberInfo", groupId, memberId)

	def linkInfo(self, url: str) -> dict:
		"""What a WhatsApp link leads to, without acting on it. kind is group (code, name, description,
		community, size, inGroup, needsApproval, requested, chat when joined), channel (chat, name,
		description, followers, following), chat (phone, text), call (video) or unsupported."""
		return self._bridge("linkInfo", url, timeout=60)

	def describePhoto(self, messageId: str, question: str) -> str:
		"""Sends a message's photo to the chat with Meta AI with a question, and returns its answer.

		Fails with noMetaAi when the user has no chat with Meta AI, aiTimeout when it does not answer."""
		return self._bridge("describePhoto", messageId, question, timeout=150)

	def joinGroupLink(self, code: str) -> dict:
		"""Joins a group from its invite code. Returns chat, or requested when admins approve members."""
		return self._bridge("joinGroupLink", code, timeout=60)

	def replies(self, messageId: str) -> list[dict]:
		"""The replies to a community announcement, oldest first: id, fromMe, sender, text, revoked, t."""
		return self._bridge("replies", messageId, timeout=60)

	def sendReply(self, messageId: str, text: str) -> None:
		"""Replies to a community announcement, as WhatsApp's replies view does."""
		self._send("sendReply", messageId, text, timeout=60)

	def markAllRead(self) -> int:
		"""Marks every unread chat read, archived ones too, and sends read receipts. Returns how many."""
		return self._bridge("markAllRead", timeout=180)

	def searchMessages(self, chatId: str, query: str, batches: int = 10) -> list[dict]:
		return self._bridge("searchMessages", chatId, query, batches, timeout=120)

	def allMessages(self, chatId: str) -> list[dict]:
		return self._bridge("allMessages", chatId)

	def messagesUntil(self, chatId: str, messageId: str) -> list[dict]:
		"""Every loaded message of a chat, older ones loaded until messageId is among them."""
		return self._bridge("messagesUntil", chatId, messageId, 100, timeout=180)

	def reactions(self, messageId: str) -> list[dict]:
		"""Each emoji on a message, how many chose it, and whether the user did (mine)."""
		return self._bridge("reactions", messageId)

	def react(self, messageId: str, emoji: str) -> None:
		"""React with an emoji, or remove the user's reaction with an empty one."""
		self._bridge("react", messageId, emoji, timeout=60)

	def star(self, messageId: str, starred: bool) -> None:
		self._bridge("star", messageId, starred)

	def editText(self, messageId: str, text: str, mentions: list[dict] | None = None) -> None:
		"""mentions: the people added while editing, as for sendText. Those it had stay while they are written."""
		self._bridge("editText", messageId, text, mentions or [], timeout=60)

	def deleteMessage(self, messageId: str, forEveryone: bool) -> dict | None:
		"""Delete a message for the user, or for everyone.

		:return: For everyone, the message as WhatsApp shows it now ("This message was deleted"), when it
			did so within a few seconds; else None.
		"""
		result = self._bridge("deleteMessage", messageId, forEveryone)
		return result if isinstance(result, dict) else None

	def messagesActions(self, messageIds: list[str]) -> dict:
		"""For several messages: deleteForEveryone (all may be), star (any may be), allStarred, and
		forwardable, the ids of those that may be forwarded."""
		return self._bridge("messagesActions", messageIds)

	def deleteMessages(self, messageIds: list[str], forEveryone: bool) -> None:
		self._bridge("deleteMessages", messageIds, forEveryone, timeout=60)

	def starMessages(self, messageIds: list[str], starred: bool) -> None:
		self._bridge("starMessages", messageIds, starred)

	def chatsAction(self, chatIds: list[str], action: str, seconds: int = 0) -> dict:
		"""chatAction for several chats, and "delete". Returns done and skipped (groups still joined)."""
		return self._bridge("chatsAction", chatIds, action, seconds, timeout=120)

	# Starred messages, channels and communities

	def starredMessages(self) -> list[dict]:
		"""All starred messages, newest first, each with chatTitle."""
		return self._bridge("starredMessages", timeout=60)

	def channels(self) -> list[dict]:
		"""The channels the user follows, as chats with isChannel, canPost, followers and verified."""
		return self._bridge("channels")

	def searchChannels(self, text: str) -> list[dict]:
		return self._bridge("searchChannels", text, timeout=60)

	def followChannel(self, channelId: str, follow: bool) -> None:
		self._bridge("followChannel", channelId, follow, timeout=60)

	def communities(self) -> list[dict]:
		"""Communities with their groups: announcement, joined, needsApproval and requested for each."""
		return self._bridge("communities", timeout=90)

	def joinCommunityGroup(self, communityId: str, groupId: str) -> str:
		"""Returns "joined", or "requested" when the community's admins approve new members."""
		return self._bridge("joinCommunityGroup", communityId, groupId, timeout=60)

	# Groups and chats

	def chatAbilities(self, chatId: str) -> dict:
		"""What the user may do in a chat: admin, canAdd, favorite, ephemeral, blocked and so on."""
		return self._bridge("chatAbilities", chatId)

	def groupAbilities(self, chatId: str) -> dict:
		"""As chatAbilities, once the group is brought up to date from WhatsApp's server, with its title.
		upToDate is False when WhatsApp did not answer: the description may then be an old one. ofCommunity: the
		description is the community's, as in its announcement group. report: what happened, for the log."""
		return self._bridge("groupAbilities", chatId)

	def checkFeatures(self) -> dict:
		"""Whether WhatsApp still has what each feature uses.

		version: WhatsApp Web's version; results: [function, what, missing part, status] for each.
		"""
		with open(BRIDGE_PATH, encoding="utf-8") as file:
			bundles, refs = bridgeReferences(file.read())
		return self._bridge("checkFeatures", bundles, refs, timeout=120)

	def contactChoices(self) -> list[dict]:
		return self._bridge("contactChoices")

	def createGroup(self, title: str, contactIds: list[str]) -> dict:
		"""Returns chatId, and failed: how many people could not be added (WhatsApp offers to invite them)."""
		return self._bridge("createGroup", title, contactIds, timeout=90)

	def joinRequests(self, chatId: str) -> list[dict]:
		"""Who asked to join a group the user is an admin of, the longest waiting first: id, name, t, and
		addedBy when someone in the group asked for them."""
		return self._bridge("joinRequests", chatId, timeout=60) or []

	def answerJoinRequests(self, chatId: str, ids: list[str], approve: bool) -> dict:
		"""Let people in who asked to join, or not.

		:return: done and gone (no longer waiting), as counts; failed, names; code, WhatsApp's error for those.
		"""
		return self._bridge("answerJoinRequests", chatId, ids, approve, timeout=120) or {}

	def changeParticipants(self, chatId: str, action: str, ids: list[str]) -> int:
		"""add, remove, promote or demote; returns how many could not be done."""
		return int(self._bridge("changeParticipants", chatId, action, ids, timeout=60) or 0)

	def setGroupInfo(self, chatId: str, field: str, value: str) -> None:
		"""field is subject or description."""
		self._bridge("setGroupInfo", chatId, field, value, timeout=60)

	def setGroupSetting(self, chatId: str, setting: str, on: bool) -> None:
		"""announcement, restrict, membership_approval_mode or member_add_mode."""
		self._bridge("setGroupSetting", chatId, setting, on, timeout=60)

	def setGroupPhoto(self, chatId: str, path: str | None) -> None:
		"""A picture file, cropped square as WhatsApp does; None removes the photo."""
		uploadId = self._upload(path) if path else None
		self._bridge("setProfilePhoto", uploadId, chatId, timeout=120)

	def inviteLink(self, chatId: str, reset: bool = False) -> str:
		return self._bridge("inviteLink", chatId, reset, timeout=60)

	def exitGroup(self, chatId: str, andDelete: bool = False) -> None:
		self._bridge("exitGroup", chatId, andDelete, timeout=60)

	def deleteChat(self, chatId: str) -> None:
		self._bridge("deleteChat", chatId, timeout=60)

	def clearChat(self, chatId: str, keepStarred: bool) -> None:
		self._bridge("clearChat", chatId, keepStarred, timeout=60)

	def setBlocked(self, chatId: str, blocked: bool) -> None:
		self._bridge("setBlocked", chatId, blocked, timeout=60)

	def reportChat(self, chatId: str, alsoBlockOrExit: bool) -> None:
		self._bridge("reportChat", chatId, alsoBlockOrExit, timeout=60)

	def setDisappearing(self, chatId: str, seconds: int) -> None:
		"""0, 86400, 604800 or 7776000 seconds."""
		self._bridge("setDisappearing", chatId, seconds, timeout=60)

	def setFavorite(self, chatId: str, favorite: bool) -> None:
		self._bridge("setFavorite", chatId, favorite, timeout=60)

	# More for messages

	def pollAbilities(self, chatId: str) -> dict:
		"""endTime and hideVoters: whether WhatsApp lets a poll in this chat have them."""
		return self._bridge("pollAbilities", chatId)

	def sendPoll(
		self,
		chatId: str,
		question: str,
		options: list[str],
		single: bool,
		endTime: int = 0,
		hideVoters: bool = False,
	) -> None:
		""":param endTime: When voting ends, in Unix seconds; 0 for never."""
		self._send("sendPoll", chatId, question, options, single, endTime * 1000, hideVoters, timeout=60)

	def pinMessage(self, messageId: str, duration: str | None) -> None:
		"""duration is day, week or month; None unpins."""
		self._bridge("pinMessage", messageId, duration, timeout=60)

	def pinnedMessages(self, chatId: str) -> list[dict]:
		return self._bridge("pinnedMessages", chatId)

	def replyPrivately(self, messageId: str, text: str) -> dict:
		"""Sends text to the group message's sender, quoting it; returns that chat."""
		return self._send("replyPrivately", messageId, text, timeout=60)

	def reactionDetails(self, messageId: str) -> list[dict]:
		"""Each emoji with its people: name, isMe, t."""
		return self._bridge("reactionDetails", messageId, timeout=30)

	def sendContacts(self, chatId: str, contactIds: list[str]) -> None:
		self._send("sendContacts", chatId, contactIds, timeout=60)

	def stickers(self) -> list[dict]:
		"""Favorite, then recent stickers: kind, index, label, pack, animated."""
		return self._bridge("stickers")

	def sendSticker(self, chatId: str, kind: str, index: int, key: str = "") -> None:
		"""Send one of the stickers listed by stickers(). key, from that list, finds it even if it moved."""
		self._send("sendSticker", chatId, kind, index, key, timeout=60)

	def searchAll(self, query: str, page: int = 1) -> dict:
		"""Messages in every chat containing query, each with chatTitle; done says there are no more."""
		return self._bridge("searchAll", query, page, timeout=60)

	def chatMedia(self, chatId: str, kind: str) -> list[dict]:
		"""kind is media, links or docs; newest first."""
		return self._bridge("chatMedia", chatId, kind, timeout=60)

	def unreadMentions(self, chatId: str) -> list[dict]:
		return self._bridge("unreadMentions", chatId, timeout=30)

	def eventInfo(self, messageId: str) -> dict:
		return self._bridge("eventInfo", messageId)

	def respondToEvent(self, messageId: str, answer: str) -> None:
		"""answer is going, maybe or notGoing."""
		self._bridge("respondToEvent", messageId, answer, timeout=60)

	def createEvent(self, chatId: str, options: dict) -> None:
		"""options: name, start (Unix seconds), and optionally end, description, location, callType."""
		self._bridge("createEvent", chatId, options, timeout=60)

	# GIFs

	def findGifs(self, query: str) -> list[dict]:
		"""GIFs from the service WhatsApp uses, each with id and name; popular ones without a query."""
		return self._bridge("findGifs", query, timeout=30)

	def sendGif(self, chatId: str, gifId: str) -> None:
		"""Send one of those findGifs returned last."""
		self._send("sendGif", chatId, gifId, timeout=120)

	# Locked chats, advanced privacy and member tags

	def hasLockCode(self) -> bool:
		"""Whether the user made a secret code for locked chats on their phone."""
		return bool(self._bridge("hasLockCode"))

	def unlockChats(self, code: str) -> list[dict]:
		"""Open the locked chats with the user's secret code, until lockChats. Returns them."""
		return self._bridge("unlockChats", code, timeout=30)

	def lockChats(self) -> None:
		self._bridge("lockChats")

	def setChatLocked(self, chatId: str, locked: bool, code: str) -> None:
		self._bridge("setChatLocked", chatId, locked, code, timeout=30)

	def chatPrivacy(self, chatId: str) -> dict:
		"""on: whether advanced chat privacy is on. why: what keeps it from being changed here, or ""."""
		return self._bridge("chatPrivacy", chatId)

	def setChatPrivacy(self, chatId: str, on: bool) -> None:
		self._bridge("setChatPrivacy", chatId, on, timeout=60)

	def setMyTag(self, chatId: str, tag: str) -> None:
		"""The user's own tag in a group, seen by its members; "" removes it."""
		self._send("setMyTag", chatId, tag, timeout=60)

	# Scheduled messages

	def scheduleState(self, chatId: str) -> dict:
		"""on: whether WhatsApp turned scheduling on for this account. Then also here and media, whether this chat
		takes scheduled messages and photos, and soonest and latest, how many seconds ahead they may go."""
		return self._bridge("scheduleState", chatId, timeout=30)

	def scheduleText(
		self, chatId: str, text: str, at: int, quotedId: str = "", mentions: list[dict] | None = None
	) -> None:
		"""Have WhatsApp send text at a time, in Unix seconds, also when this computer is off."""
		self._send("scheduleText", chatId, text, at, quotedId, mentions or [], timeout=60)

	def scheduledMessages(self, chatId: str) -> list[dict]:
		"""Those waiting in a chat, soonest first: id, at, failed, type and text."""
		return self._bridge("scheduledMessages", chatId, timeout=30)

	def cancelScheduled(self, chatId: str, messageId: str) -> None:
		self._bridge("cancelScheduled", chatId, messageId, timeout=60)

	# Your status, profile and privacy

	def postTextStatus(self, text: str, colorIndex: int, font: int) -> None:
		self._bridge("postTextStatus", text, colorIndex, font, timeout=60)

	def myStatuses(self) -> list[dict]:
		"""The user's own statuses, newest first, each with viewers (name, t)."""
		return self._bridge("myStatuses", timeout=60)

	def deleteMyStatus(self, messageId: str) -> None:
		self._bridge("deleteMyStatus", messageId, timeout=60)

	def profile(self) -> dict:
		return self._bridge("profile", timeout=30)

	def setProfile(self, field: str, value: str) -> bool:
		"""Save a name or About. False means this WhatsApp build cannot clear About."""
		return self._bridge("setProfile", field, value, timeout=60)

	def setProfilePhoto(self, path: str | None) -> None:
		"""A picture file, cropped square as WhatsApp does; None removes the photo."""
		uploadId = self._upload(path) if path else None
		self._bridge("setProfilePhoto", uploadId, timeout=120)

	def privacy(self) -> dict:
		return self._bridge("privacy", timeout=30)

	def setPrivacy(self, key: str, value: str) -> None:
		self._bridge("setPrivacy", key, value, timeout=60)

	def blockedContacts(self) -> list[dict]:
		return self._bridge("blockedContacts")

	def unblock(self, contactId: str) -> None:
		self._bridge("unblock", contactId, timeout=60)

	# Group calls and the connection

	def startGroupCall(self, chatId: str) -> None:
		self._bridge("startGroupCall", chatId, timeout=60)

	def ongoingGroupCall(self, chatId: str) -> bool:
		return bool(self._bridge("ongoingGroupCall", chatId))

	def joinGroupCall(self, chatId: str, callId: str = "") -> None:
		"""Join the call going on in the chat; callId tells which, when there are several."""
		self._bridge("joinGroupCall", chatId, callId, timeout=60)

	def joinCallLink(self, token: str) -> None:
		"""Joins a call from its call link's token, with the camera off."""
		self._bridge("joinCallLink", token, timeout=60)

	def setOnline(self, online: bool) -> None:
		"""Online while the add-on's window is open, as WhatsApp Web is while it is in front."""
		self._bridge("setOnline", online)

	def connectionState(self) -> dict:
		return self._bridge("connectionState")

	def chatAction(self, chatId: str, action: str, seconds: int = 0) -> None:
		"""archive, unarchive, pin, unpin, markUnread, markRead, mute (seconds, or -1 for always), unmute."""
		self._bridge("chatAction", chatId, action, seconds, timeout=60)

	def markSeen(self, chatId: str) -> bool:
		return bool(self._bridge("markSeen", chatId))

	def microphones(self) -> list[dict]:
		return self._bridge("microphones")

	def startRecording(self, stereo: bool, raw: bool, kbps: int, deviceId: str = "") -> dict:
		options = {"stereo": stereo, "raw": raw, "kbps": kbps, "deviceId": deviceId}
		return self._bridge("startRecording", options)

	def stopRecording(self) -> dict:
		return self._bridge("stopRecording")

	def pauseRecording(self) -> bool:
		"""Pause or resume recording. Returns whether it is now paused."""
		return bool(self._bridge("pauseRecording"))

	@contextlib.contextmanager
	def _progress(self, transferId: str, onProgress: Callable[[int, int], None] | None) -> Iterator[None]:
		"""While the block runs, give onProgress the bytes gone and how many there are, from another thread."""
		if onProgress is None:
			yield
			return
		ended = threading.Event()

		def ask() -> None:
			while not ended.wait(PROGRESS_SECONDS):
				try:
					found = self._evaluate(f"window.__waAccess.transferProgress({json.dumps(transferId)})")
				except WhatsAppError:
					# Progress is only news: the download or upload itself says what went wrong.
					continue
				if isinstance(found, dict) and not ended.is_set():
					onProgress(int(found.get("done") or 0), int(found.get("total") or 0))

		threading.Thread(target=ask, name="whatsAppAccess.progress", daemon=True).start()
		try:
			yield
		finally:
			ended.set()

	def sendFile(
		self,
		chatId: str,
		path: str,
		kind: str,
		mime: str,
		caption: str = "",
		quotedId: str = "",
		mentions: list[dict] | None = None,
		onProgress: Callable[[int, int], None] | None = None,
		at: int = 0,
	) -> None:
		"""Send a file as a photo, video, audio or document, as WhatsApp's attach menu does. mentions are the
		people written as "@name" in the caption, as for sendText. With at, in Unix seconds, WhatsApp sends the
		photo or video then.

		The file goes to the page in pieces, since one DevTools message cannot carry a large file.
		"""
		if os.path.getsize(path) > MAX_FILE_BYTES:
			raise WhatsAppError("fileTooLarge", str(MAX_FILE_BYTES // 2**20))
		uploadId = uuid.uuid4().hex
		self._bridge("uploadStart", uploadId)
		try:
			with open(path, "rb") as file:
				while chunk := file.read(UPLOAD_CHUNK_BYTES):
					self._bridge("uploadChunk", uploadId, base64.b64encode(chunk).decode("ascii"))
			name = os.path.basename(path)
			with self._progress(uploadId, onProgress):
				self._send(
					"sendFile",
					chatId,
					uploadId,
					name,
					mime,
					kind,
					caption,
					quotedId,
					mentions or [],
					at,
					timeout=uploadSeconds(os.path.getsize(path)),
				)
		except BaseException:
			try:
				self._bridge("uploadCancel", uploadId)
			except WhatsAppError:
				pass
			raise

	def _upload(self, path: str) -> str:
		"""Send a file to the page in pieces for a later bridge call; returns its upload id."""
		if os.path.getsize(path) > MAX_FILE_BYTES:
			raise WhatsAppError("fileTooLarge", str(MAX_FILE_BYTES // 2**20))
		uploadId = uuid.uuid4().hex
		self._bridge("uploadStart", uploadId)
		try:
			with open(path, "rb") as file:
				while chunk := file.read(UPLOAD_CHUNK_BYTES):
					self._bridge("uploadChunk", uploadId, base64.b64encode(chunk).decode("ascii"))
		except BaseException:
			try:
				self._bridge("uploadCancel", uploadId)
			except WhatsAppError:
				pass
			raise
		return uploadId

	def download(
		self,
		messageId: str,
		folder: str = "",
		path: str = "",
		requireMark: bool = False,
		onProgress: Callable[[int, int], None] | None = None,
	) -> str:
		"""Save a message's photo, video, audio or document.

		The file gets the mark Windows gives files from the internet, so SmartScreen and Office's Protected
		View check it before it runs or opens. A file that fails halfway is removed.

		:param messageId: The message with the file.
		:param folder: Save there, under a safe form of the sender's name for the file. A file that is
			already there is never replaced.
		:param path: Or save at this full path, which the user chose. The download goes to a new file next
			to it first, and replaces a file already at path only once it is complete.
		:param requireMark: For a file that is about to be opened: when the mark cannot be written, as on
			drives without NTFS, the file is removed and WhatsAppError("notMarked") raised.
		:param onProgress: Called in another thread with the bytes downloaded and how many there are.
		:return: Where the file was saved.
		"""
		try:
			with self._progress(messageId, onProgress):
				info = self._bridge("downloadStart", messageId, timeout=300)
		except WhatsAppError as e:
			if e.code == "fileTooLarge":
				# Said differently from a file too large to send.
				raise WhatsAppError("downloadTooLarge", e.detail) from e
			raise
		if not isinstance(info, dict) or not info.get("id"):
			raise WhatsAppError("noDownload")
		# The file being written, while it is only part of the download: removed if the download fails.
		partial = ""
		try:
			try:
				if path:
					# Created by this call alone, so neither the user's file nor anyone else's is written over.
					handle, partial = tempfile.mkstemp(
						prefix=f"{os.path.basename(path)[:100]}.",
						suffix=".part",
						dir=os.path.dirname(path) or None,
					)
					os.close(handle)
				else:
					path = partial = fileSafety.createFreeFile(
						folder, fileSafety.safeFileName(str(info.get("name") or ""))
					)
				with open(partial, "wb") as file:
					offset, size = 0, int(info.get("size") or 0)
					while offset < size:
						piece = self._bridge("downloadChunk", info["id"], offset, UPLOAD_CHUNK_BYTES)
						file.write(base64.b64decode(piece or ""))
						offset += UPLOAD_CHUNK_BYTES
				if partial != path:
					os.replace(partial, path)
				partial = ""
			except BaseException:
				if partial:
					try:
						os.remove(partial)
					except OSError:
						pass
				raise
		except OSError as e:
			raise WhatsAppError("saveFailed", str(e)) from e
		except (ValueError, TypeError) as e:
			# A piece that is not base64: the page sent something else.
			raise WhatsAppError("failed", f"download: {e}") from e
		finally:
			try:
				self._bridge("downloadEnd", info["id"])
			except WhatsAppError:
				pass
		if not fileSafety.markFromInternet(path) and requireMark:
			# Without the mark, SmartScreen and Protected View would not check the file when it opens.
			try:
				os.remove(path)
			except OSError:
				pass
			raise WhatsAppError("notMarked", path)
		return path

	def suggestedFileName(self, messageId: str) -> str:
		"""A safe form of the name WhatsApp would give the file, without downloading it."""
		return fileSafety.safeFileName(str(self._bridge("suggestedFileName", messageId) or ""))

	def pollInfo(self, messageId: str) -> dict:
		"""A poll: question, whether several options may be chosen, how many people voted, and each
		option with who chose it and whether the user did."""
		return self._bridge("pollInfo", messageId)

	def vote(self, messageId: str, optionIds: list[int]) -> None:
		"""Vote in a poll. An empty list takes the user's vote back."""
		self._bridge("vote", messageId, optionIds, timeout=60)

	def openInWhatsApp(self, chatId: str) -> None:
		"""Open the chat in WhatsApp's own view too, so it loads poll votes and reactions."""
		self._bridge("openInWhatsApp", chatId, timeout=60)

	def contactInfo(self, chatId: str) -> dict:
		"""What WhatsApp's contact or group info shows: for a person, name, phone, about, the chat with them
		(None when there is none yet) and commonGroups, each an id ("" without a chat to open) and a title; for a group, its description, who created it and when, and its people."""
		return self._bridge("contactInfo", chatId, timeout=60)

	def chatState(self, chatId: str) -> dict:
		"""chat: the chat as it is now; abilities: what the user may do in it, as from chatAbilities."""
		return self._bridge("chatState", chatId)

	def contactAbout(self, personId: str) -> str | None:
		"""Visible About text, empty when not shared, or None when WhatsApp could not be queried."""
		return self._bridge("contactAbout", personId, True, timeout=8)

	def statuses(self, personId: str = "") -> list[dict]:
		"""People who posted statuses, unseen first: id, name, unread, t, and items (messages, with viewed)."""
		return self._bridge("statuses", personId)

	def statusSeen(self, messageId: str) -> None:
		self._bridge("statusSeen", messageId)

	def likeStatus(self, messageId: str, emoji: str = "") -> None:
		self._bridge("likeStatus", messageId, emoji)

	def replyStatus(self, messageId: str, text: str) -> None:
		self._bridge("replyStatus", messageId, text, timeout=60)

	def recentCalls(self, limit: int = 100) -> list[dict]:
		"""Newest first: name, chatId, outgoing, missed, video, group, duration (seconds), t."""
		return self._bridge("recentCalls", limit)

	def callState(self) -> dict | None:
		"""The call ringing or in progress: name, incoming, ringing, connected, ended, video, group."""
		call = self._bridge("callState")
		self._inCall = bool(call)
		return call

	def setCallAudio(self, microphone: str, processing: str, speaker: str | None = None) -> dict:
		"""The microphone and speaker (by name; empty for the default) and sound processing for calls:
		"whatsapp" leaves WhatsApp's own, "echoOnly" keeps only echo cancellation, "none" turns all off.

		They change at once, in a call too. Returns which of "microphone" and "speaker" changed now.
		"""
		self.callAudio = (microphone, processing)
		if speaker is not None:
			self.speaker = speaker
		if not self.connected:
			return {}
		options = {"microphone": microphone, "processing": processing, "speaker": self.speaker}
		return self._bridge("setCallAudio", options, timeout=30) or {}

	def emojiSuggestions(self, query: str, limit: int = 20) -> list[str]:
		"""Emoji whose English names start with what the user typed after ":", the best first."""
		return self._bridge("emojiSuggestions", query, limit) or []

	def audioDevices(self) -> dict:
		"""The names of the microphones and speakers: {"microphones": [...], "speakers": [...]}."""
		return self._bridge("audioDevices") or {}

	def setCallVolume(self, percent: int) -> None:
		"""How loud the other person is in calls, from 0 to 100, now and in later calls."""
		self.callVolume = max(0, min(100, int(percent)))
		if self.connected:
			self._bridge("setCallVolume", self.callVolume / 100)

	def answerCall(self) -> None:
		"""Answer with the microphone on and the camera off."""
		self._bridge("answerCall", timeout=60)

	def declineCall(self) -> None:
		self._bridge("declineCall")

	def endCall(self) -> None:
		self._bridge("endCall")

	def muteCall(self, muted: bool) -> bool:
		return bool(self._bridge("muteCall", muted))

	def raiseHand(self, raised: bool) -> None:
		self._bridge("raiseHand", raised, timeout=30)

	def callReaction(self, emoji: str) -> None:
		self._bridge("callReaction", emoji, timeout=30)

	def speakers(self) -> list[str]:
		"""Who was heard in the call in the last moments, the most recent first."""
		return self._bridge("speakers") or []

	def askToMute(self, participantId: str) -> None:
		self._bridge("askToMute", participantId, timeout=30)

	def startCall(self, chatId: str, video: bool = False) -> None:
		self._bridge("startCall", chatId, video, timeout=60)

	def presence(self, chatId: str) -> dict:
		"""For a person: state (online, typing, recording, offline, unknown) and lastSeen.
		For a group: the names of those typing and recording."""
		return self._bridge("presence", chatId)

	def watchPresence(self, chatId: str) -> dict | None:
		"""Report presence changes of this chat as "presence" events; an empty chatId stops watching."""
		return self._bridge("watchPresence", chatId)

	def cancelRecording(self, noteId: str = "") -> None:
		"""Throw away what is recorded, and the voice note noteId that could not be sent before."""
		self._bridge("cancelRecording", noteId)

	def hasFailedRecording(self, noteId: str) -> bool:
		"""Whether the page still has a voice note that could not be sent."""
		return bool(self._bridge("hasFailedRecording", noteId))

	def isRecording(self) -> bool:
		return bool(self._bridge("isRecording"))

	def sendRecording(self, chatId: str, quotedId: str = "", noteId: str = "") -> None:
		"""Send what was recorded last, or the voice note noteId if it could not be sent before. When this fails,
		the page keeps it under noteId."""
		self._send("sendRecording", chatId, quotedId, noteId, timeout=300)

	def playRecording(self, noteId: str = "") -> None:
		self._bridge("playRecording", noteId)

	def playMessage(self, messageId: str, startAt: float = 0) -> None:
		"""Play a voice message or a video's sound, from startAt seconds."""
		try:
			self._bridge("playMessage", messageId, startAt, timeout=SOUND_DOWNLOAD_SECONDS)
		except WhatsAppError as e:
			if e.code == "timedOut":
				# It would otherwise start by itself later.
				self.stopAudio()
			raise

	def startStatus(self, messageId: str) -> None:
		"""Play a status's sound as playMessage does, without waiting until it is downloaded."""
		self._bridge("startStatus", messageId)

	def statusStarted(self, messageId: str) -> bool:
		"""Wait until the status given to startStatus plays. False when it was stopped, or another was
		played, before it was downloaded."""
		return bool(self._bridge("statusStarted", messageId, timeout=SOUND_DOWNLOAD_SECONDS))

	def prepareStatus(self, messageId: str) -> None:
		"""Download the status that comes next, so that it plays at once. Does not mark it as seen."""
		self._bridge("prepareStatus", messageId)

	def forgetStatuses(self) -> None:
		"""Give back the memory of the statuses downloaded to play."""
		self._bridge("forgetStatuses")

	def audioPosition(self) -> dict:
		"""Where the sound playing is: loaded, and then time and duration in seconds, and paused."""
		return self._bridge("audioPosition") or {}

	def seekAudio(self, seconds: float) -> bool:
		"""Move the sound playing, or paused, to a point in seconds. False when none is loaded."""
		return bool(self._bridge("seekAudio", seconds))

	def setPlaybackRate(self, rate: float) -> float:
		"""How fast voice messages and the user's recording play, now and from now on."""
		return float(self._bridge("setPlaybackRate", rate))

	def setPlaybackVolume(self, percent: int) -> float:
		"""How loud voice messages, videos and statuses play, now and from now on, from 0 to 100; and the
		video from a link playing, if any."""
		share = max(0, min(100, int(percent))) / 100
		self._previewEvaluate(_PREVIEW_VOLUME % json.dumps(share))
		return float(self._bridge("setPlaybackVolume", share))

	def stopAudio(self) -> bool:
		return bool(self._bridge("stopAudio"))

	# Video previews ---------------------------------------------------------------------------------------

	def _previewEvaluate(self, expression: str, otherwise: Any = None) -> Any:
		"""Run one of the fixed scripts above in the video's tab; otherwise when it is gone, as after the
		user closed it or the browser closed it."""
		connection, sessionId = self._connection, self._previewSessionId
		if connection is None or sessionId is None:
			return otherwise
		try:
			result = connection.call(
				"Runtime.evaluate",
				{"expression": expression, "returnByValue": True, "userGesture": True},
				sessionId,
			)
		except cdp.CdpError:
			return otherwise
		if result.get("exceptionDetails"):
			return otherwise
		return result.get("result", {}).get("value")

	def openPreview(self, url: str, volume: int) -> dict:
		"""Play the video at a link in a tab of its own, with sound, from 0 to 100, in place of any other.

		Returns title, the page's name for the video ("" when it has only the site's), and generation, to
		close this video and no later one. Fails with noVideo when nothing plays within
		PREVIEW_TIMEOUT_SECONDS, and with noPreview when it was closed meanwhile.
		"""
		connection = self._connection
		if connection is None or self._sessionId is None:
			raise WhatsAppError("disconnected")
		with self._previewLock:
			self._previewGeneration += 1
			generation = self._previewGeneration
		# The video before, if any, goes first: its place is not kept, and its tab would use memory.
		self._closePreviewTab()
		params: dict[str, Any] = {"url": url}
		if not self._hiddenBrowser:
			# In the user's own browser, the tab opens behind theirs.
			params["background"] = True
		with self._previewLock:
			if generation != self._previewGeneration:
				raise WhatsAppError("noPreview")
			# The hidden browser closes tabs it did not expect; this one it keeps.
			self._openingPreview = True
			try:
				targetId = connection.call("Target.createTarget", params)["targetId"]
			except cdp.CdpError as e:
				raise WhatsAppError("failed", str(e)) from e
			finally:
				self._openingPreview = False
			self._previewTargetId = targetId
		try:
			attached = connection.call("Target.attachToTarget", {"targetId": targetId, "flatten": True})
		except cdp.CdpError as e:
			closed = generation != self._previewGeneration
			self.closePreview(generation)
			raise WhatsAppError("noPreview" if closed else "failed", str(e)) from e
		with self._previewLock:
			if generation != self._previewGeneration:
				raise WhatsAppError("noPreview")
			self._previewSessionId = attached["sessionId"]
		share = json.dumps(max(0, min(100, int(volume))) / 100)
		deadline = time.monotonic() + PREVIEW_TIMEOUT_SECONDS
		playingSince = None
		title = ""
		while time.monotonic() < deadline:
			if generation != self._previewGeneration:
				raise WhatsAppError("noPreview")
			state = self._previewEvaluate(_PREVIEW_START % share)
			if isinstance(state, dict) and state.get("found"):
				title = previewTitle(str(state.get("title") or ""))
				playingSince = playingSince or time.monotonic()
				# Sites such as TikTok first name the page after themselves, and the video a moment later.
				if title or time.monotonic() - playingSince > PREVIEW_TITLE_WAIT_SECONDS:
					return {"title": title, "generation": generation}
			time.sleep(0.5)
		if playingSince is not None:
			return {"title": title, "generation": generation}
		self.closePreview(generation)
		raise WhatsAppError("noVideo")

	def previewState(self) -> dict:
		"""found, and then ended, paused, time and duration in seconds; {"found": False} without one."""
		state = self._previewEvaluate(_PREVIEW_STATE)
		return state if isinstance(state, dict) else {"found": False}

	def togglePreview(self) -> str:
		"""Pause the video playing, or go on: "paused", "playing", or "stopped" when it ended or is gone."""
		return str(self._previewEvaluate(_PREVIEW_TOGGLE) or "stopped")

	def seekPreview(self, seconds: float) -> bool:
		"""Move the video back or on by seconds."""
		return bool(self._previewEvaluate(_PREVIEW_SEEK % json.dumps(float(seconds))))

	def closePreview(self, generation: int | None = None) -> bool:
		"""Close the video's tab, or stop it opening; with generation, only if no later one was opened."""
		with self._previewLock:
			if generation is not None and generation != self._previewGeneration:
				return False
			self._previewGeneration += 1
		return self._closePreviewTab()

	def _closePreviewTab(self) -> bool:
		with self._previewLock:
			targetId, self._previewTargetId = self._previewTargetId, None
			self._previewSessionId = None
		connection = self._connection
		if targetId is None or connection is None:
			return False
		try:
			connection.call("Target.closeTarget", {"targetId": targetId})
		except cdp.CdpError:
			pass
		return True

	def togglePause(self) -> str:
		"""Pause the sound playing, or go on with it: "paused", "playing", or "stopped" if none is loaded."""
		return str(self._bridge("togglePause"))
