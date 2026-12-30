# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""Bringing a list box up to date without holding NVDA up.

A list box is drawn again after each line that changes, a few milliseconds each time and more on a slow
computer, on NVDA's main thread: NVDA is silent meanwhile. Here only the lines that differ are touched, and the
box is drawn once, when all of them are in.
"""

from collections.abc import Iterator
from contextlib import contextmanager
from typing import Any

# With more lines than this to put in or take out, filling the whole list again is quicker.
MOST_MOVES = 40


def lineChanges(old: list[tuple[Any, str]], new: list[tuple[Any, str]]) -> list[tuple[str, int, str]]:
	"""The steps that turn the lines of old into those of new, each a pair of an id and its text.

	Each step is ("delete", index, ""), ("insert", index, text) or ("set", index, text), to be done in order.
	"""
	shown = list(old)
	steps: list[tuple[str, int, str]] = []
	staying = {itemId for itemId, line in new}
	for index in range(len(shown) - 1, -1, -1):
		if shown[index][0] not in staying:
			steps.append(("delete", index, ""))
			del shown[index]
	ids = [itemId for itemId, line in shown]
	lines = [line for itemId, line in shown]
	for index, (itemId, line) in enumerate(new):
		if index < len(ids) and ids[index] == itemId:
			if lines[index] != line:
				steps.append(("set", index, line))
				lines[index] = line
			continue
		try:
			# It moved up, as a chat with a new message does.
			moved = ids.index(itemId, index)
		except ValueError:
			pass
		else:
			steps.append(("delete", moved, ""))
			del ids[moved], lines[moved]
		steps.append(("insert", index, line))
		ids.insert(index, itemId)
		lines.insert(index, line)
	steps += [("delete", index, "") for index in range(len(ids) - 1, len(new) - 1, -1)]
	return steps


@contextmanager
def drawnOnce(box: Any) -> Iterator[None]:
	"""Whatever is changed in the list box inside is drawn once, at the end."""
	box.Freeze()
	try:
		yield
	finally:
		box.Thaw()


def fill(box: Any, lines: list[str]) -> None:
	"""Put these lines in the list box instead of what is there. Nothing is selected afterwards."""
	with drawnOnce(box):
		box.Set(lines)


def update(box: Any, old: list[tuple[Any, str]], new: list[tuple[Any, str]]) -> None:
	"""Show the lines of new in the list box, which shows those of old: pairs of an id and its text.

	The selection may be left on another line, or on none: the caller puts it where it belongs.
	"""
	steps = lineChanges(old, new)
	if not steps:
		return
	if sum(kind != "set" for kind, index, line in steps) > MOST_MOVES:
		fill(box, [line for itemId, line in new])
		return
	with drawnOnce(box):
		for kind, index, line in steps:
			if kind == "delete":
				box.Delete(index)
			elif kind == "insert":
				box.Insert(line, index)
			else:
				box.SetString(index, line)
