"""How far downloads and uploads are."""

from whatsAppAccess import transfers


class Clock:
    now = 0.0

    def __call__(self):
        return self.now


def started(**kwargs):
    said, clock = [], Clock()
    items = transfers.Transfers(said.append, clock)
    return items, items.begin("foto.mp4", **kwargs), said, clock


def test_quarters_are_said_once_each():
    _items, transfer, said, clock = started()
    for percent in range(0, 101, 5):
        clock.now += 1
        transfer.report(percent, 100)
    assert said == [f"Downloading foto.mp4, {p} percent" for p in (25, 50, 75)]


def test_a_quick_file_says_nothing():
    _items, transfer, said, clock = started()
    clock.now = 1
    for percent in (25, 50, 75, 100):
        transfer.report(percent, 100)
    assert said == []


def test_steps_passed_quickly_are_skipped():
    _items, transfer, said, clock = started(upload=True, total=100)
    clock.now = 5
    transfer.report(80)
    assert said == ["Sending foto.mp4, 75 percent"]


def test_status_when_asked():
    items, transfer, _said, clock = started(upload=True)
    clock.now = 4
    assert items.statusText() == "Sending foto.mp4, 4 seconds so far"
    transfer.report(6 * 2**20, 12 * 2**20)
    with items.begin("", total=0):
        assert items.statusText() == (
            "Sending foto.mp4, 50 percent of 12 MB; Downloading file, 0 seconds so far"
        )
    # The last byte is gone but the server has not answered: not finished yet.
    transfer.report(12 * 2**20)
    assert "99 percent" in items.statusText()
    transfer.finish()
    transfer.finish()
    assert items.statusText() == "No downloads or uploads in progress"


def test_a_closed_connections_files_are_forgotten():
    items, _transfer, _said, _clock = started(source="account 1")
    items.begin("b.pdf", source="account 2")
    items.forget("account 1")
    assert items.statusText() == "Downloading b.pdf, 0 seconds so far"
