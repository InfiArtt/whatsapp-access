import ast
import re
import zipfile
from collections import Counter

import pytest
from conftest import ROOT
from whatsAppAccess import localization, messageText, shortcuts

import build_addon

ADDON_DIR = ROOT / "addon"
LOCALE = ADDON_DIR / "locale"
CATALOGS = [LOCALE / language / "LC_MESSAGES" / "nvda.po" for language in ("id", "tr")]


def translatable_strings() -> set[str]:
    """Every string literal passed to _() in the add-on's code."""
    found = set()
    for path in ADDON_DIR.rglob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            if isinstance(node, ast.Call) and getattr(node.func, "id", None) == "_":
                assert isinstance(node.args[0], ast.Constant), (
                    f"Non-literal _() argument in {path}:{node.lineno}"
                )
                found.add(node.args[0].value)
    return found


@pytest.mark.parametrize("path", CATALOGS)
def test_every_translatable_string_has_a_translation(path):
    catalog = build_addon.parse_po(path)
    missing = translatable_strings() - set(catalog)
    assert not missing, f"Add these to {path}: {missing}"
    assert all(catalog[msgid] for msgid in translatable_strings())


@pytest.mark.parametrize("path", CATALOGS)
def test_translations_keep_format_placeholders(path):
    for msgid, msgstr in build_addon.parse_po(path).items():
        assert Counter(re.findall(r"\{\w+\}", msgid)) == Counter(re.findall(r"\{\w+\}", msgstr)), msgid


@pytest.mark.parametrize("path", CATALOGS)
def test_translations_keep_accelerators(path):
    for msgid, msgstr in build_addon.parse_po(path).items():
        assert msgid.count("&") == msgstr.count("&"), msgid


def test_turkish_mnemonics_match_documented_shortcuts():
    catalog = build_addon.parse_po(CATALOGS[1])
    for label, key in {
        "&Search chats:": "s",
        "&Messages:": "m",
        "Typ&e a message:": "e",
        "&Attach": "a",
    }.items():
        assert catalog[label].partition("&")[2][0].lower() == key


def test_package_contains_plugin_bridge_manifest_and_translations():
    output = build_addon.build()
    with zipfile.ZipFile(output) as archive:
        names = set(archive.namelist())
    assert {
        "manifest.ini",
        "installTasks.py",
        "globalPlugins/whatsAppAccess/__init__.py",
        "globalPlugins/whatsAppAccess/pageBridge.js",
        "sounds/sent.wav",
        "sounds/received.wav",
        "sounds/recordStart.wav",
        "sounds/recordStop.wav",
        "sounds/pause.wav",
        "sounds/discard.wav",
        "sounds/ring.wav",
        "sounds/notifyBell.wav",
        "sounds/notifyKalimba.wav",
        "sounds/notifyFlute.wav",
        "sounds/tick.wav",
        "sounds/micOff.wav",
        "sounds/micOn.wav",
        "sounds/callJoin.wav",
        "sounds/callLeave.wav",
        "sounds/callHand.wav",
        "sounds/callReaction.wav",
        "sounds/chatOpen.wav",
        "sounds/openChatMessage.wav",
        "sounds/voiceNext.wav",
        "sounds/voiceEnd.wav",
        "sounds/chatClose.wav",
        "locale/id/LC_MESSAGES/nvda.mo",
        "locale/id/manifest.ini",
        "locale/tr/LC_MESSAGES/nvda.mo",
        "locale/tr/manifest.ini",
        "doc/en/readme.html",
        "doc/id/readme.html",
        "doc/tr/readme.html",
        "COPYING.txt",
    } <= names
    assert not any(name.endswith((".po", ".pyc")) for name in names)


def test_packaged_language_selection(tmp_path, monkeypatch):
    with zipfile.ZipFile(build_addon.build()) as archive:
        for language in ("id", "tr"):
            archive.extract(f"locale/{language}/LC_MESSAGES/nvda.mo", tmp_path)
    monkeypatch.setattr(localization, "_locale", tmp_path / "locale")
    monkeypatch.setattr(localization, "_catalog", localization._catalog)

    localization.setLanguage("tr", "en")
    assert messageText.duration(65) == "1 dakika 5 saniye"
    assert shortcuts.sections()[1][0] == "Genel"
    assert messageText.content({"type": "group_departure", "sender": "Işık"}) == "Işık gruptan ayrıldı"
    localization.setLanguage("en", "tr")
    assert messageText.duration(65) == "1 min 5 sec"
    localization.setLanguage("nvda", "tr_TR")
    assert messageText.duration(65) == "1 dakika 5 saniye"
    localization.setLanguage("nvda", "id")
    assert messageText.duration(65) != "1 min 5 sec"
    localization.setLanguage("nvda", "de")
    assert messageText.duration(65) == "1 min 5 sec"
