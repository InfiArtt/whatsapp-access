# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""The files chosen to send: how each goes, its caption, and the details WhatsApp shows before sending.

No window here; attachmentDialog.py shows them.
"""

import logging
import mimetypes
import os
import threading
from dataclasses import dataclass, field

from . import messageText
from .localization import gettext as _

_log = logging.getLogger(__name__)

# Windows is asked for a file's length, picture size and pages for this long at most: a slow network folder
# must not keep the user from sending.
DETAILS_SECONDS = 4
# System.Media.Duration counts in units of 100 nanoseconds.
_DURATION_UNITS = 10_000_000


# What each kind of file is called on the internet. Not asked of Windows, where any program may have changed it,
# and where a sound such as .opus or .m4a often has no name or one WhatsApp does not know.
_MIME_TYPES = {
	".jpg": "image/jpeg",
	".jpeg": "image/jpeg",
	".png": "image/png",
	".webp": "image/webp",
	".gif": "image/gif",
	".bmp": "image/bmp",
	".mp4": "video/mp4",
	".m4v": "video/mp4",
	".3gp": "video/3gpp",
	".mov": "video/quicktime",
	".webm": "video/webm",
	".mkv": "video/x-matroska",
	".mp3": "audio/mpeg",
	".m4a": "audio/mp4",
	".aac": "audio/aac",
	".ogg": "audio/ogg; codecs=opus",
	".opus": "audio/ogg; codecs=opus",
	".wav": "audio/wav",
	".amr": "audio/amr",
	".flac": "audio/flac",
}


def mimeType(path: str) -> str:
	extension = os.path.splitext(path)[1].lower()
	return _MIME_TYPES.get(extension) or mimetypes.guess_type(path)[0] or "application/octet-stream"


@dataclass(eq=False)
class Attachment:
	"""One file to send, as it is on this computer, and what the user decided about it."""

	path: str
	asDocument: bool = False
	"""Sent as a file even when it is a photo, video or sound, as WhatsApp's Document does."""
	caption: str = ""
	mentions: list[dict] = field(default_factory=list)
	"""The people written as "@name" in the caption, as {id, name}."""
	size: int | None = None
	"""In bytes; None when the file cannot be read."""
	width: int = 0
	height: int = 0
	seconds: float = 0
	pages: int = 0

	@property
	def name(self) -> str:
		return os.path.basename(self.path)

	@property
	def ownKind(self) -> str:
		"""What the file is: photo, video, audio or document."""
		return messageText.fileKind(self.path)

	@property
	def kind(self) -> str:
		"""How the file is sent."""
		return "document" if self.asDocument else self.ownKind

	@property
	def takesCaption(self) -> bool:
		"""WhatsApp has no captions on sound files sent as audio."""
		return self.kind != "audio"

	def readSize(self) -> None:
		try:
			self.size = os.path.getsize(self.path)
		except OSError:
			self.size = None

	def isTooLarge(self, limit: int) -> bool:
		return self.size is not None and self.size > limit


def addTo(items: list[Attachment], new: list[Attachment]) -> list[Attachment]:
	"""Add files to those about to be sent. One that is there already stays where it is, with its caption, and
	goes as it was chosen now: a sound WhatsApp did not take as audio may be chosen again as a document.

	:return: Those that were not there.
	"""
	have = {os.path.normcase(item.path): item for item in items}
	added = []
	for item in new:
		known = have.get(os.path.normcase(item.path))
		if known is None:
			have[os.path.normcase(item.path)] = item
			items.append(item)
			added.append(item)
		else:
			known.asDocument = item.asDocument
	return added


def sizeText(size: int) -> str:
	"""A file's size as File Explorer and WhatsApp say it, such as "3.2 MB"."""
	if size < 1024:
		# Translators: A file's size in bytes.
		return _("{size} bytes").format(size=size)
	if size < 1024**2:
		# Translators: A file's size in kilobytes.
		return _("{size} KB").format(size=round(size / 1024))
	if size < 1024**3:
		# Translators: A file's size in megabytes, such as "3.2 MB".
		return _("{size} MB").format(size=f"{size / 1024**2:.1f}".removesuffix(".0"))
	# Translators: A file's size in gigabytes, such as "1.4 GB".
	return _("{size} GB").format(size=f"{size / 1024**3:.1f}".removesuffix(".0"))


def details(item: Attachment) -> str:
	"""A file's name, how it is sent, its size, and its length, picture size or pages where it has them."""
	parts = [item.name, messageText.fileKindName(item.kind)]
	if item.size is None:
		# Translators: Said of a file chosen to send that was moved or deleted meanwhile.
		parts.append(_("not found"))
	else:
		parts.append(sizeText(item.size))
	if item.seconds >= 1:
		parts.append(messageText.duration(round(item.seconds)))
	if item.width and item.height:
		# Translators: A picture's or video's size in pixels, such as "1920 by 1080".
		parts.append(_("{width} by {height}").format(width=item.width, height=item.height))
	if item.pages == 1:
		# Translators: How many pages a document has, when it has one.
		parts.append(_("1 page"))
	elif item.pages:
		# Translators: How many pages a document has.
		parts.append(_("{count} pages").format(count=item.pages))
	return ", ".join(parts)


def line(item: Attachment) -> str:
	"""A file in the list of files to send: its details, then its caption."""
	text = details(item)
	if item.takesCaption and item.caption.strip():
		# Translators: After a file's details in the list of files to send.
		text = _("{file}, caption: {caption}").format(file=text, caption=" ".join(item.caption.split()))
	return text


def readDetails(items: list[Attachment], timeout: float = DETAILS_SECONDS) -> None:
	"""Look up what details says. Not on the main thread: Windows may take a while over it."""
	for item in items:
		item.readSize()
	asked = threading.Thread(
		target=_askWindows, args=(items,), name="whatsAppAccess.fileDetails", daemon=True
	)
	asked.start()
	asked.join(timeout)


def _askWindows(items: list[Attachment]) -> None:
	"""The details File Explorer shows, from Windows. Without them, a file is sent all the same."""
	try:
		import comtypes
		import comtypes.client
	except ImportError:
		return
	comtypes.CoInitialize()
	try:
		_readProperties(comtypes.client.CreateObject("Shell.Application", dynamic=True), items)
	except Exception as e:  # noqa: BLE001 - only details, which Windows may not have
		_log.debug(f"WhatsApp Access: no file details from Windows: {type(e).__name__}")
	finally:
		comtypes.CoUninitialize()


def _readProperties(shell: object, items: list[Attachment]) -> None:
	for item in items:
		if item.size is None:
			continue
		try:
			folder, name = os.path.split(os.path.abspath(item.path))
			file = shell.NameSpace(folder).ParseName(name)

			def number(key: str, file: object = file) -> int:
				value = file.ExtendedProperty(key)
				return int(value) if value else 0

			kind = item.ownKind
			if kind in ("audio", "video"):
				item.seconds = number("System.Media.Duration") / _DURATION_UNITS
			if kind == "photo":
				item.width = number("System.Image.HorizontalSize")
				item.height = number("System.Image.VerticalSize")
			elif kind == "video":
				item.width = number("System.Video.FrameWidth")
				item.height = number("System.Video.FrameHeight")
			elif kind == "document":
				item.pages = number("System.Document.PageCount")
		except Exception as e:  # noqa: BLE001 - one file without details does not keep them from the others
			_log.debug(f"WhatsApp Access: no details for a file: {type(e).__name__}")
