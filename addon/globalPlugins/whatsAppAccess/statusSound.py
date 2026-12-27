# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""The sound of the status being shown: only the last one asked for plays. It imports nothing from NVDA, so
it can be tested on its own.
"""

import contextlib
import threading
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from typing import Any

from .whatsApp import WhatsAppError


class StatusSound:
	"""Plays and stops statuses in the hidden browser, never waiting for one the user has already left."""

	def __init__(self, session: Any, onError: Callable[[Exception], None]) -> None:
		self._session = session
		self._onError = onError
		"""Told, from another thread, why the status still being shown does not play."""
		self._itemId: str | None = None
		self._request: object | None = None
		"""The last request to play; None once stopped. Work for any other request is left undone."""
		self._loading: object | None = None
		# Stopping and playing go to the browser one after another, in the order asked: from two threads,
		# the stop for the status left could arrive after the play for the next one, and cut it off. Nothing
		# here may wait for a download: that would hold up the statuses after it.
		self._orders = ThreadPoolExecutor(max_workers=1, thread_name_prefix="whatsAppAccess.statusAudio")

	def play(self, itemId: str, volume: int, toggle: bool = False) -> object:
		"""Play a status's sound; with toggle, stop it instead if it plays or loads. Returns the request, for
		isLoading."""
		again = toggle and self._itemId == itemId
		self._itemId = itemId
		request = self._request = self._loading = object()
		self._orders.submit(self._start, request, itemId, volume, again)
		return request

	def stop(self) -> None:
		self._itemId = self._request = self._loading = None
		self._orders.submit(self._stop)

	def close(self) -> None:
		"""Nothing asked for before plays or is told any more."""
		self._itemId = self._request = self._loading = None
		self._orders.shutdown(wait=False)

	def isLoading(self, request: object) -> bool:
		return self._loading is request

	def _stop(self) -> None:
		# Without a connection nothing plays either.
		with contextlib.suppress(WhatsAppError):
			self._session.stopAudio()

	def _start(self, request: object, itemId: str, volume: int, again: bool) -> None:
		if self._request is not request:
			return
		try:
			if again and self._session.stopAudio():
				self._started(request)
				return
			# Statuses play at their own speed, as in WhatsApp: not at the speed chosen for voice messages,
			# which the player keeps from the last one. Voice messages set theirs again before playing.
			self._session.setPlaybackRate(1)
			self._session.setPlaybackVolume(volume)
			self._session.startMessage(itemId)
		except WhatsAppError as e:
			self._failed(request, e)
			return
		threading.Thread(
			target=self._wait, args=(request, itemId), name="whatsAppAccess.statusLoading", daemon=True
		).start()

	def _wait(self, request: object, itemId: str) -> None:
		try:
			self._session.messageStarted(itemId)
		except WhatsAppError as e:
			self._failed(request, e)
			return
		self._started(request)

	def _started(self, request: object) -> None:
		if self._loading is request:
			self._loading = None

	def _failed(self, request: object, error: Exception) -> None:
		self._started(request)
		if self._request is request:
			self._onError(error)
