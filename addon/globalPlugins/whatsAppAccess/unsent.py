# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""What the user wrote or chose for each chat and has not sent.

Kept for as long as the add-on runs, so it outlives the window, a lost connection and a send that failed.
"""

from collections.abc import Callable, Iterable
from dataclasses import dataclass, field

from .attachments import Attachment


@dataclass
class Message:
	"""A message as the user wrote it."""

	text: str
	replyTo: dict | None = None
	"""The message it answers."""
	mentions: dict[str, str] = field(default_factory=dict)
	"""The people written as "@name" in it: their id by that name."""

	def mentionList(self) -> list[dict]:
		"""As WhatsAppSession.sendText wants them."""
		return [{"id": id_, "name": name} for name, id_ in self.mentions.items()]


@dataclass
class VoiceNote:
	"""A voice note that could not be sent. WhatsApp's page has the sound, under this id."""

	id: str
	replyTo: dict | None = None


def mentionsIn(text: str, mentions: dict[str, str]) -> dict[str, str]:
	"""Those of mentions still written in text."""
	return {name: id_ for name, id_ in mentions.items() if f"@{name}" in text}


class Unsent:
	"""Drafts, files and voice notes by chat id. Only for NVDA's main thread."""

	def __init__(self) -> None:
		self.drafts: dict[str, Message] = {}
		self.files: dict[str, list[Attachment]] = {}
		self.voiceNotes: dict[str, list[VoiceNote]] = {}
		self.onPutBack: Callable[[str], None] | None = None
		"""Called with a chat's id after something came back to it, for a window that has it open."""

	def text(self, chatId: str) -> str:
		"""What the chat list says after "draft"."""
		draft = self.drafts.get(chatId)
		return draft.text if draft else ""

	def keep(self, chatId: str, message: Message) -> None:
		"""The chat's draft from now on; one without words is none."""
		if message.text.strip():
			message.mentions = mentionsIn(message.text, message.mentions)
			self.drafts[chatId] = message
		else:
			self.drafts.pop(chatId, None)

	def takeDraft(self, chatId: str) -> Message:
		return self.drafts.pop(chatId, None) or Message("")

	def takeFiles(self, chatId: str) -> list[Attachment]:
		return self.files.pop(chatId, [])

	def voiceNote(self, chatId: str) -> VoiceNote | None:
		"""The first voice note waiting in the chat, which stays there."""
		return next(iter(self.voiceNotes.get(chatId, ())), None)

	def takeVoiceNote(self, chatId: str) -> VoiceNote | None:
		notes = self.voiceNotes.pop(chatId, [])
		if notes[1:]:
			self.voiceNotes[chatId] = notes[1:]
		return notes[0] if notes else None

	def keepVoiceNote(self, chatId: str, note: VoiceNote) -> None:
		self.voiceNotes.setdefault(chatId, []).insert(0, note)

	def putBack(
		self,
		chatId: str,
		messages: Iterable[Message] = (),
		files: Iterable[Attachment] = (),
		voiceNotes: Iterable[VoiceNote] = (),
	) -> None:
		"""Keep what did not go out, in its order and ahead of what the chat has waiting already."""
		messages, files, voiceNotes = list(messages), list(files), list(voiceNotes)
		if messages:
			self.keep(chatId, joined([*messages, self.takeDraft(chatId)]))
		if files:
			self.files[chatId] = [*files, *self.takeFiles(chatId)]
		if voiceNotes:
			self.voiceNotes[chatId] = [*voiceNotes, *self.voiceNotes.get(chatId, [])]
		if (messages or files or voiceNotes) and self.onPutBack is not None:
			self.onPutBack(chatId)

	def move(self, oldId: str, newId: str) -> None:
		"""WhatsApp keeps the chat under another id now."""
		if oldId == newId:
			return
		draft, files = self.takeDraft(oldId), self.takeFiles(oldId)
		if draft.text:
			self.keep(newId, joined([draft, self.takeDraft(newId)]))
		if files:
			self.files[newId] = [*files, *self.takeFiles(newId)]
		if notes := self.voiceNotes.pop(oldId, []):
			self.voiceNotes[newId] = [*notes, *self.voiceNotes.get(newId, [])]

	def clear(self) -> None:
		"""Another account: nothing of this one's stays."""
		self.drafts.clear()
		self.files.clear()
		self.voiceNotes.clear()


def joined(messages: Iterable[Message]) -> Message:
	"""Several messages as one, a line each. It answers what the first that answers something does."""
	written = [message for message in messages if message.text]
	return Message(
		"\n".join(message.text for message in written),
		next((message.replyTo for message in written if message.replyTo), None),
		{name: id_ for message in written for name, id_ in message.mentions.items()},
	)
