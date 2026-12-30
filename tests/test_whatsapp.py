import base64
import json
import sys
import threading
import types

import pytest
from fakeBrowser import FakeBrowser
from whatsAppAccess import cdp, whatsApp

# The page already has this version's bridge.
CURRENT_BRIDGE = "!!(window.__waAccess && window.__waAccess.sourceHash === "
LINKED = {
    CURRENT_BRIDGE: True,
    "window.__waAccess.authState()": {"socket": "CONNECTED", "needsLink": False, "ready": True},
}
CHATS = [{"id": "1@c.us", "title": "Budi", "isGroup": False, "unread": 2}]
WHATSAPP_TABS = [
    {"type": "page", "url": "https://web.whatsapp.com/", "targetId": "T1"},
    {"type": "page", "url": "https://example.com/", "targetId": "T2"},
]


def page(expressions: dict, targets=None):
    """A browser with one WhatsApp tab. expressions maps the start of an expression to its value or error."""
    targets = WHATSAPP_TABS if targets is None else targets

    def handler(message):
        method = message["method"]
        if method == "Target.getTargets":
            return {"targetInfos": targets}
        if method == "Target.attachToTarget":
            assert message["params"] == {"targetId": "T1", "flatten": True}
            return {"sessionId": "S1"}
        if method == "Runtime.evaluate":
            expression = message["params"]["expression"]
            for start, value in expressions.items():
                if expression.startswith(start):
                    if isinstance(value, Exception):
                        description = str(value) + "\n    at x (y.js:1:2)"
                        return {
                            "result": {"type": "object"},
                            "exceptionDetails": {"exception": {"description": description}},
                        }
                    return {"result": {"type": "object", "value": value}}
            return {"result": {"type": "undefined"}}
        return {}

    return FakeBrowser(handler)


def session_for(browser, **kwargs):
    target = cdp.DebuggableBrowser(
        cdp.Browser("Brave", None, "brave.exe", ""), browser.port, "/devtools/browser/x"
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target], **kwargs)
    session.connect(target)
    return session


def test_connect_attaches_to_the_whatsapp_tab_and_installs_the_bridge():
    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser)
    assert session.connected
    assert session.browserName == "Brave"
    methods = [m["method"] for m in browser.received]
    assert methods[:4] == [
        "Target.getTargets",
        "Target.attachToTarget",
        "Runtime.addBinding",
        "Runtime.enable",
    ]
    expressions = [m["params"]["expression"] for m in browser.received if m["method"] == "Runtime.evaluate"]
    assert expressions[0].startswith(CURRENT_BRIDGE)
    session.close()


def test_the_bridge_is_installed_when_the_page_has_none():
    browser = page(
        {
            "window.__waAccess.authState()": {"socket": "CONNECTED", "needsLink": False, "ready": True},
            "window.__waAccess.install()": True,
        }
    )
    session = session_for(browser)
    expressions = [m["params"]["expression"] for m in browser.received if m["method"] == "Runtime.evaluate"]
    assert any("window.__waAccess = {" in e for e in expressions)
    session.close()


def test_a_bridge_from_another_version_is_replaced():
    browser = page(
        {
            CURRENT_BRIDGE: False,
            "window.__waAccess.authState()": {"socket": "CONNECTED", "needsLink": False, "ready": True},
            "window.__waAccess.install()": True,
        }
    )
    session = session_for(browser)
    expressions = [m["params"]["expression"] for m in browser.received if m["method"] == "Runtime.evaluate"]
    source = next(i for i, e in enumerate(expressions) if "window.__waAccess = {" in e)
    # The new copy unhooks the old one itself, then is marked as this version's.
    assert "old.unhook()" in expressions[source]
    assert expressions[source + 1].startswith("window.__waAccess.sourceHash = ")
    session.close()


def test_a_failed_install_leaves_nothing_connected():
    lost = threading.Event()
    browser = page(
        {
            **LINKED,
            "window.__waAccess.install()": Exception("Error: Requiring unknown module 'WAWebMsgModel'"),
        }
    )
    target = cdp.DebuggableBrowser(
        cdp.Browser("Brave", None, "brave.exe", ""), browser.port, "/devtools/browser/x"
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target], onDisconnect=lost.set)
    with pytest.raises(whatsApp.WhatsAppError):
        session.connect(target)
    assert not session.connected
    # Not a lost connection: the caller reports the failure, and may simply try again.
    assert not lost.wait(0.5)


def test_features_whatsapp_took_away_are_kept_for_the_add_on_to_report():
    browser = page(
        {
            "window.__waAccess.install()": True,
            **LINKED,
            "window.__waAccess.missingFeatures()": ["reactions: WAWebCollections.Reactions is missing"],
        }
    )
    session = session_for(browser)
    assert session.missingFeatures == ["reactions: WAWebCollections.Reactions is missing"]
    session.close()


def test_a_call_is_tried_again_only_when_the_page_lost_the_bridge():
    sends = []

    def handler(message):
        method = message["method"]
        if method == "Target.getTargets":
            return {"targetInfos": WHATSAPP_TABS}
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method != "Runtime.evaluate":
            return {}
        expression = message["params"]["expression"]
        value = None
        if expression.startswith("window.__waAccess.sendText("):
            sends.append(expression)
            if len(sends) == 1:
                # The page reloaded: there is no bridge, so the function never ran.
                description = "TypeError: Cannot read properties of undefined (reading 'sendText')"
                return {
                    "result": {"type": "object"},
                    "exceptionDetails": {"exception": {"description": description}},
                }
            value = True
        elif expression.startswith('typeof window.__waAccess === "undefined"'):
            value = len(sends) == 1
        elif expression.startswith((CURRENT_BRIDGE, "window.__waAccess.install()")):
            value = True
        elif expression.startswith("window.__waAccess.authState()"):
            value = LINKED["window.__waAccess.authState()"]
        return {"result": {"type": "object", "value": value}}

    session = session_for(FakeBrowser(handler))
    session.sendText("1@c.us", "halo")
    assert len(sends) == 2
    session.close()


def test_a_failed_send_is_not_sent_again_while_the_bridge_is_there():
    browser = page(
        {
            "window.__waAccess.install()": True,
            **LINKED,
            "window.__waAccess.sendText(": Exception("TypeError: x is not a function"),
            'typeof window.__waAccess === "undefined"': False,
        }
    )
    session = session_for(browser)
    with pytest.raises(whatsApp.WhatsAppError):
        session.sendText("1@c.us", "halo")
    sends = [
        m
        for m in browser.received
        if m["method"] == "Runtime.evaluate"
        and m["params"]["expression"].startswith("window.__waAccess.sendText(")
    ]
    assert len(sends) == 1
    session.close()


def test_no_whatsapp_tab():
    browser = page({}, targets=[WHATSAPP_TABS[1]])
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session_for(browser)
    assert error.value.code == "noWhatsAppTab"


def test_refused_connection():
    browser = FakeBrowser(refuse=True)
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session_for(browser)
    assert error.value.code == "refused"


def test_calls_pass_arguments_as_json_and_return_values():
    browser = page({"window.__waAccess.install()": True, **LINKED, "window.__waAccess.chats(": CHATS})
    session = session_for(browser)
    assert session.chats() == CHATS
    text = 'Halo "kamu"\nbaris dua'
    session.sendText("1@c.us", text)
    expression = browser.received[-1]["params"]["expression"]
    assert expression == f'window.__waAccess.sendText({json.dumps("1@c.us")}, {json.dumps(text)}, "", [])'
    assert browser.received[-1]["sessionId"] == "S1"
    session.sendText("1@c.us", "setuju", "false_1@c.us_ABC")
    expression = browser.received[-1]["params"]["expression"]
    assert expression == 'window.__waAccess.sendText("1@c.us", "setuju", "false_1@c.us_ABC", [])'
    session.chatAction("1@c.us", "mute", -1)
    expression = browser.received[-1]["params"]["expression"]
    assert expression == 'window.__waAccess.chatAction("1@c.us", "mute", -1)'
    session.close()


@pytest.mark.parametrize(
    ("thrown", "code", "detail"),
    [
        ("Error: chatNotFound", "chatNotFound", ""),
        ("Error: microphone:NotAllowedError", "microphone", "NotAllowedError"),
        ("Error: sendFailed:ERROR_UNKNOWN", "sendFailed", "ERROR_UNKNOWN"),
        ("TypeError: Cannot read properties of undefined", "failed", "TypeError: Cannot read"),
    ],
)
def test_page_errors_become_codes(thrown, code, detail):
    browser = page(
        {"window.__waAccess.install()": True, **LINKED, "window.__waAccess.sendText(": Exception(thrown)}
    )
    session = session_for(browser)
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session.sendText("1@c.us", "x")
    assert error.value.code == code
    assert error.value.detail.startswith(detail)
    session.close()


def main_context(browser, contextId=7):
    """The browser reports WhatsApp's own page context, as Runtime.enable does."""
    browser.send(
        {
            "method": "Runtime.executionContextCreated",
            "params": {
                "context": {
                    "id": contextId,
                    "origin": "https://web.whatsapp.com",
                    "auxData": {"isDefault": True, "frameId": "T1"},
                }
            },
            "sessionId": "S1",
        }
    )


def binding(browser, payload, contextId=7):
    browser.send(
        {
            "method": "Runtime.bindingCalled",
            "params": {
                "name": whatsApp.EVENT_BINDING,
                "payload": json.dumps(payload),
                "executionContextId": contextId,
            },
            "sessionId": "S1",
        }
    )


def test_events_from_the_page_reach_the_listener():
    events = []
    received = threading.Event()

    def onEvent(event):
        if event.get("type") == "message":
            events.append(event)
            received.set()

    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onEvent=onEvent)
    main_context(browser)
    payload = {"type": "message", "message": {"id": "m1", "text": "halo"}, "chat": {"id": "1@c.us"}}
    binding(browser, payload)
    assert received.wait(5)
    assert events == [payload]
    session.close()


def test_events_before_whatsapps_own_context_is_known_are_dropped():
    events = []
    received = threading.Event()

    def onEvent(event):
        if event.get("type") == "message":
            events.append(event["message"]["text"])
            received.set()

    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onEvent=onEvent)
    early = {"type": "message", "message": {"id": "e", "text": "early"}, "chat": {"id": "1@c.us"}}
    binding(browser, early)
    main_context(browser)
    real = {"type": "message", "message": {"id": "r", "text": "real"}, "chat": {"id": "1@c.us"}}
    binding(browser, real)
    assert received.wait(5)
    assert events == ["real"]
    session.close()


def test_only_whatsapps_own_page_can_raise_events():
    events = []
    received = threading.Event()

    def onEvent(event):
        events.append(event)
        if event.get("type") == "message":
            received.set()

    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onEvent=onEvent)

    def binding(contextId, text):
        payload = {"type": "message", "message": {"id": text, "text": text}, "chat": {"id": "1@c.us"}}
        browser.send(
            {
                "method": "Runtime.bindingCalled",
                "params": {
                    "name": whatsApp.EVENT_BINDING,
                    "payload": json.dumps(payload),
                    "executionContextId": contextId,
                },
                "sessionId": "S1",
            }
        )

    # The page's own frame (frame id = target id) becomes the only source of events.
    browser.send(
        {
            "method": "Runtime.executionContextCreated",
            "params": {
                "context": {
                    "id": 7,
                    "origin": "https://web.whatsapp.com",
                    "auxData": {"isDefault": True, "frameId": "T1"},
                }
            },
            "sessionId": "S1",
        }
    )
    binding(9, "forged")
    binding(7, "real")
    assert received.wait(5)
    assert [e["message"]["text"] for e in events if e.get("type") == "message"] == ["real"]
    session.close()


def test_losing_the_browser_is_reported():
    lost = threading.Event()
    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onDisconnect=lost.set)
    browser.disconnect()
    assert lost.wait(5)
    assert not session.connected
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session.chats()
    assert error.value.code == "disconnected"


def test_closing_on_purpose_is_not_reported():
    lost = threading.Event()
    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onDisconnect=lost.set)
    session.close()
    assert not lost.wait(0.5)


def downloading(name: str, content: bytes = b"hello", chunk=None):
    """A linked page with one file to download, named by its sender."""
    return page(
        {
            "window.__waAccess.install()": True,
            **LINKED,
            "window.__waAccess.downloadStart(": {"id": "D1", "name": name, "size": len(content)},
            "window.__waAccess.downloadChunk(": (
                chunk if chunk is not None else base64.b64encode(content).decode("ascii")
            ),
            "window.__waAccess.downloadEnd(": True,
        }
    )


def test_a_download_is_saved_under_a_safe_name(tmp_path):
    session = session_for(downloading("..\\..\\lapor:an.pdf"))
    path = session.download("M1", folder=str(tmp_path))
    assert path == str(tmp_path / "lapor_an.pdf")
    assert (tmp_path / "lapor_an.pdf").read_bytes() == b"hello"


def test_a_download_never_replaces_a_file(tmp_path):
    (tmp_path / "foto.jpg").write_bytes(b"mine")
    (tmp_path / "foto (2).jpg").write_bytes(b"mine")
    session = session_for(downloading("foto.jpg"))
    assert session.download("M1", folder=str(tmp_path)) == str(tmp_path / "foto (3).jpg")
    assert (tmp_path / "foto.jpg").read_bytes() == b"mine"


@pytest.mark.skipif(sys.platform != "win32", reason="NTFS alternate data streams")
def test_a_download_is_marked_as_from_the_internet(tmp_path):
    session = session_for(downloading("tagihan.pdf"))
    path = session.download("M1", folder=str(tmp_path))
    with open(path + ":Zone.Identifier", encoding="ascii") as stream:
        assert "ZoneId=3" in stream.read()


def test_a_failed_download_leaves_no_partial_file(tmp_path):
    session = session_for(downloading("rusak.pdf", chunk=whatsApp.WhatsAppError("mediaGone")))
    with pytest.raises(whatsApp.WhatsAppError):
        session.download("M1", folder=str(tmp_path))
    assert list(tmp_path.iterdir()) == []


def test_saving_over_a_file_replaces_it_only_when_complete(tmp_path):
    target = tmp_path / "laporan.pdf"
    target.write_bytes(b"mine")
    session = session_for(downloading("laporan.pdf", b"new content"))
    assert session.download("M1", path=str(target)) == str(target)
    assert target.read_bytes() == b"new content"
    assert list(tmp_path.iterdir()) == [target]


def test_a_failed_save_keeps_the_file_that_was_there(tmp_path):
    target = tmp_path / "laporan.pdf"
    target.write_bytes(b"mine")
    session = session_for(downloading("laporan.pdf", chunk=whatsApp.WhatsAppError("mediaGone")))
    with pytest.raises(whatsApp.WhatsAppError):
        session.download("M1", path=str(target))
    assert target.read_bytes() == b"mine"
    assert list(tmp_path.iterdir()) == [target]


def test_a_file_to_open_that_cannot_be_marked_is_removed(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsApp.fileSafety, "markFromInternet", lambda path: False)
    session = session_for(downloading("foto.jpg"))
    with pytest.raises(whatsApp.WhatsAppError) as raised:
        session.download("M1", folder=str(tmp_path), requireMark=True)
    assert raised.value.code == "notMarked"
    assert list(tmp_path.iterdir()) == []
    # Not about to be opened: the file stays, unmarked.
    assert session.download("M1", folder=str(tmp_path)) == str(tmp_path / "foto.jpg")


def test_a_download_the_page_cannot_start_is_reported(tmp_path):
    browser = page({"window.__waAccess.install()": True, **LINKED, "window.__waAccess.downloadStart(": None})
    session = session_for(browser)
    with pytest.raises(whatsApp.WhatsAppError) as raised:
        session.download("M1", folder=str(tmp_path))
    assert raised.value.code == "noDownload"


def test_a_whatsapp_waiting_to_be_linked_says_so():
    browser = page(
        {
            "!!(window.__waAccess && window.__waAccess.authState)": True,
            "window.__waAccess.authState()": {"socket": "UNPAIRED", "needsLink": True, "ready": False},
        }
    )
    target = cdp.DebuggableBrowser(
        cdp.Browser("Brave", None, "brave.exe", ""), browser.port, "/devtools/browser/x"
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target])
    assert session.connect(target) == "needsLink"
    assert not session.linked
    session.close()


def test_the_hidden_browser_gets_chromes_user_agent_before_whatsapp_opens():
    browser = page(
        {"window.__waAccess.install()": True, **LINKED},
        targets=[{"type": "page", "url": "about:blank", "targetId": "T1"}],
    )
    target = cdp.DebuggableBrowser(
        cdp.Browser("Brave", None, "brave.exe", ""), browser.port, "/devtools/browser/x"
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target])
    hidden = whatsApp.HiddenOptions(
        "Mozilla/5.0 Chrome/157.0.0.0", {"brands": []}, "https://web.whatsapp.com/"
    )
    assert session.connect(target, hidden) == "ready"
    methods = [m["method"] for m in browser.received]
    assert not [m for m in methods if m.startswith("Network.")]
    override = methods.index("Emulation.setUserAgentOverride")
    assert override < methods.index("Page.navigate")
    assert browser.received[override]["params"] == {
        "userAgent": "Mozilla/5.0 Chrome/157.0.0.0",
        "userAgentMetadata": {"brands": []},
    }
    session.close()


def test_a_hidden_browser_taken_up_again_after_nvda_restarted_is_not_loaded_again():
    """A call may be going on in it: loading WhatsApp again would end the call."""
    browser = page({"window.__waAccess.install()": True, **LINKED})
    target = types.SimpleNamespace(
        browser=cdp.Browser("Brave", None, "brave.exe", ""),
        port=browser.port,
        wsPath="/devtools/browser/x",
        resumed=True,
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target])
    hidden = whatsApp.HiddenOptions(
        "Mozilla/5.0 Chrome/157.0.0.0", {"brands": []}, "https://web.whatsapp.com/"
    )
    assert session.connect(target, hidden) == "ready"
    methods = [m["method"] for m in browser.received]
    assert "Page.navigate" not in methods
    # Still Chrome's user agent, should WhatsApp ever load again by itself.
    assert "Emulation.setUserAgentOverride" in methods
    session.close()


def test_memory_is_given_back_when_a_call_ends():
    received = threading.Event()
    browser = page({"window.__waAccess.install()": True, **LINKED})
    original = browser.handler

    def handler(message):
        if message["method"] == "HeapProfiler.collectGarbage":
            received.set()
        return original(message)

    browser.handler = handler
    session = session_for(browser)
    main_context(browser)

    def call(state):
        binding(browser, {"type": "call", "call": state})

    call({"state": "connected", "isGroup": True})
    call(None)
    assert received.wait(5)
    methods = [m["method"] for m in browser.received]
    assert methods.index("Memory.simulatePressureNotification") < methods.index("HeapProfiler.collectGarbage")
    session.close()


def test_a_look_alike_tab_is_not_taken_for_whatsapp():
    browser = page(
        {}, targets=[{"type": "page", "url": "https://web.whatsapp.com.evil.example/", "targetId": "T1"}]
    )
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session_for(browser)
    assert error.value.code == "noWhatsAppTab"


def test_a_look_alike_origin_cannot_become_the_source_of_events():
    events = []
    received = threading.Event()

    def onEvent(event):
        events.append(event)
        if event.get("type") == "message":
            received.set()

    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser, onEvent=onEvent)

    def context(contextId, origin):
        browser.send(
            {
                "method": "Runtime.executionContextCreated",
                "params": {
                    "context": {
                        "id": contextId,
                        "origin": origin,
                        "auxData": {"isDefault": True, "frameId": "T1"},
                    }
                },
                "sessionId": "S1",
            }
        )

    context(7, "https://web.whatsapp.com")
    context(8, "https://web.whatsapp.com.evil.example")
    for contextId, text in ((8, "forged"), (7, "real")):
        payload = {"type": "message", "message": {"id": text, "text": text}, "chat": {"id": "1@c.us"}}
        browser.send(
            {
                "method": "Runtime.bindingCalled",
                "params": {
                    "name": whatsApp.EVENT_BINDING,
                    "payload": json.dumps(payload),
                    "executionContextId": contextId,
                },
                "sessionId": "S1",
            }
        )
    assert received.wait(5)
    assert [e["message"]["text"] for e in events if e.get("type") == "message"] == ["real"]
    session.close()


def reloading_page(firstSend):
    """A page whose first sendText fails as firstSend says, after which the bridge is gone."""
    sends = []

    def handler(message):
        method = message["method"]
        if method == "Target.getTargets":
            return {"targetInfos": WHATSAPP_TABS}
        if method == "Target.attachToTarget":
            return {"sessionId": "S1"}
        if method != "Runtime.evaluate":
            return {}
        expression = message["params"]["expression"]
        value = None
        if expression.startswith("window.__waAccess.sendText("):
            sends.append(expression)
            if len(sends) == 1:
                if isinstance(firstSend, KeyError):
                    raise firstSend
                return {
                    "result": {"type": "object"},
                    "exceptionDetails": {"exception": {"description": firstSend}},
                }
            value = True
        elif expression.startswith('typeof window.__waAccess === "undefined"'):
            value = len(sends) == 1
        elif expression.startswith((CURRENT_BRIDGE, "window.__waAccess.install()")):
            value = True
        elif expression.startswith("window.__waAccess.authState()"):
            value = LINKED["window.__waAccess.authState()"]
        return {"result": {"type": "object", "value": value}}

    return FakeBrowser(handler), sends


def test_a_call_made_while_the_bridge_was_missing_is_tried_again():
    browser, sends = reloading_page(
        "TypeError: Cannot read properties of undefined (reading 'sendText')\n    at <anonymous>:1:19"
    )
    session = session_for(browser)
    session.sendText("1@c.us", "halo")
    assert len(sends) == 2
    session.close()


def test_a_call_made_before_whatsapp_loaded_its_code_waits_and_is_tried_again():
    # WhatsApp reloaded itself and the bridge was back before WhatsApp's own module loader.
    browser, sends = reloading_page(
        "Error: notReady\n    at req (<anonymous>:22:10)\n    at <anonymous>:1:19"
    )
    session = session_for(browser)
    session.sendText("1@c.us", "halo")
    assert len(sends) == 2
    session.close()


@pytest.mark.parametrize(
    "firstSend",
    [
        # WhatsApp reloaded while the message was being sent: it may have gone already.
        KeyError("Execution context was destroyed."),
        # The same error from inside the bridge, not from a missing bridge.
        (
            "TypeError: Cannot read properties of undefined (reading 'sendText')\n"
            "    at Object.sendText (<anonymous>:812:30)\n    at <anonymous>:1:19"
        ),
        "TypeError: Cannot read properties of undefined (reading 'id')\n    at <anonymous>:1:19",
    ],
)
def test_a_call_that_may_have_run_is_never_tried_again(firstSend):
    browser, sends = reloading_page(firstSend)
    session = session_for(browser)
    with pytest.raises(whatsApp.WhatsAppError):
        session.sendText("1@c.us", "halo")
    assert len(sends) == 1
    session.close()


def test_a_connected_whatsapp_loading_its_chats_is_waited_for_longer():
    from whatsAppAccess.whatsApp import stillLoadingChats

    assert stillLoadingChats({"socket": "CONNECTED"}, 90)
    assert not stillLoadingChats({"socket": "CONNECTED"}, 250)
    # Still loading WhatsApp itself, or waiting to be linked: the usual wait applies.
    assert not stillLoadingChats({"socket": "LOADING"}, 90)
    assert not stillLoadingChats({}, 90)
    assert not stillLoadingChats({"socket": "UNPAIRED_IDLE"}, 90)


@pytest.mark.parametrize(
    ("title", "name"),
    [
        ("Scramble up ur name 😍 #foryoupage | TikTok", "Scramble up ur name 😍 #foryoupage"),
        ("Me at the zoo - YouTube", "Me at the zoo"),
        # Pages that only have the site's name yet.
        ("TikTok - Make Your Day", ""),
        ("YouTube", ""),
        ("", ""),
    ],
)
def test_videos_are_named_without_their_sites_name(title, name):
    assert whatsApp.previewTitle(title) == name


def preview_browser(closed: list):
    """A browser with WhatsApp's tab, where each new tab is a page with a video playing."""
    created = iter(["V1", "V2", "V3"])

    def handler(message):
        method, params = message["method"], message.get("params", {})
        if method == "Target.getTargets":
            return {"targetInfos": WHATSAPP_TABS[:1]}
        if method == "Target.createTarget":
            return {"targetId": next(created)}
        if method == "Target.attachToTarget":
            return {"sessionId": "S1" if params["targetId"] == "T1" else "P" + params["targetId"]}
        if method == "Target.closeTarget":
            closed.append(params["targetId"])
            return {}
        if method == "Runtime.evaluate":
            if message.get("sessionId", "S1") != "S1":
                return {"result": {"type": "object", "value": {"found": True, "title": "Cat video | TikTok"}}}
            for start, value in {"window.__waAccess.install()": True, **LINKED}.items():
                if params["expression"].startswith(start):
                    return {"result": {"type": "object", "value": value}}
            return {"result": {"type": "undefined"}}
        return {}

    return FakeBrowser(handler)


def test_a_video_takes_the_place_of_the_one_before_and_is_not_closed_by_it():
    closed = []
    session = session_for(preview_browser(closed))
    first = session.openPreview("https://www.tiktok.com/@a/video/1", 50)
    assert first["title"] == "Cat video"
    second = session.openPreview("https://youtu.be/x", 50)
    # The first video's tab closed when the second opened.
    assert closed == ["V1"]
    # Closing the first video, late, leaves the second playing.
    assert session.closePreview(first["generation"]) is False
    assert closed == ["V1"]
    assert session.closePreview(second["generation"]) is True
    assert closed == ["V1", "V2"]
    session.close()


def hidden_session(browser, **kwargs):
    target = cdp.DebuggableBrowser(
        cdp.Browser("Brave", None, "brave.exe", ""), browser.port, "/devtools/browser/x"
    )
    session = whatsApp.WhatsAppSession(findBrowsers=lambda: [target], **kwargs)
    hidden = whatsApp.HiddenOptions("Mozilla/5.0", {"brands": []}, "https://web.whatsapp.com/")
    assert session.connect(target, hidden) == "ready"
    return session


def expressions_of(browser):
    return [m["params"]["expression"] for m in browser.received if m["method"] == "Runtime.evaluate"]


def test_the_hidden_browser_gets_blank_pictures_instead_of_downloading_them():
    answered = threading.Event()
    browser = page({"window.__waAccess.install()": True, **LINKED})
    original = browser.handler

    def handler(message):
        if message["method"] == "Fetch.fulfillRequest":
            answered.set()
        return original(message)

    browser.handler = handler
    session = hidden_session(browser)
    methods = [m["method"] for m in browser.received]
    # Before WhatsApp opens, and only pictures: messages' media is fetched by the add-on's own code.
    assert methods.index("Fetch.enable") < methods.index("Page.navigate")
    enabled = browser.received[methods.index("Fetch.enable")]["params"]
    assert enabled == {"patterns": [{"urlPattern": "https://*", "resourceType": "Image"}]}
    browser.send({"method": "Fetch.requestPaused", "params": {"requestId": "R1"}, "sessionId": "S1"})
    assert answered.wait(5)
    answer = next(m for m in browser.received if m["method"] == "Fetch.fulfillRequest")
    assert answer["sessionId"] == "S1"
    assert answer["params"]["requestId"] == "R1"
    assert answer["params"]["responseCode"] == 200
    assert base64.b64decode(answer["params"]["body"]).startswith(b"GIF89a")
    assert "window.__waAccess.setLowData(true)" in expressions_of(browser)
    session.close()


def test_the_users_own_browser_keeps_its_pictures_and_downloads():
    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser)
    assert "Fetch.enable" not in [m["method"] for m in browser.received]
    assert not [e for e in expressions_of(browser) if "setLowData" in e]
    session.close()


@pytest.mark.parametrize(("reopened", "trimmed"), [(False, True), (True, False)])
def test_memory_is_given_back_after_the_window_closes_unless_it_opens_again(monkeypatch, reopened, trimmed):
    monkeypatch.setattr(whatsApp, "IDLE_TRIM_DELAY_SECONDS", 0.3)
    collected = threading.Event()
    browser = page({"window.__waAccess.install()": True, **LINKED})
    original = browser.handler

    def handler(message):
        if message["method"] == "HeapProfiler.collectGarbage":
            collected.set()
        return original(message)

    browser.handler = handler
    session = session_for(browser)
    session.setWindowOpen(True)
    session.setWindowOpen(False)
    if reopened:
        session.setWindowOpen(True)
    assert collected.wait(1.5) is trimmed
    assert ("window.__waAccess.releaseCaches()" in expressions_of(browser)) is trimmed
    session.close()


def test_a_slow_page_is_waited_for_while_parts_of_it_arrive():
    assert whatsApp.stillLoadingPage(waited=61, sinceProgress=5)
    # Nothing arrives any more, or it takes too long altogether.
    assert not whatsApp.stillLoadingPage(waited=130, sinceProgress=whatsApp.PAGE_STALLED_SECONDS)
    assert not whatsApp.stillLoadingPage(whatsApp.LOADING_CHATS_TIMEOUT_SECONDS, sinceProgress=1)


def test_memory_is_given_back_by_growth_and_in_use_only_when_it_is_a_lot():
    megabyte = 1024 * 1024
    assert whatsApp.needsTrim(200 * megabyte, trimmedAt=150 * megabyte, idle=True)
    # A big account at rest is left alone; it holds nothing that could be given back.
    assert not whatsApp.needsTrim(400 * megabyte, trimmedAt=390 * megabyte, idle=True)
    # At the window or in a call, a pause is felt: only when it is really a lot.
    assert not whatsApp.needsTrim(250 * megabyte, trimmedAt=100 * megabyte, idle=False)
    assert whatsApp.needsTrim(350 * megabyte, trimmedAt=200 * megabyte, idle=False)
    # An account that is always over the limit does not pause every few minutes of a call for nothing.
    assert not whatsApp.needsTrim(350 * megabyte, trimmedAt=340 * megabyte, idle=False)


def test_a_message_still_on_its_way_is_not_a_failed_one(monkeypatch):
    session = session_for(page({"window.__waAccess.install()": True, **LINKED}))

    def tooLong(function, *args, timeout=0):
        raise whatsApp.WhatsAppError("timedOut", "")

    monkeypatch.setattr(session, "_bridge", tooLong)
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session.sendText("1@c.us", "halo")
    # WhatsApp goes on trying: sending it again would send it twice.
    assert error.value.code == "sendPending"
    with pytest.raises(whatsApp.WhatsAppError) as error:
        session.loadEarlier("1@c.us", "m1", 5)
    assert error.value.code == "timedOut"
    session.close()


def test_a_large_file_is_waited_for_longer():
    assert whatsApp.uploadSeconds(0) == 300
    assert whatsApp.uploadSeconds(60_000_000) == 1300


def test_a_setting_whatsapp_no_longer_takes_does_not_keep_the_add_on_from_connecting():
    session = session_for(
        page(
            {
                "window.__waAccess.install()": True,
                **LINKED,
                "window.__waAccess.setCallAudio(": Exception("Error: noModule"),
            }
        )
    )
    assert session.connected and session.linked
    session.close()


def test_a_frame_in_the_page_does_not_end_a_call_but_a_new_page_does(monkeypatch):
    events = []
    session = session_for(page({"window.__waAccess.install()": True, **LINKED}), onEvent=events.append)
    events.clear()
    session._inCall = True
    session._reinstall(False)
    assert [e["type"] for e in events] == ["chatsChanged"]
    events.clear()
    session._reinstall(True)
    assert events == [
        {"type": "call", "call": None},
        {"type": "pageReloaded", "ready": True},
        {"type": "chatsChanged"},
    ]
    session.close()


def test_the_hidden_browser_is_asked_to_keep_the_login_when_the_disk_fills_up():
    """Without the permission it says no, and may remove WhatsApp's databases: the phone has to be linked again."""
    kept = "window.__waAccess.keepStorage("
    browser = page({"window.__waAccess.install()": True, **LINKED, kept: True})
    session = hidden_session(browser)
    methods = [m["method"] for m in browser.received]
    granted = methods.index("Browser.grantPermissions")
    assert "durableStorage" in browser.received[granted]["params"]["permissions"]
    # Before WhatsApp loads, which asks for it once.
    assert granted < methods.index("Page.navigate")
    assert any(e.startswith(kept) for e in expressions_of(browser))
    session.close()


def test_the_users_own_browser_is_not_asked_to_keep_anything():
    browser = page({"window.__waAccess.install()": True, **LINKED})
    session = session_for(browser)
    assert not any("keepStorage" in e for e in expressions_of(browser))
    assert "Browser.grantPermissions" not in [m["method"] for m in browser.received]
    session.close()


def test_whatsapp_passing_its_login_page_does_not_ask_to_link_again(monkeypatch):
    monkeypatch.setattr(whatsApp.time, "sleep", lambda seconds: None)
    states = [{"socket": "LOGIN_PAGE", "needsLink": True, "ready": False, "account": True}] * 3
    states.append(LINKED["window.__waAccess.authState()"])
    browser = page({"window.__waAccess.install()": True, **LINKED})
    original = browser.handler

    def handler(message):
        expression = message["params"].get("expression", "")
        if expression == "window.__waAccess.authState()" and len(states) > 1:
            return {"result": {"type": "object", "value": states.pop(0)}}
        return original(message)

    browser.handler = handler
    session = session_for(browser)
    assert session.linked
    session.close()


def test_a_login_that_is_gone_is_told_at_once_and_one_that_stays_away_after_a_while(monkeypatch):
    gone = {"socket": "UNPAIRED", "needsLink": True, "ready": False, "account": False}
    for account, settles in ((False, 1000), (True, 0)):
        monkeypatch.setattr(whatsApp, "LINK_SETTLES_SECONDS", settles)
        browser = page(
            {**LINKED, "window.__waAccess.authState()": {**gone, "account": account}},
        )
        session = session_for(browser)
        assert session.connected and not session.linked
        session.close()


def test_a_download_tells_its_progress(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsApp, "PROGRESS_SECONDS", 0.01)
    told = threading.Event()
    seen = []
    browser = downloading("video.mp4")
    session = session_for(browser)
    bridge = session._bridge

    def slowBridge(function, *args, **kwargs):
        if function == "downloadStart":
            assert told.wait(5)
        return bridge(function, *args, **kwargs)

    def evaluate(expression, *args):
        if "transferProgress" in expression:
            assert expression == 'window.__waAccess.transferProgress("M1")'
            return {"done": 30, "total": 120}
        return original(expression, *args)

    def progress(done, total):
        seen.append((done, total))
        told.set()

    original = session._evaluate
    monkeypatch.setattr(session, "_bridge", slowBridge)
    monkeypatch.setattr(session, "_evaluate", evaluate)
    path = session.download("M1", folder=str(tmp_path), onProgress=progress)
    assert (tmp_path / "video.mp4").read_bytes() == b"hello"
    assert path and seen[0] == (30, 120)


def test_failing_to_ask_for_progress_does_not_stop_a_file(tmp_path, monkeypatch):
    monkeypatch.setattr(whatsApp, "PROGRESS_SECONDS", 0.01)
    session = session_for(page({"window.__waAccess.install()": True, **LINKED}))
    asked = threading.Event()

    def evaluate(expression, *args):
        if "transferProgress" in expression:
            asked.set()
            raise whatsApp.WhatsAppError("failed")

    def bridge(function, *args, **kwargs):
        if function == "sendFile":
            assert asked.wait(5)

    monkeypatch.setattr(session, "_evaluate", evaluate)
    monkeypatch.setattr(session, "_bridge", bridge)
    file = tmp_path / "a.pdf"
    file.write_bytes(b"x")
    session.sendFile("1@c.us", str(file), "document", "application/pdf", onProgress=lambda done, total: None)
