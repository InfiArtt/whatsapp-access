# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""How far downloads and uploads are: said at a quarter, half and three quarters, and whenever the user asks.

It imports nothing from NVDA, so it can be tested on its own. Telegram Access has the same module; keep both
the same.
"""

import threading
import time
from collections.abc import Callable
from typing import Any, Self

from .localization import gettext as _

STEP_PERCENT = 25
# At least this long between two announcements of a file, and before its first: quick ones say nothing.
SAY_EVERY_SECONDS = 3.0


def sizeText(size: int) -> str:
	if size >= 10 * 2**20:
		return f"{round(size / 2**20)} MB"
	if size >= 2**20:
		return f"{size / 2**20:.1f} MB"
	return f"{max(1, round(size / 1024))} KB"


class Transfer:
	"""One file on its way. As a context manager, it ends with the block."""

	def __init__(self, owner: "Transfers", name: str, upload: bool, total: int, source: Any) -> None:
		self._owner = owner
		self.name = name
		self.upload = upload
		self.total = total
		self.source = source
		self.done = 0
		self.started = owner.clock()
		self._saidStep = 0
		self._saidAt = self.started

	@property
	def percent(self) -> int:
		"""0 while nothing is known. Never 100: the server still has to answer after the last byte."""
		return min(99, self.done * 100 // self.total) if self.total > 0 else 0

	def report(self, done: int, total: int | None = None) -> None:
		"""How many bytes have gone; may be called from any thread."""
		self.done = max(self.done, int(done))
		if total:
			self.total = int(total)
		step = self.percent // STEP_PERCENT
		now = self._owner.clock()
		if step > self._saidStep and now - self._saidAt >= SAY_EVERY_SECONDS:
			self._saidStep, self._saidAt = step, now
			self._owner.say(self._stepText(step * STEP_PERCENT))

	def _stepText(self, percent: int) -> str:
		if self.upload:
			# Translators: Said while a file is sent, at 25, 50 and 75 percent.
			text = _("Sending {name}, {percent} percent")
		else:
			# Translators: Said while a file is downloaded, at 25, 50 and 75 percent.
			text = _("Downloading {name}, {percent} percent")
		return text.format(name=self.name, percent=percent)

	def statusText(self) -> str:
		if self.percent:
			if self.upload:
				# Translators: How far a file being sent is, said when the user asks. {size} is such as 12 MB.
				text = _("Sending {name}, {percent} percent of {size}")
			else:
				# Translators: How far a download is, said when the user asks. {size} is such as 12 MB.
				text = _("Downloading {name}, {percent} percent of {size}")
			return text.format(name=self.name, percent=self.percent, size=sizeText(self.total))
		if self.upload:
			# Translators: Said when the user asks about a file being sent whose progress is not known yet.
			text = _("Sending {name}, {seconds} seconds so far")
		else:
			# Translators: Said when the user asks about a download whose progress is not known yet.
			text = _("Downloading {name}, {seconds} seconds so far")
		return text.format(name=self.name, seconds=int(self._owner.clock() - self.started))

	def finish(self) -> None:
		self._owner.remove(self)

	def __enter__(self) -> Self:
		return self

	def __exit__(self, *exc: object) -> None:
		self.finish()


class Transfers:
	"""The files on their way now."""

	def __init__(
		self, say: Callable[[str], Any] = lambda text: None, clock: Callable[[], float] = time.monotonic
	) -> None:
		self.say = say
		"""Reads a text out; called from any thread."""
		self.clock = clock
		self._lock = threading.Lock()
		self._items: list[Transfer] = []

	def begin(self, name: str, upload: bool = False, total: int = 0, source: Any = None) -> Transfer:
		"""
		:param source: What carries the file, such as an account's connection; see forget.
		"""
		# Translators: Stands for the name of a photo or other file that has none, when saying its progress.
		transfer = Transfer(self, name or _("file"), upload, total, source)
		with self._lock:
			self._items.append(transfer)
		return transfer

	def remove(self, transfer: Transfer) -> None:
		with self._lock:
			if transfer in self._items:
				self._items.remove(transfer)

	def forget(self, source: Any) -> None:
		"""The connection was closed: its files are not on their way any more."""
		with self._lock:
			self._items = [t for t in self._items if t.source is not source]

	def statusText(self) -> str:
		with self._lock:
			items = list(self._items)
		if not items:
			# Translators: Said when the user asks how far downloads and uploads are, and there are none.
			return _("No downloads or uploads in progress")
		return "; ".join(t.statusText() for t in items)


current = Transfers()
"""The add-on's transfers; the window gives it NVDA's voice."""
