"""Lists brought up to date line by line: what is shown must be right whatever moved, came or went."""

import random

import pytest
from whatsAppAccess import listLines


class Box:
    """A list box that counts how often it is filled again, and is drawn after each change unless frozen."""

    def __init__(self, lines):
        self.lines = list(lines)
        self.frozen = self.fills = self.drawn = self.touched = 0

    def Freeze(self):
        self.frozen += 1

    def Thaw(self):
        self.frozen -= 1
        self.drawn += 1

    def _changed(self):
        self.touched += 1
        self.drawn += not self.frozen

    def Set(self, lines):
        self.lines = list(lines)
        self.fills += 1
        self._changed()

    def Delete(self, index):
        del self.lines[index]
        self._changed()

    def Insert(self, line, index):
        assert 0 <= index <= len(self.lines)
        self.lines.insert(index, line)
        self._changed()

    def SetString(self, index, line):
        self.lines[index] = line
        self._changed()


def updated(old, new):
    box = Box([line for itemId, line in old])
    listLines.update(box, old, new)
    assert box.lines == [line for itemId, line in new]
    assert not box.frozen
    return box


def chats(count):
    return [(f"c{i}", f"chat {i}") for i in range(count)]


def test_nothing_changed_touches_nothing():
    box = updated(chats(500), chats(500))
    assert (box.touched, box.drawn) == (0, 0)


def test_a_chat_with_a_new_message_moves_up_alone():
    old = chats(500)
    new = [("c300", "chat 300, new message"), *old[:300], *old[301:]]
    box = updated(old, new)
    assert (box.touched, box.drawn, box.fills) == (2, 1, 0)


def test_many_changed_lines_are_drawn_once_and_the_list_is_not_filled_again():
    # As reactions on every message of a chat just opened: filled again, the list would lose the selection.
    old = chats(110)
    box = updated(old, [(itemId, line + ", 2 👍") for itemId, line in old])
    assert (box.touched, box.drawn, box.fills) == (110, 1, 0)


def test_a_wholly_different_list_is_filled_at_once():
    box = updated(chats(500), [(f"other{i}", "x") for i in range(400)])
    assert (box.touched, box.drawn, box.fills) == (1, 1, 1)


@pytest.mark.parametrize("seed", range(40))
def test_any_change_ends_in_the_new_lines(seed):
    rng = random.Random(seed)

    def some():
        # Ids may repeat: a message WhatsApp lists twice must not take another's line away.
        return [(rng.randrange(25), rng.choice("abc")) for _ in range(rng.randrange(25))]

    updated(some(), some())
