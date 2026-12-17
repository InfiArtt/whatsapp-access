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
			wx.CallAfter(runningOthers[0].showWindow)
			return None
		return next(key for key in ADDONS if key != own.addonName)
	wx.CallAfter(own.showWindow)
	return None


def isInstalled(addonName: str) -> bool:
	"""Whether the add-on is installed, though not running (disabled, or waiting for NVDA to restart)."""
	try:
		import addonHandler

		return any(addon.name == addonName for addon in addonHandler.getAvailableAddons())
	except Exception:  # noqa: BLE001 - only the message is less precise
		return False
