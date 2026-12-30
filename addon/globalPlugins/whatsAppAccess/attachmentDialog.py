# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""What WhatsApp shows after choosing files: each with its details and caption, to send or discard."""

import os
from collections.abc import Callable

import ui
import wx
from logHandler import log

from . import attachments, fileSafety, sounds
from .attachments import Attachment
from .localization import gettext as _
from .questions import askYesNo

# The picture of a photo, for those who see the window.
PREVIEW_SIZE = (320, 180)
# A photo larger than this is not drawn: reading it would keep NVDA waiting on a slow computer.
PREVIEW_MAX_BYTES = 20 * 1024 * 1024


class AttachmentDialog(wx.Dialog):
	"""The files to send. Starts in the caption of the first; Enter sends, Escape discards."""

	def __init__(
		self,
		parent: wx.Window,
		chatTitle: str,
		items: list[Attachment],
		maxBytes: int,
		chooseFiles: Callable[[wx.Window], list[str]],
		pastedFiles: Callable[[], list[str]],
		loadDetails: Callable[[list[Attachment], Callable[[], None]], None],
		keptText: str = "",
	) -> None:
		"""
		:param items: The files; the dialog changes this list as the user adds and removes files.
		:param maxBytes: The largest file WhatsApp Web takes.
		:param chooseFiles: Asks for more files, with this dialog as the parent.
		:param pastedFiles: The files, or a picture as a file, on the clipboard.
		:param loadDetails: Reads the details of files off the main thread, then calls back.
		:param keptText: A caption that stays in the message box when the files are discarded.
		"""
		super().__init__(
			parent,
			# Translators: The title of the window with the files about to be sent, with the chat's name.
			title=_("Send to {chat}").format(chat=chatTitle),
			style=wx.DEFAULT_DIALOG_STYLE | wx.RESIZE_BORDER,
		)
		self.items = items
		self._maxBytes = maxBytes
		self._chooseFiles = chooseFiles
		self._pastedFiles = pastedFiles
		self._loadDetails = loadDetails
		self._keptText = keptText
		self._index = 0
		sizer = wx.BoxSizer(wx.VERTICAL)
		# Translators: The label of the list of files about to be sent.
		sizer.Add(wx.StaticText(self, label=_("&Files:")), 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
		self.list = wx.ListBox(self, size=(600, 110))
		self.list.Bind(wx.EVT_LISTBOX, lambda evt: self._select(self.list.GetSelection()))
		self.list.Bind(wx.EVT_LISTBOX_DCLICK, lambda evt: self._open())
		sizer.Add(self.list, 1, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
		self.picture = wx.StaticBitmap(self, size=PREVIEW_SIZE)
		sizer.Add(self.picture, 0, wx.ALIGN_CENTER | wx.TOP, 10)
		# NVDA names the box by the text made just before it; it says which file the caption is for.
		self.captionLabel = wx.StaticText(self, label="")
		sizer.Add(self.captionLabel, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
		# Not a rich text box: what is pasted comes in without colours, fonts and pictures.
		self.caption = wx.TextCtrl(self, style=wx.TE_MULTILINE | wx.TE_PROCESS_ENTER, size=(-1, 60))
		self.caption.Bind(wx.EVT_TEXT, lambda evt: self._captionChanged())
		sizer.Add(self.caption, 0, wx.EXPAND | wx.LEFT | wx.RIGHT, 10)
		# Translators: A checkbox for a photo, video or sound about to be sent: it goes as a file, in its
		# full quality, rather than to be seen or played in the chat.
		self.asDocument = wx.CheckBox(self, label=_("Send as a &document"))
		self.asDocument.Bind(wx.EVT_CHECKBOX, lambda evt: self._documentChanged())
		sizer.Add(self.asDocument, 0, wx.LEFT | wx.RIGHT | wx.TOP, 10)
		buttons = wx.BoxSizer(wx.HORIZONTAL)
		for id_, label, handler in (
			# Translators: A button that sends the files.
			(wx.ID_OK, _("&Send"), self._send),
			# Translators: A button that opens the selected file, to check it before sending.
			(wx.ID_ANY, _("&Open"), self._open),
			# Translators: A button that chooses more files to send with these.
			(wx.ID_ANY, _("&Add files…"), self._add),
			# Translators: A button that takes the selected file off the files to send (Delete in the list).
			(wx.ID_ANY, _("&Remove this file"), self._remove),
			# Translators: A button that closes the files to send without sending them.
			(wx.ID_CANCEL, _("D&iscard"), self._discard),
		):
			button = wx.Button(self, id_, label=label)
			button.Bind(wx.EVT_BUTTON, lambda evt, handler=handler: handler())
			buttons.Add(button, 0, wx.RIGHT, 6)
		sizer.Add(buttons, 0, wx.ALL, 10)
		self.Bind(wx.EVT_CHAR_HOOK, self._onKey)
		self.Bind(wx.EVT_CLOSE, lambda evt: self._discard())
		self._fill()
		self.SetSizerAndFit(sizer)
		self.CentreOnParent()
		(self.caption if self.current.takesCaption else self.list).SetFocus()

	@property
	def current(self) -> Attachment:
		return self.items[self._index]

	def _fill(self) -> None:
		self.list.Set([attachments.line(item) for item in self.items])
		self._select(min(self._index, len(self.items) - 1))

	def _select(self, index: int) -> None:
		if not 0 <= index < len(self.items):
			return
		self._index = index
		if self.list.GetSelection() != index:
			self.list.SetSelection(index)
		self.caption.ChangeValue(self.current.caption)
		self.caption.SetInsertionPointEnd()
		self._showCurrent()

	def _showCurrent(self) -> None:
		item = self.current
		file = attachments.details(item)
		if len(self.items) > 1:
			# Translators: One of several files about to be sent, then its place, such as "photo.jpg, 2 of 5".
			file = _("{file}, {position} of {count}").format(
				file=file, position=self._index + 1, count=len(self.items)
			)
		# Translators: The label of the box for a file's caption, with the file's name and details.
		label = _("Caption for {file}:").format(file=file)
		self.captionLabel.SetLabel(wx.Control.EscapeMnemonics(label))
		self.captionLabel.Show(item.takesCaption)
		self.caption.Show(item.takesCaption)
		self.asDocument.Show(item.ownKind != "document")
		self.asDocument.SetValue(item.asDocument)
		self._showPicture(item)
		self.Layout()

	def _showPicture(self, item: Attachment) -> None:
		bitmap = None
		if item.kind == "photo" and item.size and item.size <= PREVIEW_MAX_BYTES:
			# A photo wx cannot read must not open an error window of its own.
			quiet = wx.LogNull()
			image = wx.Image()
			# JPEG photos are read at about this size only, which is many times faster.
			image.SetOption(wx.IMAGE_OPTION_MAX_WIDTH, PREVIEW_SIZE[0])
			image.SetOption(wx.IMAGE_OPTION_MAX_HEIGHT, PREVIEW_SIZE[1])
			if image.LoadFile(item.path) and image.IsOk():
				scale = min(PREVIEW_SIZE[0] / image.Width, PREVIEW_SIZE[1] / image.Height, 1)
				bitmap = image.Scale(
					max(1, round(image.Width * scale)), max(1, round(image.Height * scale))
				).ConvertToBitmap()
			del quiet
		if bitmap is not None:
			self.picture.SetBitmap(bitmap)
		self.picture.Show(bitmap is not None)

	def _refreshLine(self) -> None:
		text = attachments.line(self.current)
		if self.list.GetString(self._index) != text:
			self.list.SetString(self._index, text)
			self.list.SetSelection(self._index)

	def _captionChanged(self) -> None:
		self.current.caption = self.caption.GetValue()
		self._refreshLine()

	def _documentChanged(self) -> None:
		self.current.asDocument = self.asDocument.GetValue()
		self._refreshLine()
		self._showCurrent()

	def _step(self, step: int) -> None:
		"""Ctrl+Tab and Ctrl+Shift+Tab: the next or previous file, from anywhere in the dialog."""
		if len(self.items) < 2:
			# Translators: Said when moving to the next file while only one is about to be sent.
			ui.message(_("Only one file"))
			return
		focus = wx.Window.FindFocus()
		self._select((self._index + step) % len(self.items))
		if focus is self.caption and not self.current.takesCaption:
			self.list.SetFocus()
		elif focus is not self.list:
			ui.message(self.list.GetString(self._index))

	def _open(self) -> None:
		path = self.current.path
		if not fileSafety.hasOpenableKind(path):
			# Translators: Said when the user opens a file about to be sent that could be a program or a script.
			ui.message(_("Files of this kind can run programs, so it is not opened here"))
			return
		try:
			os.startfile(path)
		except OSError as e:
			log.debugWarning(f"WhatsApp Access: could not open a {os.path.splitext(path)[1]} file: {e}")
			# Translators: Reported when Windows has no program to open a downloaded file.
			ui.message(_("Windows has no program to open {name}").format(name=self.current.name))

	def _add(self) -> None:
		# Added to documents, they go as documents too.
		asDocument = all(item.kind == "document" for item in self.items)
		self.addFiles([Attachment(path, asDocument=asDocument) for path in self._chooseFiles(self)])

	def addFiles(self, new: list[Attachment]) -> None:
		have = {os.path.normcase(item.path) for item in self.items}
		new = [item for item in new if os.path.normcase(item.path) not in have]
		if not new:
			return

		def show() -> None:
			if not self:
				return
			first = len(self.items)
			self.items.extend(new)
			self._index = first
			self._fill()
			ui.message(
				# Translators: Said after files were added to those about to be sent: how many, and how many
				# there are now.
				_("{added} added, {count} files").format(added=len(new), count=len(self.items))
			)

		self._loadDetails(new, show)

	def _remove(self) -> None:
		if len(self.items) == 1:
			self._discard()
			return
		self.items.pop(self._index)
		sounds.play(sounds.DISCARD)
		self._fill()
		# Translators: Said after a file was taken off those about to be sent, with the one now selected.
		ui.message(_("Removed. {file}").format(file=self.list.GetString(self._index)))
		if self.FindFocus() is self.caption and not self.current.takesCaption:
			self.list.SetFocus()

	def _discard(self) -> None:
		written = any(item.caption.strip() and item.caption != self._keptText for item in self.items)
		if (written or len(self.items) > 1) and not askYesNo(
			self,
			# Translators: Asked before closing the files about to be sent, with their captions.
			_("Discard these files and what you wrote? Nothing has been sent."),
			# Translators: The title of the question before discarding the files about to be sent.
			_("Discard files"),
		):
			return
		self.EndModal(wx.ID_CANCEL)

	def _send(self) -> None:
		for index, item in enumerate(self.items):
			# Looked at again: it may have been moved, or written to, since it was chosen.
			item.readSize()
			if item.size is not None and not item.isTooLarge(self._maxBytes):
				continue
			self._fill()
			self._select(index)
			self.list.SetFocus()
			if item.size is None:
				# Translators: Said when a file about to be sent was moved or deleted meanwhile.
				text = _("{name} was not found. Remove it, then send the others")
			else:
				# Translators: Said when a file about to be sent is larger than WhatsApp Web takes.
				text = _("{name} is larger than {size} MB. Remove it, and send it from your phone")
			ui.message(text.format(name=item.name, size=self._maxBytes // 2**20))
			return
		self.EndModal(wx.ID_OK)

	def _onKey(self, evt: wx.KeyEvent) -> None:
		key, modifiers = evt.GetKeyCode(), evt.GetModifiers()
		focus = wx.Window.FindFocus()
		if key == wx.WXK_ESCAPE and not modifiers:
			self._discard()
		elif key == wx.WXK_TAB and modifiers in (wx.MOD_CONTROL, wx.MOD_CONTROL | wx.MOD_SHIFT):
			self._step(-1 if modifiers & wx.MOD_SHIFT else 1)
		elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and focus is self.caption:
			if modifiers == wx.MOD_SHIFT:
				self.caption.WriteText("\n")
			elif not modifiers:
				self._send()
		elif key in (wx.WXK_RETURN, wx.WXK_NUMPAD_ENTER) and focus is self.list and not modifiers:
			self._open()
		elif key in (wx.WXK_DELETE, wx.WXK_NUMPAD_DELETE) and focus is self.list and not modifiers:
			self._remove()
		elif key == ord("V") and modifiers == wx.MOD_CONTROL and (paths := self._pastedFiles()):
			self.addFiles([Attachment(path) for path in paths])
		else:
			evt.Skip()
