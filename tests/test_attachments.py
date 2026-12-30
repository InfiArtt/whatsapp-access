import time

import pytest
from whatsAppAccess import attachments
from whatsAppAccess.attachments import Attachment


@pytest.mark.parametrize(
    ("size", "text"),
    [
        (0, "0 bytes"),
        (1023, "1023 bytes"),
        (3005, "3 KB"),
        (3 * 1024**2, "3 MB"),
        (int(3.25 * 1024**2), "3.2 MB"),
        (int(1.4 * 1024**3), "1.4 GB"),
    ],
)
def test_sizes_are_said_as_windows_does(size, text):
    assert attachments.sizeText(size) == text


@pytest.mark.parametrize(
    ("item", "text"),
    [
        (
            Attachment(r"C:\a\beach.JPG", size=2 * 1024**2, width=1920, height=1080),
            "beach.JPG, photo, 2 MB, 1920 by 1080",
        ),
        (Attachment(r"C:\a\song.mp3", size=2048, seconds=65.2), "song.mp3, audio, 2 KB, 1 min 5 sec"),
        (Attachment(r"C:\a\cv.pdf", size=2048, pages=3), "cv.pdf, document, 2 KB, 3 pages"),
        (Attachment(r"C:\a\cv.pdf", size=2048, pages=1), "cv.pdf, document, 2 KB, 1 page"),
        (Attachment(r"C:\a\beach.jpg", asDocument=True, size=2048), "beach.jpg, document, 2 KB"),
        (Attachment(r"C:\a\gone.jpg"), "gone.jpg, photo, not found"),
    ],
)
def test_details_name_the_file_and_what_is_known_of_it(item, text):
    assert attachments.details(item) == text


def test_the_list_says_each_caption_on_one_line():
    item = Attachment("a.jpg", size=1, caption=" at the\nbeach ")
    assert attachments.line(item) == "a.jpg, photo, 1 bytes, caption: at the beach"


def test_audio_has_no_caption_unless_it_goes_as_a_document():
    item = Attachment("a.mp3", size=1, caption="listen")
    assert not item.takesCaption
    assert "listen" not in attachments.line(item)
    item.asDocument = True
    assert item.takesCaption
    assert "listen" in attachments.line(item)


def test_only_files_over_the_limit_are_too_large():
    assert Attachment("a", size=11).isTooLarge(10)
    assert not Attachment("a", size=10).isTooLarge(10)
    assert not Attachment("a").isTooLarge(10)


class Shell:
    """Windows' shell, as far as it is asked for a file's properties."""

    def __init__(self, properties):
        self.properties = properties

    def NameSpace(self, folder):
        return self

    def ParseName(self, name):
        self.name = name
        return self if name in self.properties else None

    def ExtendedProperty(self, key):
        return self.properties[self.name].get(key)


def test_one_file_without_details_does_not_keep_them_from_the_others():
    items = [Attachment(name, size=1) for name in ("odd.jpg", "a.jpg", "b.mp4", "c.pdf")]
    shell = Shell(
        {
            "a.jpg": {"System.Image.HorizontalSize": 640, "System.Image.VerticalSize": 480},
            "b.mp4": {"System.Media.Duration": 125_000_000, "System.Video.FrameWidth": 1280},
            "c.pdf": {},
        }
    )
    attachments._readProperties(shell, items)
    assert [(i.width, i.height, i.seconds, i.pages) for i in items] == [
        (0, 0, 0, 0),
        (640, 480, 0, 0),
        (1280, 0, 12.5, 0),
        (0, 0, 0, 0),
    ]


def test_the_size_is_known_even_when_windows_takes_too_long(tmp_path, monkeypatch):
    path = tmp_path / "a.txt"
    path.write_bytes(b"abc")
    monkeypatch.setattr(attachments, "_askWindows", lambda items: time.sleep(0.5))
    items = [Attachment(str(path)), Attachment(str(tmp_path / "gone.txt"))]
    attachments.readDetails(items, timeout=0.01)
    assert [item.size for item in items] == [3, None]


@pytest.mark.parametrize(
    ("name", "mime"),
    [
        ("song.MP3", "audio/mpeg"),
        ("note.opus", "audio/ogg; codecs=opus"),
        ("memo.m4a", "audio/mp4"),
        ("photo.webp", "image/webp"),
        ("clip.mkv", "video/x-matroska"),
        ("cv.pdf", "application/pdf"),
        ("no extension", "application/octet-stream"),
    ],
)
def test_whatsapp_is_told_what_a_file_is_whatever_windows_calls_it(name, mime, monkeypatch):
    if not name.endswith(".pdf"):
        monkeypatch.setattr(attachments.mimetypes, "guess_type", lambda path: (None, None))
    assert attachments.mimeType(name) == mime


def test_a_file_attached_again_goes_as_it_was_chosen_last():
    song = Attachment(r"C:\a\song.amr", caption="listen")
    items = [song]
    other = Attachment(r"C:\a\other.mp3")
    added = attachments.addTo(items, [Attachment(r"C:\A\SONG.amr", asDocument=True), other])
    assert items == [song, other]
    assert added == [other]
    assert song.asDocument and song.caption == "listen"
