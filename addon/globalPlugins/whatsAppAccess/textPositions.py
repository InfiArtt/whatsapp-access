# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""Places in a text box. Windows counts an emoji as two characters or more, Python as one or more fewer, so
after an emoji the caret's position is not an index into the text."""


def toIndex(text: str, position: int) -> int:
	"""The index in text of a position in a text box holding it."""
	return len(text.encode("utf-16-le", "surrogatepass")[: position * 2].decode("utf-16-le", "ignore"))


def toPosition(text: str, index: int) -> int:
	"""The position in a text box of an index in the text it holds."""
	return len(text[:index].encode("utf-16-le", "surrogatepass")) // 2


def beforeCaret(box) -> str:
	"""What a text box holds before its caret."""
	text = box.GetValue()
	return text[: toIndex(text, box.GetInsertionPoint())]


def length(text: str) -> int:
	"""How many positions a text takes in a text box."""
	return toPosition(text, len(text))
