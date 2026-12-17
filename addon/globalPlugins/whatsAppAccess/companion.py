# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""WhatsApp Access and Telegram Access working as one.

Both add-ons have the same file, and each puts a Companion on its GlobalPlugin as ``infiArttCompanion``. With
it, the global call keys answer, end or mute a call in either add-on, whichever got the key, and NVDA+Control+Tab
moves between their two windows. NVDA gives a key to only one add-on, in no fixed order, so each does the same:
its own call first, else the other's.

The two are released apart, so either may meet an older or newer other: keep what is here, and add to it.
"""

from collections.abc import Callable
from dataclasses import dataclass

import wx
from logHandler import log

ATTRIBUTE = "infiArttCompanion"
# The add-ons that know of each other: (manifest name, the name people know).
ADDONS = {"whatsAppAccess": "WhatsApp Access", "telegramAccess": "Telegram Access"}


@dataclass
class Companion:
	"""What one add-on lets the other ask of it. Every call happens on NVDA's main thread."""

	addonName: str
	"""As in its manifest, a key of ADDONS."""
	hasCall: Callable[[], bool]
	"""Whether a call rings or goes on."""
	answerOrShowCall: Callable[[], None]
	hangUpCall: Callable[[], None]
	toggleCallMute: Callable[[], None]
	windowInFront: Callable[[], bool]
	"""Whether the user is in its window or one of its dialogs."""
	showWindow: Callable[[], None]
	"""Open its window, connecting first if needed, as its own key does."""
	version: int = 1
	hideWindow: Callable[[], None] | None = None
	"""Hide its window, left for the other's by NVDA+Control+Tab; showWindow brings it back. Added later: an
	older companion has none."""


def others(own: Companion) -> list[Companion]:
	"""The other add-ons' companions, running now."""
	import globalPluginHandler

	found = []
	for plugin in list(globalPluginHandler.runningPlugins):
		companion = getattr(plugin, ATTRIBUTE, None)
		if companion is None or companion is own or getattr(companion, "addonName", None) == own.addonName:
			continue
		if getattr(companion, "addonName", None) in ADDONS:
			found.append(companion)
	return found


def _hasCall(companion: Companion) -> bool:
	try:
		return bool(companion.hasCall())
	except Exception:  # noqa: BLE001 - the other add-on's trouble must not stop this one's key
		log.debugWarning("Asking an add-on about its call", exc_info=True)
		return False


def answerOrShowCall(own: Companion) -> bool:
	"""The answer key: this add-on's call, else the other's. Whether there was a call."""
	for companion in [own, *others(own)]:
		if _hasCall(companion):
			# Windows are shown after the command: showing one from inside it can make wx fail to lay it out.
			wx.CallAfter(companion.answerOrShowCall)
			return True
	return False


def hangUpCall(own: Companion) -> bool:
	for companion in [own, *others(own)]:
		if _hasCall(companion):
			wx.CallAfter(companion.hangUpCall)
			return True
	return False


def toggleCallMute(own: Companion) -> bool:
	for companion in [own, *others(own)]:
		if _hasCall(companion):
			wx.CallAfter(companion.toggleCallMute)
			return True
	return False


def _inFront(companion: Companion) -> bool:
	try:
		return bool(companion.windowInFront())
	except Exception:  # noqa: BLE001 - the other add-on's trouble must not stop this one's key
		log.debugWarning("Asking an add-on about its window", exc_info=True)
		return False


def switchHere(own: Companion) -> bool:
	"""Whether NVDA+Control+Tab is the add-ons' here: in either window. Elsewhere it is left to NVDA and the
	program, as if neither add-on had it."""
	return any(_inFront(companion) for companion in [own, *others(own)])


def switchWindow(own: Companion) -> str | None:
	"""NVDA+Control+Tab in either window: open the other add-on's.

	:return: None when it was done, else the manifest name of the other add-on, which is not running, to tell
		the user.
	"""
	runningOthers = others(own)
	if _inFront(own):
		if runningOthers:
			_switch(own, runningOthers[0])
			return None
		return next(key for key in ADDONS if key != own.addonName)
	left = next((companion for companion in runningOthers if _inFront(companion)), None)
	_switch(left, own)
	return None


def _switch(left: Companion | None, to: Companion) -> None:
	"""Show the window of one add-on and, once it is in front, hide the one the user left, so that only one is
	open at a time and Escape closes that one."""

	def hideLeft() -> None:
		hide = getattr(left, "hideWindow", None)
		if hide is not None and _inFront(to):
			try:
				hide()
			except Exception:  # noqa: BLE001 - the other add-on's window simply stays
				log.debugWarning("Hiding an add-on's window", exc_info=True)

	wx.CallAfter(to.showWindow)
	wx.CallAfter(hideLeft)


def inFront(windows: list) -> bool:
	"""Whether Windows' foreground window is one of these wx windows or a dialog they own.

	Safe off NVDA's main thread: NVDA asks which command a key runs on its keyboard thread, where wx's active
	window is always None.
	"""
	import ctypes

	handles = set()
	for window in windows:
		try:
			if window:
				handles.add(window.GetHandle())
		except RuntimeError:  # Closed meanwhile.
			continue
	user32 = ctypes.windll.user32
	user32.GetForegroundWindow.restype = ctypes.c_void_p
	user32.GetWindow.restype = ctypes.c_void_p
	user32.GetWindow.argtypes = (ctypes.c_void_p, ctypes.c_uint)
	user32.GetAncestor.restype = ctypes.c_void_p
	user32.GetAncestor.argtypes = (ctypes.c_void_p, ctypes.c_uint)
	gwOwner, gaRoot = 4, 2
	hwnd = user32.GetForegroundWindow()
	for _step in range(10):
		if not hwnd:
			return False
		if hwnd in handles:
			return True
		# A dialog of the window is owned by it, or by its top window.
		owner = user32.GetWindow(hwnd, gwOwner)
		hwnd = owner or user32.GetAncestor(hwnd, gaRoot)
		if not owner and hwnd in handles:
			return True
		if not owner:
			return False
	return False


def bringForward(window) -> None:
	"""Bring a window of the add-on that is already open to the front, as NVDA+Control+Tab does.

	wx's Raise alone left it behind the other add-on's window.
	"""
	import ctypes

	window.Show()
	if window.IsIconized():
		window.Iconize(False)
	window.Raise()
	user32 = ctypes.windll.user32
	user32.SetForegroundWindow.argtypes = (ctypes.c_void_p,)
	user32.SetForegroundWindow(window.GetHandle())


def hide(window) -> None:
	"""Hide the add-on's window, unless one of its dialogs is open: hidden with it, the dialog would be lost."""
	if not window or not window.IsShown():
		return
	if any(isinstance(child, wx.Dialog) and child.IsShown() for child in window.GetChildren()):
		return
	window.Hide()


def isInstalled(addonName: str) -> bool:
	"""Whether the add-on is installed, though not running (disabled, or waiting for NVDA to restart)."""
	try:
		import addonHandler

		return any(addon.name == addonName for addon in addonHandler.getAvailableAddons())
	except Exception:  # noqa: BLE001 - only the message is less precise
		return False
