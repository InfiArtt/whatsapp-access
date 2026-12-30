"""Pure helpers in pageBridge.js, run with Node when it is installed (it is on GitHub's Windows runners)."""

import json
import shutil
import subprocess

import pytest
from conftest import PACKAGE_DIR
from whatsAppAccess import messageText

NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="Node.js is not installed")

RUN_HELPER = """
const fs = require("fs");
// Git on Windows may check the file out with CRLF line ends; the functions are found by their line ends.
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\\r\\n/g, "\\n");
const start = source.indexOf("\\tfunction replaceMentions");
const end = source.indexOf("\\tasync function sendText");
const replaceMentions = new Function(source.slice(start, end) + "; return replaceMentions;")();
const [text, mentions] = JSON.parse(process.argv[2]);
const result = replaceMentions(text, mentions);
process.stdout.write(JSON.stringify({ text: result.text, used: [...result.used].sort() }));
"""

MENTIONS = [
    {"name": "An", "number": "111"},
    {"name": "Andi", "number": "222"},
    {"name": "Dr. (Budi)", "number": "333"},
]


def mention(text: str) -> dict:
    result = subprocess.run(
        [NODE, "-e", RUN_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([text, MENTIONS])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("written", "sent", "used"),
    [
        ("@Andi halo", "@222 halo", ["Andi"]),
        ("@An dan @Andi", "@111 dan @222", ["An", "Andi"]),
        ("@An, ok", "@111, ok", ["An"]),
        ("hai @Dr. (Budi)!", "hai @333!", ["Dr. (Budi)"]),
        # Only whole names: neither "@Analis" nor "@Anx" mentions An.
        ("@Analis", "@Analis", []),
        ("email@Anx", "email@Anx", []),
    ],
)
def test_mentions_use_whole_names_only(written, sent, used):
    assert mention(written) == {"text": sent, "used": used}


MEDIA_HELPER = r"""
const fs = require("fs");
// Git on Windows may check the file out with CRLF line ends; the functions are found by their line ends.
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\t// The HKDF \"info\" WhatsApp uses");
const end = source.indexOf("\t// Downloads a message's file for the add-on to save");
const [mode] = JSON.parse(process.argv[2]);

(async () => {
    const plain = new TextEncoder().encode("a voice note, more or less");
    const mediaKey = crypto.getRandomValues(new Uint8Array(32));
    const base = await crypto.subtle.importKey("raw", mediaKey, "HKDF", false, ["deriveBits"]);
    const expanded = new Uint8Array(await crypto.subtle.deriveBits(
        { name: "HKDF", hash: "SHA-256", salt: new Uint8Array(32), info: new TextEncoder().encode("WhatsApp Audio Keys") },
        base, 112 * 8));
    const iv = expanded.slice(0, 16);
    const aes = await crypto.subtle.importKey("raw", expanded.slice(16, 48), "AES-CBC", false, ["encrypt"]);
    const enc = new Uint8Array(await crypto.subtle.encrypt({ name: "AES-CBC", iv }, aes, plain));
    const hmacKey = await crypto.subtle.importKey("raw", expanded.slice(48, 80), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
    const mac = new Uint8Array(await crypto.subtle.sign("HMAC", hmacKey, new Uint8Array([...iv, ...enc]))).slice(0, 10);
    const file = new Uint8Array([...enc, ...mac]);
    if (mode === "damaged") file[3] ^= 1;
    let fetched = null;
    let sent = 0;
    globalThis.fetch = async (url) => {
        fetched = url;
        if (mode === "saysHuge") {
            return new Response(file, { headers: { "content-length": String(10 ** 9) } });
        }
        if (mode === "endless") {
            // No length given, and more bytes than any limit: reading must stop by itself.
            const chunk = new Uint8Array(64 * 1024);
            return new Response(new ReadableStream({
                pull(controller) {
                    sent += chunk.length;
                    controller.enqueue(chunk);
                },
            }));
        }
        return new Response(file);
    };
    const downloadMedia = new Function(source.slice(start, end) + "; return downloadMedia;")();
    const m = {
        type: "ptt",
        mimetype: "audio/ogg; codecs=opus",
        mediaKey: Buffer.from(mediaKey).toString("base64"),
        directPath: mode === "elsewhere" ? "//evil.example/x" : "/v/t62.7117-24/abc?ccb=11",
    };
    try {
        const blob = await downloadMedia(m, mode === "small" ? 4 : 1024 * 1024);
        process.stdout.write(JSON.stringify({ ok: true, text: await blob.text(), fetched }));
    } catch (e) {
        const readTooMuch = sent > 2 * 1024 * 1024;
        process.stdout.write(JSON.stringify({ ok: false, error: e.message, fetched, readTooMuch }));
    }
})();
"""


def media(mode: str) -> dict:
    result = subprocess.run(
        [NODE, "-e", MEDIA_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_media_is_checked_then_decrypted():
    result = media("good")
    assert result == {
        "ok": True,
        "text": "a voice note, more or less",
        "fetched": "https://mmg.whatsapp.net/v/t62.7117-24/abc?ccb=11",
    }


def test_damaged_media_is_refused():
    assert media("damaged") == {
        "ok": False,
        "error": "mediaGone:damaged",
        "fetched": "https://mmg.whatsapp.net/v/t62.7117-24/abc?ccb=11",
        "readTooMuch": False,
    }


def test_media_from_another_host_is_not_fetched():
    result = media("elsewhere")
    assert result["ok"] is False
    assert result["fetched"] is None


@pytest.mark.parametrize("mode", ["saysHuge", "endless", "small"])
def test_media_larger_than_the_limit_is_not_read(mode):
    # Whatever size the message claims, the download stops at the limit.
    result = media(mode)
    assert result["ok"] is False
    assert result["error"] == "mediaGone:tooLarge"
    assert result["readTooMuch"] is False


NAMES_HELPER = r"""
const fs = require("fs");
// Git on Windows may check the file out with CRLF line ends; the functions are found by their line ends.
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
// Each function from "\tfunction name(" to the tab and brace that close it.
const take = (name) => {
    const plain = source.indexOf("\tfunction " + name + "(");
    const start = plain >= 0 ? plain : source.indexOf("\tasync function " + name + "(");
    return source.slice(start, source.indexOf("\n\t}\n", start) + 4);
};
const wid = (text) => {
    const [user, server] = text.split("@");
    return { user, server, toString: () => text };
};
const [contacts, phones, ask, showNumbers, notContact] = JSON.parse(process.argv[2]);
const Contact = { get: (id) => {
    const found = contacts[String(id)];
    return found ? Object.assign({ id: wid(String(id)) }, found) : undefined;
} };
const req = (module) => ({
    WAWebApiContact: { getPhoneNumber: (id) => (phones[String(id)] ? wid(phones[String(id)]) : null) },
    WAWebWidFactory: { createWid: wid },
    WAWebSendMessageEditAction: { sendMessageEdit: (m, text, options) => edited.push([text, options]) },
})[module];
const messages = {};
const groups = { "120363001@g.us": "Keluarga" };
const msgs = { getModelsArray: () => [{ author: wid("90300@lid"), notifyName: "Rina" }] };
const Chat = { get: (id) => (groups[String(id)] ? { title: groups[String(id)] } : String(id) === "chat@g.us" ? { msgs } : undefined) };
const collections = () => ({ Contact, Chat });
const edited = [];
const code = "const VERIFIED_HIGH = 2; const getMsg = (id) => messages[id]; const myIdSet = () => new Set(['50000@lid']); const chatTitle = (c) => c.title;" +
    "let unknownPerson = 'unknown person'; let showNumbers = " + JSON.stringify(showNumbers) + ";" +
    "let notContact = " + JSON.stringify(notContact) + ";" +
    ["phoneWidOf", "contactUsername", "contactOf", "personName", "contactName", "widOf", "nameInChat", "mentionedName",
        "knownByNumber", "mentionLabels", "withMentionNames", "mentionedPeople", "senderName", "replaceMentions",
    ].concat("editText").map(take).join("\n") +
    "; return { contactName, withMentionNames, mentionedPeople, senderName, editText };";
const f = new Function("req", "collections", "messages", code)(req, collections, messages);
const out = {};
for (const [key, call] of Object.entries(ask)) {
    if (call.contactName) out[key] = f.contactName(call.contactName);
    if (call.mention) {
        const m = {
            id: { remote: "chat@g.us" },
            body: call.mention[0],
            // As ids or as plain text: quotes hold them as text.
            mentionedJidList: call.asText ? call.mention[1] : call.mention[1].map(wid),
            groupMentions: call.groups,
        };
        out[key] = f.withMentionNames(m, m.body);
        if (call.people) out[key] = f.mentionedPeople(m);
        if (call.edit) {
            messages.m = m;
            f.editText("m", call.edit);
            const [text, options] = edited.pop();
            out[key] = [text, (options.mentionedJidList || []).map(String)];
        }
    }
    if (call.sender) out[key] = f.senderName({ id: { fromMe: false }, author: call.sender[0] && wid(call.sender[0]), notifyName: call.sender[1] });
}
process.stdout.write(JSON.stringify(out));
"""

CONTACTS = {
    "111@c.us": {"name": "Mom", "pushname": "Siti"},
    "222@c.us": {"pushname": "Mom"},
    "333@c.us": {"verifiedName": "Bank BCA", "verifiedLevel": 2},
    "444@c.us": {"verifiedName": "Bank BCA", "verifiedLevel": 0},
    "900@lid": {"pushname": "Budi"},
    "62812@c.us": {"name": "Andi"},
    "901@lid": {},
    "50000@lid": {"pushname": "Rafli"},
    "120192817391212@lid": {"pushname": "Dewi"},
    "77001@lid": {"name": "Andi"},
}
PHONES = {"900@lid": "6281234567890@c.us", "901@lid": "62812@c.us"}


def names(ask: dict, showNumbers: bool = True, notContact: str = "") -> dict:
    result = subprocess.run(
        [
            NODE,
            "-e",
            NAMES_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps([CONTACTS, PHONES, ask, showNumbers, notContact]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


@pytest.mark.parametrize(
    ("wid", "name"),
    [
        # Saved contacts keep the name the user gave them.
        ("111@c.us", "Mom"),
        # Anyone else is their number, then "~" and the name they chose, as in WhatsApp.
        ("222@c.us", "+222 ~Mom"),
        ("900@lid", "+6281234567890 ~Budi"),
        # A name saved under the number counts for the newer id too.
        ("901@lid", "Andi"),
        # Only a business name WhatsApp has verified is shown as a name.
        ("333@c.us", "Bank BCA"),
        ("444@c.us", "+444 ~Bank BCA"),
        ("555@c.us", "+555"),
    ],
)
def test_names_people_choose_are_not_taken_for_saved_ones(wid, name):
    assert names({"x": {"contactName": wid}}) == {"x": name}


def test_group_senders_are_named_the_same_way():
    assert names(
        {
            "stranger": {"sender": ["777@c.us", "Bank"]},
            "saved": {"sender": ["111@c.us", "Ibu"]},
        }
    ) == {"stranger": "+777 ~Bank", "saved": "Mom"}


@pytest.mark.parametrize(
    ("wid", "name"),
    [
        # By default the "~" alone says someone is not a saved contact; the number stays out.
        ("222@c.us", "~Mom"),
        ("900@lid", "~Budi"),
        ("444@c.us", "~Bank BCA"),
        # Saved and verified names are the same either way.
        ("111@c.us", "Mom"),
        ("333@c.us", "Bank BCA"),
        # Someone with no name of their own is still their number.
        ("555@c.us", "+555"),
    ],
)
def test_phone_numbers_of_strangers_are_shown_only_when_asked(wid, name):
    assert names({"x": {"contactName": wid}}, showNumbers=False) == {"x": name}


@pytest.mark.parametrize(
    ("wid", "showNumbers", "name"),
    [
        # NVDA reads "~" only at its higher punctuation levels: words say it at every level.
        ("222@c.us", False, "~Mom (bukan kontak)"),
        ("222@c.us", True, "+222 ~Mom (bukan kontak)"),
        ("444@c.us", False, "~Bank BCA (bukan kontak)"),
        # Saved and verified names, and bare numbers, need no such words.
        ("111@c.us", False, "Mom"),
        ("333@c.us", False, "Bank BCA"),
        ("555@c.us", False, "+555"),
    ],
)
def test_strangers_names_say_they_are_not_contacts(wid, showNumbers, name):
    assert names({"x": {"contactName": wid}}, showNumbers=showNumbers, notContact="bukan kontak") == {
        "x": name
    }


CHOICES_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (name) => {
    const start = source.indexOf("\tfunction " + name + "(");
    return source.slice(start, source.indexOf("\n\t}\n", start) + 4);
};
const wid = (text) => {
    const [user, server] = text.split("@");
    return { user, server, toString: () => text };
};
const [contacts, phones, me] = JSON.parse(process.argv[2]);
const model = (id) => Object.assign({ id: wid(id) }, contacts[id]);
const Contact = {
    get: (id) => (contacts[String(id)] ? model(String(id)) : undefined),
    getModelsArray: () => Object.keys(contacts).map(model),
};
const req = (module) => ({
    WAWebApiContact: { getPhoneNumber: (id) => (phones[String(id)] ? wid(phones[String(id)]) : null) },
    WAWebUserPrefsMeUser: { getMaybeMeLidUser: () => wid(me[0]), getMaybeMePnUser: () => wid(me[1]) },
})[module];
const collections = () => ({ Contact });
const code = "const VERIFIED_HIGH = 2; let showNumbers = true; let notContact = '';" +
    ["myIdSet", "phoneWidOf", "personName", "contactChoices"].map(take).join("\n") +
    "; return contactChoices;";
process.stdout.write(JSON.stringify(new Function("req", "collections", code)(req, collections)()));
"""


def test_contact_choices_include_contacts_kept_under_newer_ids_once():
    contacts = {
        "111@c.us": {"name": "Mom"},
        # Kept only under the newer id: listed, with the number WhatsApp has for it.
        "900@lid": {"name": "Zaki"},
        # Kept under both, either way round: listed once, under the number.
        "901@lid": {"name": "Andi"},
        "62812@c.us": {"name": "Andi"},
        "62813@c.us": {"name": "Budi"},
        "904@lid": {"name": "Budi"},
        # WhatsApp does not show the number: listed under the newer id, with no number.
        "902@lid": {"name": "Citra"},
        # Not saved, the user, bots and groups are left out.
        "222@c.us": {"pushname": "Mom"},
        "999@c.us": {"name": "Me", "isMe": True},
        "903@lid": {"name": "Me again"},
        "555@c.us": {"name": "Meta AI", "isBot": True},
        "123-456@g.us": {"name": "Family"},
    }
    phones = {"900@lid": "6281234567890@c.us", "901@lid": "62812@c.us", "904@lid": "62813@c.us"}
    result = subprocess.run(
        [
            NODE,
            "-e",
            CHOICES_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps([contacts, phones, ["903@lid", "999@c.us"]]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == [
        {"id": "62812@c.us", "number": "62812", "title": "Andi"},
        {"id": "62813@c.us", "number": "62813", "title": "Budi"},
        {"id": "902@lid", "number": "", "title": "Citra"},
        {"id": "111@c.us", "number": "111", "title": "Mom"},
        {"id": "900@lid", "number": "6281234567890", "title": "Zaki"},
    ]


FORWARD_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (name) => {
    let start = source.indexOf("\tfunction " + name + "(");
    if (start < 0) start = source.indexOf("\tasync function " + name + "(");
    return source.slice(start, source.indexOf("\n\t}\n", start) + 4);
};
const [messages, ids, chatIds] = JSON.parse(process.argv[2]);
const sent = [];
const modules = {
    // WhatsApp's own check, as its message menu asks it; one that fails says no.
    WAWebMsgActionCapability: new Proxy({}, {
        get: (target, name) => (m) => {
            if (m.broken) throw new Error("broken");
            return name === "canForwardMsg" ? !!m.forwardable : false;
        },
    }),
    WAWebForwardMessageFlowLoadable: { requireBundle: async () => {} },
    WAWebForwardMessagesToChat: {
        forwardMessagesToChats: async ({ msgs, chats }) => sent.push({ msgs: msgs.map((m) => m.key), chats }),
    },
};
const req = (name) => modules[name];
const getMsg = (id) => Object.assign({ key: id, id: { fromMe: !!messages[id].fromMe } }, messages[id]);
const getChat = (id) => id;
const reactionsOf = () => [];
const code = ["chatToSendTo", "messageActions", "messagesActions", "forward"].map(take).join("\n") +
    "; return { messagesActions, forward };";
const bridge = new Function("req", "getMsg", "getChat", "reactionsOf", "withMentionNames", code)(
    req, getMsg, getChat, reactionsOf, (m, text) => text);
(async () => {
    const actions = bridge.messagesActions(ids);
    let result;
    try {
        result = await bridge.forward(ids, chatIds);
    } catch (e) {
        result = e.message;
    }
    process.stdout.write(JSON.stringify({ forwardable: actions.forwardable, result, sent }));
})();
"""

FORWARD_MESSAGES = {
    "mine": {"type": "chat", "fromMe": True, "forwardable": True},
    "theirs": {"type": "image", "forwardable": True},
    "call": {"type": "call_log"},
    "deleted": {"type": "revoked"},
    "broken": {"type": "chat", "broken": True},
}


def forward(ids: list[str]) -> dict:
    result = subprocess.run(
        [
            NODE,
            "-e",
            FORWARD_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps([FORWARD_MESSAGES, ids, ["chat@c.us"]]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_the_users_own_messages_and_others_are_forwarded_as_whatsapp_allows():
    result = forward(["mine", "call", "theirs", "deleted", "broken"])
    assert result["forwardable"] == ["mine", "theirs"]
    assert result["result"] == {"forwarded": 2, "skipped": 3}
    assert result["sent"] == [{"msgs": ["mine", "theirs"], "chats": ["chat@c.us"]}]


def test_messages_that_cannot_be_forwarded_are_refused():
    result = forward(["call", "deleted"])
    assert result["forwardable"] == []
    assert result["result"] == "cannotForward"
    assert result["sent"] == []


@pytest.mark.parametrize(
    ("text", "sent"),
    [
        ("halo @62812", "halo @Andi"),
        ("@62812, ok", "@Andi, ok"),
        # A longer number that starts with the same digits is someone else.
        ("@6281234567 dan @62812", "@6281234567 dan @Andi"),
    ],
)
def test_mentions_replace_whole_numbers_only(text, sent):
    assert names({"x": {"mention": [text, ["62812@c.us"]]}}) == {"x": sent}


MENTIONED = [
    # By the hidden id, which is no phone number.
    ("halo @120192817391212", ["120192817391212@lid"], "halo @~Dewi"),
    # Listed by one id and written with the other.
    ("halo @62812", ["901@lid"], "halo @Andi"),
    # Quotes and replies come without the list; someone WhatsApp knows is named all the same.
    ("kutipan @120192817391212", [], "kutipan @~Dewi"),
    # No contact, but they wrote in this chat.
    ("halo @90300", ["90300@lid"], "halo @~Rina"),
    # Nobody WhatsApp can name: words rather than an id that means nothing.
    ("halo @120192817391999", ["120192817391999@lid"], "halo @unknown person"),
    # The user is not "~" to themselves.
    ("halo @50000", ["50000@lid"], "halo @Rafli"),
    # Groups, with and without the server after the number.
    ("lihat @120363001@g.us.", [], "lihat @Keluarga."),
    ("lihat @120363001", [], "lihat @Keluarga"),
    # Two people with the same name stay apart.
    ("@62812 dan @77001", ["62812@c.us", "77001@lid"], "@Andi dan @Andi 2"),
    # Not mentions: an address, and a number nobody has.
    ("a@120192817391212 @99999999", [], "a@120192817391212 @99999999"),
]


# One run of Node for them all: starting it is what takes the time.
@pytest.mark.parametrize("asText", [False, True])
def test_mentions_are_shown_with_names(asText):
    ask = {text: {"mention": [text, listed], "asText": asText} for text, listed, _shown in MENTIONED}
    assert names(ask, showNumbers=False) == {text: shown for text, _listed, shown in MENTIONED}


def test_a_group_mentioned_is_named_as_the_message_names_it():
    ask = {
        "mention": ["@120363999@g.us", []],
        "groups": [{"groupJid": "120363999@g.us", "groupSubject": "RT 05"}],
    }
    assert names({"x": ask}) == {"x": "@RT 05"}


def test_the_people_mentioned_are_listed_without_the_user():
    ask = {"mention": ["", ["50000@lid", "62812@c.us", "62812@c.us"]], "people": True}
    assert names({"x": ask}) == {"x": [{"id": "62812@c.us", "name": "Andi"}]}


def test_editing_a_message_keeps_its_mentions():
    edits = {
        "hai @Andi dan @Andi 2!": ["hai @62812 dan @77001!", ["62812@c.us", "77001@lid"]],
        # Someone taken out of the text is not mentioned any more.
        "hai @Andi 2": ["hai @77001", ["77001@lid"]],
        "hai semua": ["hai semua", []],
    }
    mention = ["@62812 dan @77001", ["62812@c.us", "77001@lid"]]
    assert names({text: {"mention": mention, "edit": text} for text in edits}) == edits


RECORDING_HELPER = r"""
const fs = require("fs");
// Git on Windows may check the file out with CRLF line ends; the functions are found by their line ends.
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\tconst OPUS_RATES");
const end = source.indexOf("\tasync function sendRecording");
const log = [];
let track = null;
// A microphone that gives one 20 ms frame, then nothing until it is stopped.
const navigator = { mediaDevices: { getUserMedia: async () => {
    let wake = null;
    track = { label: "Test microphone", stopped: false, stop() {
        this.stopped = true;
        if (wake) wake();
    } };
    track.ended = new Promise((resolve) => { wake = resolve; });
    return { getAudioTracks: () => [track], getTracks: () => [track] };
} } };
class MediaStreamTrackProcessor {
    constructor({ track }) {
        let sent = false;
        this.readable = { getReader: () => ({ read: async () => {
            if (!sent) {
                sent = true;
                return { done: false, value: {
                    numberOfChannels: 1, sampleRate: 48000, numberOfFrames: 960,
                    copyTo() {}, close() {},
                } };
            }
            await track.ended;
            return { done: true };
        } }) };
    }
}
class AudioEncoder {
    constructor({ output }) { this.output = output; this.state = "unconfigured"; }
    configure() { this.state = "configured"; }
    encode() {
        this.output({ byteLength: 3, duration: 20000, copyTo(data) { data.set([1, 2, 3]); } }, null);
    }
    async flush() {}
    close() { this.state = "closed"; }
}
const timers = [];
const setTimeout = (callback, ms) => { timers.push({ callback, ms, cleared: false }); return timers.length - 1; };
const clearTimeout = (id) => { if (timers[id]) timers[id].cleared = true; };
const emit = (event) => log.push(event.type);
const code = "let ownMicrophoneRequest = false;" + source.slice(start, end) +
    "; return { startRecording, stopRecording, cancelRecording, isRecording: () => !!recording };";
const r = new Function("navigator", "MediaStreamTrackProcessor", "AudioEncoder", "setTimeout", "clearTimeout", "emit", code)(
    navigator, MediaStreamTrackProcessor, AudioEncoder, setTimeout, clearTimeout, emit);
const [mode] = JSON.parse(process.argv[2]);

(async () => {
    const out = {};
    await r.startRecording({});
    await new Promise((resolve) => globalThis.setTimeout(resolve, 10));
    out.limitMinutes = timers[0].ms / 60000;
    if (mode === "limit") {
        timers[0].callback();
        out.recordingAfterLimit = r.isRecording();
        out.microphoneOpen = !track.stopped;
        out.events = log;
        const result = await r.stopRecording();
        out.stopped = { duration: result.duration, channels: result.channels };
        out.again = await r.stopRecording().then(() => "ok", (e) => e.message);
    } else {
        await r.cancelRecording();
        out.microphoneOpen = !track.stopped;
        out.timerCleared = timers[0].cleared;
        out.stop = await r.stopRecording().then(() => "ok", (e) => e.message);
    }
    process.stdout.write(JSON.stringify(out));
})();
"""


def recording(mode: str) -> dict:
    result = subprocess.run(
        [NODE, "-e", RECORDING_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_recording_stops_by_itself_at_its_limit():
    # As if the user had stopped it: the microphone closes, and stopping it later gives the voice note.
    assert recording("limit") == {
        "limitMinutes": 30,
        "recordingAfterLimit": False,
        "microphoneOpen": False,
        "events": ["recordingLimit"],
        "stopped": {"duration": 0.02, "channels": 1},
        "again": "notRecording",
    }


def test_cancelled_recording_forgets_its_limit():
    assert recording("cancel") == {
        "limitMinutes": 30,
        "microphoneOpen": False,
        "timerCleared": True,
        "stop": "notRecording",
    }


CALL_AUDIO_HELPER = r"""
const fs = require("fs");
// Git on Windows may check the file out with CRLF line ends; the functions are found by their line ends.
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\tfunction forgetClosedCallAudio(");
const body = source.slice(start, source.indexOf("\n\t}\n", start) + 4);
class MediaStream {
    constructor(active) { this.active = active; }
}
const callLoudness = {
    gains: new Set([{ name: "open", context: { state: "running" } }, { name: "ended", context: { state: "closed" } }]),
    media: new Set([
        { name: "playing", srcObject: new MediaStream(true) },
        { name: "finished", srcObject: new MediaStream(false) },
        { name: "emptied", srcObject: null },
    ]),
};
new Function("callLoudness", "MediaStream", body + "; forgetClosedCallAudio();")(callLoudness, MediaStream);
process.stdout.write(JSON.stringify({
    gains: [...callLoudness.gains].map((g) => g.name),
    media: [...callLoudness.media].map((m) => m.name),
}));
"""


def test_audio_of_ended_calls_is_forgotten():
    result = subprocess.run(
        [NODE, "-e", CALL_AUDIO_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == {"gains": ["open"], "media": ["playing"]}


AI_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (name) => {
    const start = source.indexOf("\tfunction " + name + "(");
    const end = source.indexOf("\n\t}\n", start) + 4;
    return source.slice(start, end);
};
const f = new Function(take("isAiAnswer") + take("isAiWriting") + "; return { isAiAnswer, isAiWriting };")();
const messages = JSON.parse(process.argv[2]);
process.stdout.write(JSON.stringify(messages.map((m) => [f.isAiAnswer(m), f.isAiWriting(m)])));
"""


def test_meta_ai_answers_are_said_once_written():
    messages = [
        {"type": "chat", "body": "hi"},
        {"type": "rich_response", "botResponseId": "x", "botEditType": "first"},
        {"type": "rich_response", "botResponseId": "x", "botEditType": "inner"},
        {"type": "rich_response", "botResponseId": "x", "botEditType": "last"},
        # An answer from before, loaded with the chat.
        {"type": "rich_response", "botResponseId": "y"},
    ]
    result = subprocess.run(
        [NODE, "-e", AI_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps(messages)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == [
        [False, False],
        [True, True],
        [True, True],
        [True, False],
        [True, False],
    ]


AUTH_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (name) => {
    const start = source.indexOf("\tfunction " + name + "(");
    const end = source.indexOf("\n\t}\n", start) + 4;
    return source.slice(start, end);
};
const [path, modules] = JSON.parse(process.argv[2]);
const location = { pathname: path };
const req = (name) => modules[name];
const ready = () => false;
let noted = null;
const localStorage = { getItem: (key) => (key === "WALid" ? noted : null) };
const f = new Function("location", "req", "ready", "localStorage",
    take("linkingApi") + take("hasAccount") + take("authState") + "; return authState;")(location, req, ready, localStorage);
const first = f();
noted = "x";
process.stdout.write(JSON.stringify([first, f().account]));
"""


@pytest.mark.parametrize(
    ("path", "modules", "needsLink"),
    [
        # WhatsApp's new login page: waiting to be linked once its linking code has loaded.
        ("/login/", {"WAWebAltDeviceLinkingApi": {}}, True),
        ("/login/", {}, False),
        # The usual page, before it is linked.
        ("/", {"WAWebSocketModel": {"Socket": {"state": "UNPAIRED"}}}, True),
        # Still loading.
        ("/", {}, False),
    ],
)
def test_waiting_to_be_linked_is_recognised_on_both_login_pages(path, modules, needsLink):
    result = subprocess.run(
        [NODE, "-e", AUTH_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([path, modules])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    state, accountOnceNoted = json.loads(result.stdout)
    assert state["needsLink"] is needsLink
    assert state["account"] is False and accountOnceNoted is True


CHANNELS_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (name) => {
    const start = source.indexOf("\tfunction " + name + "(");
    const end = source.indexOf("\n\t}\n", start) + 4;
    return source.slice(start, end);
};
const f = new Function(take("recordChannels") + take("copyChannels") + "; return { recordChannels, copyChannels };")();
class AudioData { constructor(init) { Object.assign(this, init); } }
globalThis.AudioData = AudioData;
// A stereo frame: the voice only on the right.
const frame = {
    numberOfFrames: 2, numberOfChannels: 2, sampleRate: 48000, timestamp: 0,
    copyTo(plane, { planeIndex }) { plane.set(planeIndex === 0 ? [0, 0] : [0.5, 1]); },
};
process.stdout.write(JSON.stringify({
    unchecked: f.recordChannels(false, 2),
    checked: f.recordChannels(true, 2),
    checkedMonoMicrophone: f.recordChannels(true, 1),
    mono: Array.from(f.copyChannels(frame, 1).data),
}));
"""


def test_voice_notes_are_mono_when_stereo_is_unchecked():
    result = subprocess.run(
        [NODE, "-e", CHANNELS_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == {
        "unchecked": 1,
        "checked": 2,
        "checkedMonoMicrophone": 1,
        # Both sides mixed: a voice on one side is kept, at half level.
        "mono": [0.25, 0.5],
    }


PINNED_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (head) => {
    const start = source.indexOf("\t" + head + "(");
    const end = source.indexOf("\n\t}\n", start) + 4;
    return source.slice(start, end);
};
// One pin's message is loaded; the other, older one is only in WhatsApp's storage.
const loaded = { id: "new", t: 200 };
const stored = { id: "old", t: 100 };
const pins = [
    { chatId: "chat", parentMsgKey: "new" },
    { chatId: "chat", parentMsgKey: "old" },
    { chatId: "other", parentMsgKey: "elsewhere" },
];
const req = () => ({ PinInChatCollection: { getModelsArray: () => pins }, isPinValid: () => true });
const collections = () => ({
    Msg: {
        get: (key) => (key === "new" ? loaded : undefined),
        getMessagesById: async (keys) => ({ messages: keys.includes("old") ? [stored] : [] }),
    },
});
const messageInfo = (m) => m.id;
const pinnedMessages = new Function(
    "req", "collections", "messageInfo",
    take("function pinnedOf") + take("async function pinnedMessages") + "; return pinnedMessages;"
)(req, collections, messageInfo);
pinnedMessages("chat").then((ids) => process.stdout.write(JSON.stringify(ids)));
"""


def test_pinned_messages_include_ones_not_loaded_yet():
    result = subprocess.run(
        [NODE, "-e", PINNED_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    # The older pin is read from storage instead of being left out; oldest first, as WhatsApp lists them.
    assert json.loads(result.stdout) == ["old", "new"]


TIMELINE_HELPER = r"""
const fs = require("fs");
const admin = process.argv[2] === "true";
const remote = { _serialized: "test@g.us", server: "g.us", toString: () => "test@g.us" };
const record = (id, type, t, details = {}) => ({
    id: { _serialized: id, remote, fromMe: false },
    type, t, body: type === "chat" ? id : "", ...details,
});
const departure = record("left", "gp2", 25, {
    subtype: "leave", isNotification: true, author: "1001@c.us", isNewMsg: true,
});
const kicked = record("kicked", "gp2", 26, {
    subtype: "remove", isNotification: true, author: "admin@c.us", isNewMsg: true,
});
// A sync appends older call records in storage after the last chat message.
const history = [record("older", "chat", 10), record("latest", "chat", 30), departure,
    kicked, record("call", "call_log", 5)];
const chat = {
    id: remote, name: "Test group", archive: false, t: 30,
    msgs: { get length() { return history.length; }, getModelsArray: () => history },
    groupMetadata: { participants: { iAmAdmin: () => admin } },
};
const listeners = new Map();
const collections = {
    Chat: { get: () => chat, getModelsArray: () => [chat] },
    Msg: { on: (name, callback) => listeners.set(name, callback) },
    Contact: { get: () => ({ name: "Member", id: { user: "123" } }) },
};
const events = [];
globalThis.window = {
    require(name) {
        if (name === "WAWebCollections") return collections;
        if (name === "WAWebWidFactory") return {
            createWid: (wid) => {
                const [user, server] = wid.split("@");
                return { user, server, toString: () => wid };
            },
        };
        throw new Error("Unavailable module: " + name);
    },
    __waAccessEvent: (event) => events.push(JSON.parse(event)),
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;

(async () => {
    const newest = await bridge.messages("test@g.us", 2);
    const earlier = await bridge.loadEarlier("test@g.us", newest[0].id);
    bridge.install();
    try {
        listeners.get("add")(departure);
        listeners.get("add")(kicked);
        // Whatever else WhatsApp writes there for itself is not shown as a message.
        for (const type of ["notification", "pinned_message", "broadcast_notification"]) {
            listeners.get("add")(record(type, type, 27, { isNewMsg: true }));
        }
        process.stdout.write(JSON.stringify({
            newest: newest.map((m) => m.id),
            earlier: earlier.map((m) => m.id),
            preview: bridge.chats()[0].last.id,
            original: history.map((m) => m.id._serialized),
            notices: events.filter((e) => e.type === "message").map((e) => e.message),
        }));
    } finally {
        bridge.unhook();
    }
})();
"""


@pytest.mark.parametrize("admin", [True, False])
def test_synced_call_logs_and_admin_departures_in_the_conversation(admin):
    result = subprocess.run(
        [NODE, "-e", TIMELINE_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps(admin)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    data = json.loads(result.stdout)
    # Someone taken out is in WhatsApp's messages for everyone; that line is not one of the 2 asked for.
    assert data["newest"] == (["left", "kicked", "latest"] if admin else ["older", "kicked", "latest"])
    assert data["earlier"] == (["call", "older"] if admin else ["call"])
    assert data["preview"] == "latest"
    assert data["original"] == ["older", "latest", "left", "kicked", "call"]
    kinds = [notice["type"] for notice in data["notices"]]
    assert kinds == (["group_departure", "group_notice"] if admin else ["group_notice"])
    assert all(notice["sender"] == "Member" for notice in data["notices"])


GROUP_NOTICES_HELPER = r"""
const fs = require("fs");
const wid = (value) => ({ user: value.split("@")[0], server: value.split("@")[1], toString: () => value, _serialized: value });
const remote = wid("test@g.us");
const names = { "1@c.us": "Budi", "2@c.us": "Sari" };
const now = Math.floor(Date.now() / 1000);
let list = [];
const notice = (id, subtype, details = {}) => ({
    id: { _serialized: id, remote, fromMe: false }, type: "gp2", isNotification: true, t: now, subtype,
    author: wid("me@c.us"), recipients: [], ...details,
});
const chat = {
    id: remote, name: "Test group", msgs: { get length() { return list.length; }, getModelsArray: () => list },
    groupMetadata: { participants: { iAmAdmin: () => true } },
};
const listeners = new Map();
// As WhatsApp's own text: what is not plain text in it is a piece of the page, which String() drops.
const phrase = (...parts) => ({ getContents: () => parts, toString: () => parts.filter((p) => typeof p === "string").join("") });
const words = {
    modify: phrase(phrase({ props: { contactId: wid("1@c.us") } }), " changed their phone number"),
    delete: phrase("This group was ended"),
};
const modules = {
    WAWebCollections: {
        Chat: { get: () => chat, getModelsArray: () => [chat] },
        Msg: { on: (name, callback) => listeners.set(name, callback) },
        Contact: { get: (id) => ({ name: names[String(id)], id }) },
    },
    WAWebWidFactory: { createWid: wid },
    WAWebUserPrefsMeUser: { getMaybeMePnUser: () => wid("me@c.us") },
    WAWebFormatMsgText: ({ msg }) => words[msg.subtype] || "",
    "WAWebViewMode.flow": { ViewModeType: { VISIBLE: "VISIBLE" }, ViewModeSurface: { CHAT: "CHAT" } },
    // WhatsApp shows more than those it marks VISIBLE.
    WAWebViewModeUtils: {
        isViewModeVisibleInSurface: (surface, mode) => surface === "CHAT" && ["VISIBLE", "GROUP_MEMBER_UPDATES"].includes(mode),
    },
};
const events = [];
globalThis.window = {
    require(name) {
        if (!modules[name]) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
    __waAccessEvent: (event) => events.push(JSON.parse(event)),
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
(async () => {
    list = [
        notice("add", "add", { recipients: [wid("1@c.us"), wid("2@c.us")] }),
        notice("me", "add", { author: wid("1@c.us"), recipients: [wid("me@c.us")] }),
        notice("joined", "add", { author: wid("2@c.us"), recipients: [wid("2@c.us")] }),
        notice("subject", "subject", { body: "Keluarga" }),
        notice("description", "description", { body: "the new description" }),
        notice("announce", "announce", { body: "on", templateParams: ["on"] }),
        notice("ephemeral", "ephemeral", { author: wid("1@c.us"), templateParams: ["604800"] }),
        notice("number", "modify"),
        notice("ended", "delete"),
        // Without words for it, or kept for WhatsApp itself, there is no line.
        notice("unknown", "something_new"),
        notice("internal", "add", { viewMode: "HIDDEN", recipients: [wid("1@c.us")] }),
        notice("member update", "invite", { viewMode: "GROUP_MEMBER_UPDATES", recipients: [wid("1@c.us")] }),
        notice("community", "linked_group_join", { recipients: [wid("2@c.us")] }),
        notice("request", "membership_approval_request", { author: wid("1@c.us") }),
        notice("request for", "created_membership_requests", { author: wid("1@c.us"), templateParams: ["1@c.us", "2@c.us"] }),
        notice("withdrawn", "revoked_membership_requests", { author: wid("2@c.us") }),
        notice("both", "remove", { author: wid("1@c.us"), recipients: [wid("me@c.us"), wid("2@c.us")] }),
    ];
    const shown = await bridge.messages("test@g.us", 50);
    // However many notices there are, the messages asked for are reached.
    const text = (id) => ({ id: { _serialized: id, remote, fromMe: false }, type: "chat", body: id, t: now });
    list = [text("a"), text("b"), ...Array.from({ length: 30 }, (_, i) => notice("n" + i, "description")), text("c")];
    const reached = (await bridge.messages("test@g.us", 2)).map((m) => m.id);
    bridge.install();
    listeners.get("add")(notice("changed now", "description"));
    listeners.get("add")(notice("left", "leave", { recipients: [wid("1@c.us")] }));
    listeners.get("add")(notice("from history", "description", { t: now - 86400 }));
    bridge.unhook();
    process.stdout.write(JSON.stringify({ shown, reached, live: events.filter((e) => e.type === "message").map((e) => e.message.id) }));
})();
"""


def test_changes_to_a_group_are_in_its_messages():
    result = subprocess.run(
        [NODE, "-e", GROUP_NOTICES_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    data = json.loads(result.stdout)
    assert {m["type"] for m in data["shown"]} == {"group_notice"}
    assert [messageText.content(m) for m in data["shown"]] == [
        "You added Budi, Sari",
        "Budi added you",
        "Sari joined the group",
        'You changed the group name to "Keluarga"',
        "You changed the group description",
        "You changed a group setting: only admins can send messages",
        "Budi changed a group setting: disappearing messages, 7 days",
        "Budi changed their phone number",
        "This group was ended",
        "Budi joined the group",
        "Sari joined the group",
        "Budi asked to join the group",
        "Budi asked to add Sari",
        "Sari withdrew or declined a request to join",
        "Budi removed you, Sari",
    ]
    assert data["reached"] == ["b", *(f"n{i}" for i in range(30)), "c"]
    # Changed by the user just now, which WhatsApp does not call new; not one loaded from long ago.
    assert data["live"] == ["changed now", "left"]


def test_every_notice_the_page_leaves_to_the_add_on_has_words():
    source = (PACKAGE_DIR / "pageBridge.js").read_text(encoding="utf-8")
    listed = source.split("const WORDED_NOTICES = new Set([")[1].split("]")[0]
    kinds = json.loads("[" + listed.strip().rstrip(",") + "]")
    assert len(kinds) == 28
    for kind in kinds:
        for who in ({"byMe": True}, {"sender": "Budi"}, {}):
            notice = {"type": "group_notice", "notice": kind, "people": ["Sari"], "value": "on", **who}
            assert messageText.content(notice) != "The group was changed", kind


CHAT_STATUS_HELPER = r"""
const fs = require("fs");
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, _serialized: value, toString: () => value };
};
const now = 2e9;
let time = now;
Date.now = () => time * 1000;
const oneDay = 86400;
const item = (key, t, fields = {}) => ({
    id: { _serialized: key, toString: () => key },
    t, type: "chat", body: key, ...fields,
});
const author = (id, items, fields = {}) => ({
    id: wid(id), msgs: { length: items.length, getModelsArray: () => items }, ...fields,
});
const people = [
    author("101@lid", [
        item("new", now - 10),
        item("seen", now - oneDay + 5),
        item("expired", now - oneDay),
        item("revoked", now - 1, { type: "revoked" }),
        item("notice", now - 1, { isNotification: true }),
    ], { readKeys: { seen: true }, unreadCount: 1 }),
    author("202@c.us", [item("seen-on-phone", now - 20)], { unreadCount: 0 }),
    author("999@c.us", [item("own", now - 1)]),
    author("303@c.us", [item("expired-only", now - oneDay - 1)]),
];
const chats = [
    { id: wid("1010@c.us"), name: "Same display name" },
    { id: wid("2020@lid"), name: "Archived person", archive: true },
    { id: wid("888@c.us"), name: "Same display name" },
    { id: wid("999@c.us"), name: "My own chat" },
    { id: wid("303@c.us"), name: "Expired statuses" },
];
const listeners = new Map();
const events = [];
const C = {
    Chat: { getModelsArray: () => chats, on() {} },
    Contact: { get: () => null },
    Msg: { on() {} },
    Status: {
        getModelsArray: () => people,
        on: (name, callback) => listeners.set(name, callback),
    },
};
globalThis.window = {
    require(name) {
        if (name === "WAWebCollections") return C;
        if (name === "WAWebUserPrefsMeUser") return { getMaybeMePnUser: () => wid("999@c.us") };
        if (name === "WAWebApiContact") return {
            getPhoneNumber: (id) => id.user === "101" ? wid("1010@c.us") : null,
            getCurrentLid: (id) => id.user === "202" ? wid("2020@lid") : null,
        };
        throw new Error("Unavailable module: " + name);
    },
    __waAccessEvent: (event) => events.push(JSON.parse(event).type),
};
const timers = new Map();
globalThis.setTimeout = (callback, delay) => {
    const id = Symbol();
    timers.set(id, { callback, delay });
    return id;
};
globalThis.clearTimeout = (id) => timers.delete(id);
function runTimer(delay) {
    const [id, timer] = [...timers].find(([, t]) => t.delay === delay);
    timers.delete(id);
    timer.callback();
}

eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
bridge.install();
const chatSummaries = (options) => bridge.chats(options).map((c) => [c.id, c.status || null]);
const main = chatSummaries();
const archived = chatSummaries({ archived: true });
const chosen = bridge.statuses("101@lid").map((person) => ({
    id: person.id, unread: person.unread, items: person.items.map((m) => [m.id, m.viewed]),
}));
time += 5;
runTimer(5000);
runTimer(700);
const afterExpiry = chatSummaries();
listeners.get("change:unreadCount")();
runTimer(700);
const expired = bridge.statuses("303@c.us");
bridge.unhook();
process.stdout.write(JSON.stringify({ main, archived, chosen, afterExpiry, expired, events }));
"""


def test_chat_statuses_are_active_matched_by_identity_and_open_only_the_chosen_poster():
    result = subprocess.run(
        [NODE, "-e", CHAT_STATUS_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    report = json.loads(result.stdout)
    assert dict(report["main"]) == {
        "1010@c.us": {"id": "101@lid", "count": 2, "unseen": 1, "seen": False},
        "888@c.us": None,
        "999@c.us": None,
        "303@c.us": None,
    }
    assert report["archived"] == [["2020@lid", {"id": "202@c.us", "count": 1, "unseen": 0, "seen": True}]]
    assert report["chosen"] == [{"id": "101@lid", "unread": 1, "items": [["seen", True], ["new", False]]}]
    assert dict(report["afterExpiry"])["1010@c.us"]["count"] == 1
    assert report["expired"] == []
    assert report["events"] == ["chatsChanged", "chatsChanged"]


MEMBER_ABOUT_HELPER = r"""
const fs = require("fs");
const [mode, personId, cacheCase] = JSON.parse(process.argv[2]);
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, toString: () => value };
};
const id = wid(personId);
const calls = [];
let now = 2000000000000;
Date.now = () => now;
const others = cacheCase ? Array.from({ length: 200 }, (_, index) => ({ id: wid(index + "@lid") })) : [];
let aboutLoaded = mode !== "lazy";
const group = {
    id: wid("group@g.us"),
    name: "Test group",
    groupMetadata: { participants: { getModelsArray: () => [{ id, isAdmin: true }, ...others] } },
};
globalThis.window = {
    require(name) {
        if (name === "WAWebCollections") return {
            Chat: { get: () => group },
            Contact: { get: (id) => ({ id, name: "Member" }) },
        };
        if (name === "WAWebUserPrefsMeUser") return {};
        if (name === "WAWebWidFactory") return { createWid: wid };
        if (name === "JSResourceForInteraction") return (bundle) => ({
            load: async () => {
                if (mode === "lazy" && bundle === "WAWebProfileDrawer.react") {
                    calls.push(["load-profile"]);
                    aboutLoaded = true;
                }
            },
        });
        if (name === "WAWebContactTextStatusBridge" && aboutLoaded
            && ["modern", "lazy", "denied", "failed", "empty-modern"].includes(mode)) {
            const about = {
                getTextStatus: async (wid) => {
                    calls.push(["text-status", String(wid)]);
                    if (mode === "denied") return { error: { statusCode: 401 } };
                    if (mode === "failed") return { error: { statusCode: 500 } };
                    if (mode === "empty-modern") return { text: null };
                    if (cacheCase === "expires-early") return {
                        text: "New About text", lastUpdateTime: now / 1000, ephemeralDurationSeconds: 2,
                    };
                    return { text: "  New About text  " };
                },
            };
            return mode === "lazy" ? { default: about } : about;
        }
        if (name === "WAWebTextStatusCollection" && mode === "collection") return {
            TextStatusCollection: {
                find: async (wid) => {
                    calls.push(["collection", String(wid)]);
                    return { status: "Cached WhatsApp About" };
                },
            },
        };
        if (name === "WAWebContactStatusBridge" && !["legacy", "unavailable"].includes(mode)) return {
            getStatus: async ({ token, wid }) => {
                calls.push(["current", token, String(wid)]);
                if (mode === "private") throw Object.assign(new Error("not-authorized"), { statusCode: 401 });
                return mode === "empty" ? {} : { status: "  My About  " };
            },
        };
        if (name === "WAWebStatusContactAction" && mode !== "unavailable") return {
            getStatus: async (wid) => {
                calls.push(["legacy", String(wid)]);
                return { attributes: { status: "Older WhatsApp About" } };
            },
        };
        throw new Error("Unavailable module: " + name);
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));

(async () => {
    const bridge = window.__waAccess;
    const info = await bridge.contactInfo("group@g.us");
    const callsBeforeSelection = calls.length;
    const about = await bridge.contactAbout(info.participants[0].id, !!cacheCase);
    const report = { members: info.participants, callsBeforeSelection, about, calls };
    if (cacheCase) {
        report.reopened = (await bridge.contactInfo("group@g.us")).participants.filter((member) => member.about);
        report.manage = bridge.participants("group@g.us", true).filter((member) => member.about);
        report.mentions = bridge.participants("group@g.us").some((member) => member.about);
        report.reused = await bridge.contactAbout(personId, true);
        now += cacheCase === "expires-early" ? 2000 : 30000;
        report.expired = (await bridge.contactInfo("group@g.us")).participants.some((member) => member.about);
    }
    process.stdout.write(JSON.stringify(report));
})();
"""


@pytest.mark.parametrize(
    ("mode", "person_id", "about", "expected_calls"),
    [
        ("modern", "1234@lid", "New About text", [["text-status", "1234@lid"]]),
        ("modern", "15555551234@c.us", "New About text", [["text-status", "15555551234@c.us"]]),
        ("lazy", "1234@lid", "New About text", [["load-profile"], ["text-status", "1234@lid"]]),
        ("denied", "1234@lid", "", [["text-status", "1234@lid"]]),
        ("failed", "1234@lid", None, [["text-status", "1234@lid"]]),
        ("empty-modern", "1234@lid", "", [["text-status", "1234@lid"]]),
        ("collection", "1234@lid", "Cached WhatsApp About", [["collection", "1234@lid"]]),
        ("current", "1234@lid", "My About", [["current", "", "1234@lid"]]),
        ("legacy", "1234@lid", "Older WhatsApp About", [["legacy", "1234@lid"]]),
        ("private", "1234@lid", "", [["current", "", "1234@lid"]]),
        ("empty", "1234@lid", "", [["current", "", "1234@lid"]]),
        ("unavailable", "1234@lid", None, []),
    ],
)
def test_member_about_is_loaded_by_id_only_after_a_member_is_selected(mode, person_id, about, expected_calls):
    result = subprocess.run(
        [NODE, "-e", MEMBER_ABOUT_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode, person_id])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    assert json.loads(result.stdout) == {
        "members": [
            {
                "id": person_id,
                "name": "Member",
                "admin": True,
                "isMe": False,
                **({"phone": "+15555551234"} if person_id == "15555551234@c.us" else {}),
            }
        ],
        "callsBeforeSelection": 0,
        "about": about,
        "calls": expected_calls,
    }


GROUP_MEMBER_CHAT_HELPER = r"""
const fs = require("fs");
const [memberId, mode, username] = JSON.parse(process.argv[2]);
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, toString: () => value };
};
const member = { id: wid(memberId) };
const other = { id: wid("999@lid") };
const contact = { id: member.id, name: "Member", pushname: "Display name", username };
const group = {
    id: wid("group@g.us"),
    groupMetadata: {
        participants: { getModelsArray: () => mode === "left" ? [other] : [other, member] },
    },
};
const finds = [];
globalThis.window = {
    require(name) {
        if (name === "WAWebCollections") return {
            Chat: { get: () => group },
            Contact: { get: (id) => String(id) === memberId ? contact : null },
        };
        if (name === "WAWebUserPrefsMeUser") return { getMaybeMeLidUser: () => mode === "self" ? member.id : null };
        if (name === "WAWebContactTextStatusBridge") return {
            getTextStatus: async (id) => {
                if (id !== member.id) throw new Error("Must read the selected member's About");
                return { text: "Visible About" };
            },
        };
        if (name === "WAWebFindCommonGroupsContactAction") return {
            findCommonGroups: async (c) => c === contact ? [{ id: group.id }] : [],
        };
        if (name === "WAWebFindChatAction") return {
            findOrCreateLatestChat: async (id) => {
                if (id !== member.id) throw new Error("Must use the chosen participant's original identity");
                finds.push(String(id));
                const chat = { id: mode === "wrong-chat-type" ? group.id : id, name: "Member" };
                return mode === "direct-result" ? chat : { chat };
            },
        };
        throw new Error("Unexpected module: " + name);
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));
(async () => {
    let result;
    try {
        const bridge = window.__waAccess;
        const groupId = String(group.id);
        if (mode === "profile") {
            const profile = await bridge.groupMemberInfo(groupId, memberId);
            const group = await bridge.contactInfo(groupId);
            const participant = group.participants.find((p) => p.id === memberId);
            const managed = bridge.participants(groupId, true).find((p) => p.id === memberId);
            result = { profile, participant, managed };
        } else {
            const chat = await bridge.chatWithGroupMember(groupId, memberId);
            result = chat.id;
        }
    } catch (e) {
        result = e.message;
    }
    process.stdout.write(JSON.stringify({ result, finds }));
})();
"""


@pytest.mark.parametrize(
    ("member_id", "mode", "opens", "looks_up"),
    [
        ("1234@lid", "wrapped-result", True, True),
        ("15555551234@c.us", "direct-result", True, True),
        ("1234@lid", "left", False, False),
        ("1234@lid", "self", False, False),
        ("1234@g.us", "invalid-id", False, False),
        ("1234@lid", "wrong-chat-type", False, True),
    ],
)
def test_private_chat_uses_the_selected_group_members_whatsapp_identity(member_id, mode, opens, looks_up):
    result = subprocess.run(
        [
            NODE,
            "-e",
            GROUP_MEMBER_CHAT_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps([member_id, mode]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    assert json.loads(result.stdout) == {
        "result": member_id if opens else "chatNotFound",
        "finds": [member_id] if looks_up else [],
    }


@pytest.mark.parametrize(
    ("username", "displayed"), [(None, None), ("other@lid", None), ("@member.name", "@member.name")]
)
def test_group_member_profile_and_menus_use_only_the_actual_username_without_opening_a_chat(
    username, displayed
):
    result = subprocess.run(
        [
            NODE,
            "-e",
            GROUP_MEMBER_CHAT_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps(["1234@lid", "profile", username]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    data = json.loads(result.stdout)
    assert data["finds"] == []
    profile = data["result"]["profile"]
    assert profile["title"] == "Member"
    assert profile["pushname"] == "Display name"
    assert profile["about"] == "Visible About"
    assert profile["commonGroups"] == [{"id": "group@g.us", "title": "group"}]
    assert profile["isMe"] is False
    # There is no chat with them yet, and looking at their profile makes none.
    assert profile["chat"] is None
    assert profile["phone"] == ""
    assert all(details.get("username") == displayed for details in data["result"].values())


@pytest.mark.parametrize("cache_case", ["ttl", "expires-early"])
def test_group_lists_reuse_only_recent_visible_about_without_more_network_queries(cache_case):
    result = subprocess.run(
        [
            NODE,
            "-e",
            MEMBER_ABOUT_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps(["modern", "1234@lid", cache_case]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    info = json.loads(result.stdout)
    assert len(info["members"]) == 201
    assert info["callsBeforeSelection"] == 0
    assert not any(member.get("about") for member in info["members"])
    assert [member["about"] for member in info["reopened"]] == ["New About text"]
    assert [member["about"] for member in info["manage"]] == ["New About text"]
    assert info["reused"] == "New About text"
    assert not info["mentions"]
    assert not info["expired"]
    assert info["calls"] == [["text-status", "1234@lid"]]


PROFILE_ABOUT_HELPER = r"""
const fs = require("fs");
const [mode, requested] = JSON.parse(process.argv[2]);
const me = { toString: () => "me@lid" };
let about = "My current text";
const writes = [];
globalThis.window = {
    require(name) {
        if (name === "WAWebUserPrefsMeUser") return { getMeUserOrThrow: () => me };
        if (name === "WAWebConnModel") return { Conn: { pushname: "My name" } };
        if (name === "WAWebContactTextStatusBridge" && mode !== "legacy") return {
            getTextStatus: async (id) => {
                if (id !== me) throw new Error("Expected the account owner's Wid");
                if (mode === "read-fails") return { error: { statusCode: 500 } };
                return { text: about, emoji: "!", ephemeralDurationSeconds: 7200 };
            },
            setTextStatus: async (text, emoji, duration) => {
                writes.push([text, emoji, duration]);
                if (mode === "save-fails") return { result: "FAILURE" };
                about = text;
                return { result: "SUCCESS" };
            },
        };
        if (name === "WAWebStatusContactAction" && mode === "legacy") return {
            getStatus: async () => ({ status: about }),
            setMyStatus: async (text) => { writes.push([text]); about = text; },
        };
        throw new Error("Unavailable module: " + name);
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));

(async () => {
    const before = await window.__waAccess.profile();
    let saved;
    try {
        saved = await window.__waAccess.setProfile("about", requested);
    } catch (e) {
        saved = e.message;
    }
    const after = await window.__waAccess.profile();
    process.stdout.write(JSON.stringify({ before, saved, after, writes }));
})();
"""


@pytest.mark.parametrize(
    ("mode", "requested", "saved", "after", "writes"),
    [
        ("modern", "New text", True, "New text", [["New text", "!", 7200]]),
        ("modern", "", True, "", [[None, None, None]]),
        ("legacy", "New text", True, "New text", [["New text"]]),
        ("legacy", "", False, "My current text", []),
        ("save-fails", "New text", "aboutSaveFailed", "My current text", [["New text", "!", 7200]]),
        ("read-fails", "New text", "aboutSaveFailed", None, []),
    ],
)
def test_own_profile_reads_about_and_saves_through_whatsapps_matching_action(
    mode, requested, saved, after, writes
):
    result = subprocess.run(
        [NODE, "-e", PROFILE_ABOUT_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode, requested])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    assert json.loads(result.stdout) == {
        "before": {"name": "My name", "about": None if mode == "read-fails" else "My current text"},
        "saved": saved,
        "after": {"name": "My name", "about": after},
        "writes": writes,
    }


STREAM_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\t// Whether the user is at the WhatsApp window");
const end = source.indexOf("\tfunction setOnline(on)");
const listeners = [];
const stream = {
    available: false,
    markAvailable() { this.available = true; },
    markUnavailable() { this.available = false; },
    set(value) { this.available = value; listeners.forEach((f) => f()); },
};
const req = (name) => ({ WAWebStreamModel: { Stream: stream } })[name];
const on = (target, event, handler) => listeners.push(handler);
const setStreamAvailable = new Function("req", "on", source.slice(start, end) + "; return setStreamAvailable;")(req, on);
const seen = [];
setStreamAvailable(true);
seen.push(stream.available);
// WhatsApp marks itself away after a while without input: back at once while the user is there.
stream.set(false);
seen.push(stream.available);
setStreamAvailable(true);
seen.push(listeners.length);
setStreamAvailable(false);
seen.push(stream.available);
stream.set(true);
stream.set(false);
seen.push(stream.available);
process.stdout.write(JSON.stringify(seen));
"""


def test_whatsapp_stays_available_while_the_user_is_at_the_window():
    """Read receipts and others' online state need it; it was away for good, so read messages stayed unread."""
    result = subprocess.run(
        [NODE, "-e", STREAM_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == [True, True, 1, False, False]


LOW_DATA_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\tconst AUTO_DOWNLOADS");
const end = source.indexOf("\t// Typing, forwarding, message info");
let saved = 0;
const prefs = {
    getAutoDownloadPhotos: () => true,
    getAutoDownloadAudio: () => true,
    getAutoDownloadVideos: () => false,
    setAutoDownloadPhotos: () => { saved++; },
};
let released = 0;
const modules = {
    WAWebUserPrefsGeneral: prefs,
    WAWebGetters: { clearAllGetterCaches: () => { released++; } },
    WAWebMemoryPressureCacheRegistry: { getMemoryPressureCaches: () => [{ release: () => { released++; } }] },
};
const req = (name) => { if (!modules[name]) throw new Error("gone"); return modules[name]; };
const [setLowData, releaseCaches] =
    new Function("req", source.slice(start, end) + "; return [setLowData, releaseCaches];")(req);
const read = () => [prefs.getAutoDownloadPhotos(), prefs.getAutoDownloadAudio(), prefs.getAutoDownloadVideos()];
const out = { before: read() };
setLowData(true);
setLowData(true);
out.on = read();
setLowData(false);
out.off = read();
out.added = "getAutoDownloadDocuments" in prefs;
out.saved = saved;
out.released = [releaseCaches(), released];
delete modules.WAWebGetters;
delete modules.WAWebUserPrefsGeneral;
out.gone = [setLowData(true), releaseCaches()];
process.stdout.write(JSON.stringify(out));
"""


def test_whatsapps_own_downloads_are_off_in_the_page_only():
    """The user's saved setting, which WhatsApp syncs, is neither changed nor lost."""
    result = subprocess.run(
        [NODE, "-e", LOW_DATA_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == {
        "before": [True, True, False],
        "on": [False, False, False],
        "off": [True, True, False],
        "added": False,
        "saved": 0,
        "released": [True, 2],
        # WhatsApp changed them: nothing breaks.
        "gone": [False, False],
    }


ACTIONS_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const take = (head) => {
    const start = source.indexOf("\t" + head + "(");
    const end = source.indexOf("\n\t}\n", start) + 4;
    return source.slice(start, end);
};
const [gating, pinned] = JSON.parse(process.argv[2]);
const calls = [];
const wid = { toString: () => "chat" };
const pins = Array.from({ length: pinned }, (_, i) => ({ chatId: "chat", parentMsgKey: "pin" + i }));
const loaded = new Set();
const modules = {
    "WAWebProtobufsE2E.pb": { Message$PinInChatMessage$Type: { PIN_FOR_ALL: "pin", UNPIN_FOR_ALL: "unpin" } },
    WAWebSendPinMessageAction: { sendPinInChatMsg: async (o) => calls.push([o.pinType, o.msg.key]) },
    WAWebMsgActionCapability: { canPinMsg: () => true },
    WAWebPinInChatCollection: { PinInChatCollection: { getModelsArray: () => pins }, isPinValid: () => true },
    WAWebPinMsgGatingUtils: gating === "older"
        ? { getMaxPins: () => 3 }
        : { getMaxPinsForChat: (chat, count) => (calls.push(["max", String(chat), count]), 3) },
    JSResourceForInteraction: (name) => ({ load: async () => { loaded.add(name); } }),
};
const req = (name) => {
    if (name === "WAWebRevokeStatusAction" && loaded.has("WAWebStatusDrawerFlow.react")) {
        return { sendStatusRevokeMsgAction: async (status, msg) => calls.push(["revoke", status, msg.key]) };
    }
    if (!(name in modules)) {
        throw new Error("Unavailable module: " + name);
    }
    return modules[name];
};
const collections = () => ({
    Msg: { get: (key) => ({ key, t: Number(key.slice(3)) }) },
    Status: { getMyStatus: () => "mine" },
});
const getMsg = (key) => ({ key, id: { remote: wid } });
const actions = new Function(
    "req", "collections", "getMsg", "PIN_DURATIONS",
    ["async function loadBundle", "async function pinMessage", "function maxPins", "function pinnedOf",
        "async function deleteMyStatus"].map(take).join("") + "; return { pinMessage, deleteMyStatus };"
)(req, collections, getMsg, { week: "SevenDays" });
(gating === "status" ? actions.deleteMyStatus("new") : actions.pinMessage("new", "week"))
    .then(() => process.stdout.write(JSON.stringify(calls)));
"""


def _action(kind, pinned=0):
    result = subprocess.run(
        [NODE, "-e", ACTIONS_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([kind, pinned])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_pinning_asks_for_the_limit_of_the_chat_with_the_new_pin_counted():
    assert _action("newer", 2) == [["max", "chat", 3], ["pin", "new"]]
    # Full: the oldest makes room first.
    assert _action("newer", 3) == [["max", "chat", 4], ["unpin", "pin0"], ["pin", "new"]]


def test_pinning_still_works_with_the_one_limit_of_older_builds():
    assert _action("older", 3) == [["unpin", "pin0"], ["pin", "new"]]


def test_deleting_a_status_loads_the_part_of_whatsapp_that_does_it():
    assert _action("status") == [["revoke", "mine", "new"]]


VOICE_REPLY_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\tasync function sendRecording(");
const body = source.slice(start, source.indexOf("\n\t}\n", start) + 4);
const [quotedId, noteId] = [process.argv[2], process.argv[3]];
const calls = [];
const req = (name) => ({
    WAWebMediaOpaqueData: { createFromData: async (file) => file },
    WAWebPrepRawMedia: {
        prepRawMedia: (data, options) => ({
            waitForPrep: async () => ({}),
            sendToChat: async (sent) => {
                calls.push([options.isPtt, sent.chat, sent.options.quotedMsg || null]);
                return { messageSendResult: "OK" };
            },
        }),
    },
})[name];
const getMsg = (id) => {
    if (id === "gone") {
        throw new Error("noMessage");
    }
    return "message " + id;
};
const bridge = new Function(
    "req", "getMsg", "chatOrStatus", "sendIn",
    "let recorded = { file: { type: 'audio/ogg' }, waveform: [] }; const failedRecordings = new Map();" + body +
        "; return { sendRecording, hasFailedRecording: (id) => failedRecordings.has(id), " +
        "kept: () => recorded !== null, another: () => { recorded = { file: { type: 'another' }, waveform: [] }; } };"
)(req, getMsg, (id) => id, (chat, send) => send(chat));
(async () => {
    await bridge.sendRecording("chat", quotedId, noteId).catch((e) => calls.push(e.message));
    const out = [calls, bridge.kept()];
    if (noteId) {
        out.push(bridge.hasFailedRecording(noteId));
        // The user records another one, then sends the first again.
        bridge.another();
        await bridge.sendRecording("chat", "", noteId);
        out.push(bridge.hasFailedRecording(noteId), bridge.kept());
    }
    process.stdout.write(JSON.stringify(out));
})();
"""


def _sendRecording(quotedId, *noteId):
    result = subprocess.run(
        [NODE, "-e", VOICE_REPLY_HELPER, str(PACKAGE_DIR / "pageBridge.js"), quotedId, *noteId],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_a_voice_note_replies_to_the_chosen_message():
    assert _sendRecording("chosen") == [[[True, "chat", "message chosen"]], False]


def test_a_voice_note_without_a_reply_quotes_nothing():
    assert _sendRecording("") == [[[True, "chat", None]], False]


def test_a_voice_note_is_kept_when_the_message_it_replies_to_is_gone():
    assert _sendRecording("gone") == [["noMessage"], True]


def test_a_voice_note_that_failed_is_kept_beside_the_next_one_until_it_is_sent():
    calls, _kept, waits, stillWaits, otherKept = _sendRecording("gone", "note")
    assert calls == ["noMessage", [True, "chat", None]]
    assert (waits, stillWaits, otherKept) == (True, False, True)


# The real functions, with downloads that end when the test says, or when they are stopped.
PLAY_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const between = (from, to) => source.slice(source.indexOf(from), source.indexOf(to));
const body = between("\tlet player = null;", "\t// Where the sound playing is") +
    between("\tconst MAX_AUDIO_PLAY_BYTES", "\tasync function playRecording");
const log = [];
const downloads = {};
class Audio {
    constructor(url) { this.url = url; this.paused = true; }
    async play() { this.paused = false; log.push("play " + this.url); }
    pause() { this.paused = true; log.push("pause " + this.url); }
}
const downloadMedia = (m, limit, signal) => new Promise((resolve, reject) => {
    log.push("download " + m.id);
    downloads[m.id] = { resolve: (mb) => resolve({ id: m.id, size: (mb || 1) * 1024 * 1024 }), reject };
    signal.addEventListener("abort", () => {
        log.push("abort " + m.id);
        // "late" had already arrived when it was stopped.
        if (m.id !== "late") reject(new Error("AbortError"));
    });
});
const bridge = new Function(
    "Audio", "URL", "callAudio", "deviceIdFor", "emit", "getMsg", "downloadMedia", "MAX_FILE_BYTES",
    body + "; return { stopAudio, playMessage, startStatus, statusStarted, prepareStatus, forgetStatuses };"
)(Audio, { createObjectURL: (b) => b.id, revokeObjectURL: () => {} }, {}, null, () => {},
    (id) => ({ id, type: "video" }), downloadMedia, 200 * 1024 * 1024);
(async () => {
    const result = await new Function("bridge", "downloads", "log", "return (async () => {" + process.argv[2] + "})()")(
        bridge, downloads, log);
    process.stdout.write(JSON.stringify([result, log]));
})();
"""


def _play(steps):
    result = subprocess.run(
        [NODE, "-e", PLAY_HELPER, str(PACKAGE_DIR / "pageBridge.js"), steps],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_the_next_status_stops_the_download_of_the_one_before():
    result, log = _play("""
        bridge.startStatus("a");
        const first = bridge.statusStarted("a");
        bridge.startStatus("b");
        downloads.b.resolve();
        return [await first, await bridge.statusStarted("b")];
    """)
    assert result == [False, True]
    assert log == ["download a", "abort a", "download b", "play b"]


def test_a_sound_stopped_while_loading_does_not_play_later():
    result, log = _play("""
        const playing = bridge.playMessage("late");
        const wasPlaying = bridge.stopAudio();
        downloads.late.resolve();
        return [wasPlaying, await playing, bridge.stopAudio()];
    """)
    assert result == [True, False, False]
    assert log == ["download late", "abort late"]


def test_a_failed_download_is_told_and_another_can_play():
    result, log = _play("""
        bridge.startStatus("a");
        downloads.a.reject(new Error("mediaGone:404"));
        const error = await bridge.statusStarted("a").catch((e) => e.message);
        bridge.startStatus("a");
        downloads.a.resolve();
        return [error, await bridge.statusStarted("a")];
    """)
    assert result == ["mediaGone:404", True]
    assert log == ["download a", "download a", "play a"]


def test_the_next_status_plays_at_once_when_it_was_downloaded_ahead():
    result, log = _play("""
        bridge.startStatus("a");
        const early = bridge.prepareStatus("b");
        downloads.a.resolve();
        await bridge.statusStarted("a");
        bridge.prepareStatus("b");
        downloads.b.resolve();
        await new Promise((r) => setTimeout(r));
        bridge.stopAudio();
        bridge.startStatus("b");
        return [early, await bridge.statusStarted("b")];
    """)
    # Not while the one shown is still on its way.
    assert result == [False, True]
    assert log == ["download a", "play a", "download b", "pause a", "play b"]


def test_a_status_half_downloaded_ahead_goes_on_where_it_was():
    result, log = _play("""
        bridge.prepareStatus("b");
        bridge.stopAudio();
        bridge.startStatus("b");
        downloads.b.resolve();
        return await bridge.statusStarted("b");
    """)
    assert result is True
    assert log == ["download b", "play b"]


def test_a_status_half_downloaded_ahead_stops_when_it_is_passed():
    result, log = _play("""
        bridge.prepareStatus("b");
        bridge.startStatus("b");
        const passed = bridge.statusStarted("b");
        bridge.startStatus("c");
        downloads.c.resolve();
        return [await passed, await bridge.statusStarted("c")];
    """)
    assert result == [False, True]
    assert log == ["download b", "abort b", "download c", "play c"]


def test_another_status_takes_the_connection_from_the_one_ahead():
    _result, log = _play("""
        bridge.prepareStatus("b");
        bridge.startStatus("x");
        downloads.x.resolve();
        await bridge.statusStarted("x");
    """)
    assert log == ["download b", "abort b", "download x", "play x"]


@pytest.mark.parametrize("shownFirst", [False, True])
def test_a_status_too_large_to_have_ahead_is_downloaded_when_shown(shownFirst):
    fail = """
        downloads.b.reject(new Error("mediaGone:tooLarge"));
        await new Promise((r) => setTimeout(r));
    """
    show = 'bridge.startStatus("b");'
    result, log = _play(
        'bridge.prepareStatus("b");'
        + (show + fail if shownFirst else fail + show)
        + 'downloads.b.resolve(40); return await bridge.statusStarted("b");'
    )
    assert result is True
    assert log == ["download b", "download b", "play b"]


SHOW = """
    const show = async (id, mb) => {
        bridge.startStatus(id);
        if (downloads[id]) downloads[id].resolve(mb);
        await bridge.statusStarted(id);
    };
"""


@pytest.mark.parametrize(
    ("sizes", "again"),
    [
        # Only the last three are kept, and no more than 32 MB of them.
        ({"a": 1, "b": 1, "c": 1, "d": 1}, ["a"]),
        ({"a": 1, "b": 20, "c": 20}, ["a", "b"]),
        ({"a": 1, "b": 100}, ["a", "b"]),
    ],
)
def test_only_a_few_statuses_are_kept(sizes, again):
    shown = "".join(f'await show("{name}", {mb});' for name, mb in sizes.items())
    for name in sizes:
        _result, log = _play(SHOW + shown + f'log.length = 0; await show("{name}", 1);')
        assert (f"download {name}" in log) == (name in again), name


def test_closing_the_statuses_forgets_them():
    _result, log = _play(
        SHOW
        + """
        await show("a", 1);
        bridge.prepareStatus("b");
        bridge.stopAudio();
        bridge.forgetStatuses();
        log.length = 0;
        await show("a", 1);
    """
    )
    assert log == ["download a", "play a"]


GROUP_HELPER = r"""
const fs = require("fs");
const [action, options] = JSON.parse(process.argv[2]);
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, toString: () => value };
};
const people = Array.from({ length: options.size || 3 }, (_, n) => ({ id: wid(100 + n + "@lid") }));
const calls = [];
const server = { desc: "Rules", descId: "new", restrict: !!options.restrict, ...options.server };
// WhatsApp's server, asked in two ways; options.fails names the one that does not work.
const answer = async (way, id) => {
    if (id === "community@g.us" && options.community) return { ...community };
    if (id !== "group@g.us") throw new Error("wrong group");
    if (options.server === "error" || options.server === "left" || options.fails === way) throw new Error("offline");
    if (options.server === "silent" || options.silent === way) return new Promise(() => {});
    return { ...server };
};
// What the server has of the community the group is the announcement group of.
const community = { desc: "Community now", descId: "c-new", subject: "Our community" };
const keptCommunity = {
    id: wid("community@g.us"), subject: "Our community", desc: "Community before", descId: "c-old",
    set(values) { Object.assign(this, values); },
};
const group = {
    id: wid("group@g.us"),
    groupMetadata: {
        ...(options.community ? { defaultSubgroup: true, parentGroup: wid("community@g.us") } : {}),
        desc: options.old || "Rules",
        descId: "old",
        set(values) { Object.assign(this, values); },
        restrict: !!options.restrict,
        canSetSubject: () => !options.restrict || !!options.admin,
        canSetDescription: () => !options.restrict || !!options.admin,
        canSetGroupProperty: () => !!options.admin,
        participants: {
            length: people.length,
            getModelsArray: () => people,
            iAmMember: () => true,
            iAmAdmin: () => !!options.admin,
            iAmRestrictedMember: () => !!options.restrict && !options.admin,
            canAdd: () => !!options.admin,
        },
    },
};
const modules = {
    WAWebCollections: {
        Chat: { get: () => group },
        Contact: { get: (id) => ({ id, name: "P" + id.user }) },
        ...(options.community === "kept" ? { WAWebGroupMetadataCollection: { get: () => keptCommunity } } : {}),
    },
    WAWebUserPrefsMeUser: {},
    WAWebWidFactory: { createWid: wid },
    WAWebABProps: { getABPropConfigValue: (name) => (name === "admin_only_mention_everyone_group_size" ? 33 : 0) },
    WAWebSendTextMsgChatAction: {
        sendTextMsgToChat: async (chat, text, sent) => {
            calls.push([text, !!sent.maybeNonJidMentioned, (sent.mentionedJidList || []).map(String)]);
            return { messageSendResult: "OK" };
        },
    },
    WAWebMexFetchGroupInfoJob: { mexGetGroupInfo: async (question) => ({ groupInfo: await answer("question", question.groupId) }) },
    WAWebGroupQueryGroupJob: {
        queryGroupJob: async (id, reason) => {
            if (options.server === "left") return { status: "not_member" };
            return { status: "success", groupInfo: await answer("job", String(id)) };
        },
    },
    WAWebGroupModifyInfoJob: {
        setGroupDescription: async (args) => {
            calls.push(["saved", args.desc, args.prevDescId, ...(options.community ? [String(args.groupWid)] : [])]);
            Object.assign(options.community ? community : server, { desc: args.desc, descId: args.newDescId });
        },
    },
    WAWebGroupQueryBridge: { updateSubject: (id, subject) => { group.name = subject; } },
    WAWebProfilePicThumbCollection: { ProfilePicThumbCollection: { gadd: (id) => "photo of " + id } },
    WAWebProfilePicThumbAction: { deleteProfilePic: async (thumb) => calls.push(thumb) },
};
if (!options.older) {
    modules.WAWebNonJidMentionUtils = { hasMentionAll: () => true };
}
globalThis.window = {
    require(name) {
        if (!(name in modules)) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
(async () => {
    let result = null;
    if (action === "choices") {
        const choices = bridge.mentionChoices("group@g.us");
        result = [choices.people.length, choices.everyone];
    } else if (action === "send") {
        await bridge.sendText("group@g.us", options.text, "", options.mentions);
        result = calls;
    } else if (action === "info") {
        const { abilities } = await bridge.contactInfo("group@g.us");
        const keys = ["canSetSubject", "canSetDescription", "canSetPhoto", "canSetSettings"];
        result = [abilities.description, ...keys.map((key) => abilities[key])];
    } else if (action === "manage") {
        const real = globalThis.setTimeout;
        // The wait for a silent WhatsApp, without waiting for it here.
        globalThis.setTimeout = (f, ms, ...args) => real(f, ms / 100, ...args);
        const now = await bridge.groupAbilities("group@g.us");
        const info = await bridge.contactInfo("group@g.us");
        await bridge.setGroupInfo("group@g.us", "description", "Changed");
        const after = await bridge.groupAbilities("group@g.us");
        result = [now.description, now.upToDate, now.announce, now.title, info.description, after.description, calls];
    } else {
        await bridge.setProfilePhoto(null, "group@g.us");
        result = calls;
    }
    process.stdout.write(JSON.stringify(result));
})();
"""


def _group(action, **options):
    result = subprocess.run(
        [NODE, "-e", GROUP_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([action, options])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_all_is_offered_as_whatsapp_allows_it():
    assert _group("choices", size=32) == [32, True]
    # From the size WhatsApp sets, only for admins.
    assert _group("choices", size=33) == [33, False]
    assert _group("choices", size=33, admin=True) == [33, True]
    assert _group("choices", size=3, older=True) == [3, False]


def test_all_is_sent_as_one_mention_of_everyone():
    everyone = {"id": "@all", "name": "all"}
    person = {"id": "101@lid", "name": "P101"}
    assert _group("send", text="@all and @P101", mentions=[everyone, person]) == [
        ["@all and @101", True, ["101@lid"]]
    ]
    # Typed without choosing it, or nobody mentioned: a plain message.
    assert _group("send", text="@all hello", mentions=[]) == [["@all hello", False, []]]


def test_the_group_info_says_what_the_user_may_change():
    assert _group("info") == ["Rules", True, True, True, False]
    assert _group("info", restrict=True) == ["Rules", False, False, False, False]
    assert _group("info", restrict=True, admin=True) == ["Rules", True, True, True, True]


@pytest.mark.parametrize(
    "ways", [{}, {"fails": "question"}, {"fails": "job"}, {"silent": "question"}, {"silent": "job"}]
)
def test_manage_group_shows_the_description_the_group_has_now(ways):
    # Changed many times while this computer was not told: the newest is shown, and replaced when saving, also
    # when only one of the ways to ask WhatsApp works.
    server = {"desc": "Newest", "announce": True, "subject": "Family"}
    assert _group("manage", old="Years old", server=server, **ways) == [
        *("Newest", True, True, "Family", "Newest", "Changed"),
        [["saved", "Changed", "new"]],
    ]


@pytest.mark.parametrize("community", ["kept", "unknown"])
def test_an_announcement_group_shows_and_saves_the_communitys_description(community):
    # The announcement group's own description stays as it was when the community was made.
    shown = _group("manage", old="First version", server={"desc": "First version"}, community=community)
    assert shown[:2] + shown[4:] == [
        *("Community now", True, "Community now", "Changed"),
        [["saved", "Changed", "c-new", "community@g.us"]],
    ]


def test_manage_group_shows_no_description_when_it_was_removed():
    assert _group("manage", old="Years old", server={"desc": None})[:2] == ["", True]


@pytest.mark.parametrize("server", ["error", "silent", "left"])
def test_manage_group_says_when_the_description_may_be_old(server):
    assert _group("manage", old="Years old", server=server)[:2] == ["Years old", False]


def test_a_groups_photo_is_removed_from_the_group_not_the_user():
    assert _group("photo") == ["photo of group@g.us"]


CALL_HELPER = r"""
const fs = require("fs");
const [mode] = JSON.parse(process.argv[2]);
const wid = (value) => ({ user: value.split("@")[0], server: value.split("@")[1], toString: () => value });
class Emitter {
    listeners = new Map();
    on(event, f) { this.listeners.set(event, [...(this.listeners.get(event) || []), f]); }
    off(event, f) { this.listeners.set(event, (this.listeners.get(event) || []).filter((g) => g !== f)); }
    trigger(event) { for (const f of this.listeners.get(event) || []) f(); }
    count() { return [...this.listeners.values()].flat().length; }
}
let reads = 0;
const calls = new Emitter();
calls.activeCall = null;
const contact = { id: wid("1@c.us"), name: "Budi" };
const collection = { on() {}, off() {}, get: () => null, getModelsArray: () => [] };
const modules = {
    WAWebCollections: { Msg: collection, Chat: collection, Contact: { get: () => contact } },
    WAWebCallCollection: calls,
    WAWebVoipCallStateUtils: {
        isCallRinging: (s) => s === "ringing",
        isCallIncoming: () => false,
        isCallConnecting: () => false,
        isCallConnected: (s) => s === "active",
        isCallTerminal: (s) => s === "ended",
    },
    WAWebUserPrefsMeUser: {},
};
const checks = [];
globalThis.setInterval = (f, ms) => (checks.push([f, ms]), checks.length);
globalThis.clearInterval = () => {};
globalThis.CSSStyleSheet = class { replaceSync(text) { this.text = text; } };
globalThis.document = { adoptedStyleSheets: ["WhatsApp's own"] };
globalThis.window = {
    require(name) {
        if (!modules[name]) throw new Error("Unexpected module: " + name);
        return modules[name];
    },
};
const events = [];
window.__waAccessEvent = (text) => events.push(JSON.parse(text));
let source = fs.readFileSync(process.argv[1], "utf8");
// Only the calls: the rest of WhatsApp is not here.
source = source.replace("window.__waAccess = {", "window.__calls = { hookCalls, unhook, setLowData };\n\twindow.__waAccess = {");
eval(source);
const sleep = (ms) => new Promise((resolve) => setTimeout(resolve, ms));
const said = () => events.splice(0).filter((e) => e.type === "call").map((e) => e.call && [e.call.state, e.call.muted]);
const drawn = () => document.adoptedStyleSheets.length === 1;
(async () => {
    const result = {};
    if (mode === "hidden") window.__calls.setLowData(true);
    window.__calls.hookCalls();
    const [check, every] = checks[0];
    result.every = every;
    const call = new Emitter();
    Object.assign(call, { id: "c", peerJid: contact.id, outgoing: true, selfMicMuted: false, state: "ringing" });
    call.getState = () => (reads++, call.state);
    check();
    result.idle = [reads, said()];
    // It starts, connects and is muted with WhatsApp's own events, with no check in between.
    calls.activeCall = call;
    calls.trigger("change:activeCall");
    await sleep(80);
    result.started = [said(), drawn()];
    call.state = "active";
    call.selfMicMuted = true;
    call.trigger("change:state");
    call.trigger("change:selfMicMuted");
    reads = 0;
    await sleep(80);
    result.connected = [said(), reads];
    // How loud people are, many times a second, costs nothing.
    reads = 0;
    for (let i = 0; i < 50; i++) call.trigger("change:peerAudioLevel");
    await sleep(80);
    result.loud = reads;
    // A change WhatsApp tells nobody of is found by the check.
    call.selfMicMuted = false;
    check();
    result.checked = said();
    call.state = "ended";
    call.trigger("change:state");
    await sleep(80);
    result.ended = [said(), drawn()];
    calls.activeCall = null;
    calls.trigger("change:activeCall");
    await sleep(80);
    result.over = [said(), call.count(), drawn()];
    calls.activeCall = call;
    call.state = "active";
    check();
    window.__calls.unhook();
    result.unhooked = [call.count(), calls.count(), drawn()];
    process.stdout.write(JSON.stringify(result));
})();
"""


@pytest.mark.parametrize("mode", ["hidden", "own browser"])
def test_a_call_is_followed_by_whatsapps_events_and_not_drawn_where_nobody_looks(mode):
    result = subprocess.run(
        [NODE, "-e", CALL_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=20,
    )
    assert json.loads(result.stdout) == {
        "every": 1000,
        "idle": [0, []],
        "started": [[["ringing", False]], mode != "hidden"],
        # Two changes at once are read and reported once.
        "connected": [[["active", True]], 1],
        "loud": 0,
        "checked": [["active", False]],
        "ended": [[["ended", False]], True],
        "over": [[None], 0, True],
        "unhooked": [0, 0, True],
    }


# WhatsApp as it is after moving chats from phone numbers to lids: a chat in memory whose row is not in the
# database cannot be sent to, and WhatsApp's own lookup finds or makes the chat that can.
MOVED_CHAT_HELPER = r"""
const fs = require("fs");
const [chatId, what, mode] = JSON.parse(process.argv[2]);
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, _serialized: value, toString: () => value };
};
const LIDS = { "62812@c.us": "900@lid", "62813@c.us": "901@lid" };
const PHONES = Object.fromEntries(Object.entries(LIDS).map(([phone, lid]) => [lid, phone]));
const chat = (id) => ({ id: wid(id), formattedTitle: "Budi" });
const chats = new Map(["62812@c.us", "62813@c.us", "group@g.us"].map((id) => [id, chat(id)]));
const rows = new Set(mode === "in-database" ? ["62812@c.us"] : []);
const lookups = [], sent = [], events = [];
const send = async (to, text) => {
    const id = String(to.id);
    if (id.endsWith("@c.us") && !rows.has(id)) throw new Error("Lid is missing in chat table");
    sent.push([id, text]);
    return { messageSendResult: "OK" };
};
const modules = {
    WAWebCollections: { Chat: { get: (id) => chats.get(String(id)) }, Contact: { get: () => null } },
    WAWebWidFactory: { createWid: wid },
    WAWebUserPrefsMeUser: {},
    WAWebApiContact: {
        getCurrentLid: (id) => LIDS[String(id)] && wid(LIDS[String(id)]),
        getPhoneNumber: (id) => PHONES[String(id)] && wid(PHONES[String(id)]),
    },
    WAWebFindChatAction: {
        findOrCreateLatestChat: async (id) => {
            lookups.push(String(id));
            if (mode === "no-lid") throw new Error("No LID for user");
            if (rows.has(String(id))) return { chat: chats.get(String(id)) };
            const lid = mode === "someone-else" ? "901@lid" : LIDS[String(id)];
            chats.set(lid, chat(lid));
            return { chat: chats.get(lid) };
        },
    },
    WAWebSendTextMsgChatAction: { sendTextMsgToChat: send },
    WAWebMediaOpaqueData: { createFromData: async () => ({}) },
    WAWebPrepRawMedia: {
        prepRawMedia: () => ({
            waitForPrep: async () => ({}),
            sendToChat: ({ chat, options }) => send(chat, options.caption),
        }),
    },
    WAWebStatusJidUtils: { getStatusChat: () => ({ id: wid("status@broadcast") }) },
};
globalThis.window = {
    __waAccessEvent: (event) => events.push(JSON.parse(event)),
    require(name) {
        if (!(name in modules)) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
(async () => {
    let error = "";
    try {
        if (what === "file") {
            bridge.uploadStart("u");
            await bridge.sendFile(chatId, "u", "a.jpg", "image/jpeg", "photo", "halo", "", []);
        } else {
            await bridge.sendText(chatId, "halo", "", []);
        }
    } catch (e) {
        error = e.message;
    }
    const moved = events.filter((e) => e.type === "chatMoved").map((e) => [e.chatId, e.chat.id, e.chat.title]);
    process.stdout.write(JSON.stringify({ sent, moved, lookups: lookups.length, error }));
})();
"""


@pytest.mark.parametrize(
    ("chat_id", "what", "mode", "sent_to", "moved", "lookups", "error"),
    [
        # The message arrives once, in the chat WhatsApp keeps now, and the add-on is told which that is.
        ("62812@c.us", "text", "moved", ["900@lid"], [["62812@c.us", "900@lid", "Budi"]], 1, ""),
        ("62812@c.us", "file", "moved", ["900@lid"], [["62812@c.us", "900@lid", "Budi"]], 1, ""),
        # A chat that is where it was stays the one written to.
        ("62812@c.us", "text", "in-database", ["62812@c.us"], [], 1, ""),
        # Never to another person, and WhatsApp's own reason is what is reported.
        ("62812@c.us", "text", "someone-else", [], [], 1, "Lid is missing in chat table"),
        ("62812@c.us", "text", "no-lid", [], [], 1, "Lid is missing in chat table"),
        # Groups and the user's status have no lid of a person.
        ("group@g.us", "text", "moved", ["group@g.us"], [], 0, ""),
        ("status@broadcast", "file", "moved", ["status@broadcast"], [], 0, ""),
    ],
)
def test_messages_go_to_the_chat_whatsapp_keeps_now(chat_id, what, mode, sent_to, moved, lookups, error):
    result = subprocess.run(
        [
            NODE,
            "-e",
            MOVED_CHAT_HELPER,
            str(PACKAGE_DIR / "pageBridge.js"),
            json.dumps([chat_id, what, mode]),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    assert json.loads(result.stdout) == {
        "sent": [[to, "halo"] for to in sent_to],
        "moved": moved,
        "lookups": lookups,
        "error": error,
    }


JOIN_REQUESTS_HELPER = r"""
const fs = require("fs");
const wid = (value) => ({ user: value.split("@")[0], server: value.split("@")[1], toString: () => value, _serialized: value });
let admin = true;
const chat = { id: wid("test@g.us"), groupMetadata: { participants: { iAmAdmin: () => admin } } };
const waiting = [
    { id: wid("3@c.us"), t: 30, addedBy: wid("3@c.us") },
    { id: wid("1@c.us"), t: 10, addedBy: wid("1@c.us") },
    { id: wid("2@c.us"), t: 20, addedBy: wid("4@c.us") },
];
const names = { "1@c.us": "Budi", "2@c.us": "Sari", "3@c.us": "Tono", "4@c.us": "Wati" };
const asked = [];
let loaded = 0;
let answer = (request) => null;
const act = (kind) => async (chat, requests, groupsInCommon, entry) => {
    asked.push([kind, requests.map((r) => String(r.id)), requests.every((r) => r.isModel), groupsInCommon(requests[0]), entry]);
    return requests.map((request) => ({ request, error: answer(request) }));
};
const modules = {
    WAWebCollections: {
        Chat: { get: () => chat }, Contact: { get: (id) => ({ name: names[String(id)], id }) },
    },
    WAWebWidFactory: { createWid: wid },
    WAWebUserPrefsMeUser: { getMaybeMePnUser: () => wid("me@c.us") },
    JSResourceForInteraction: () => ({ load: async () => { loaded++; } }),
    WAWebGroupGetMembershipApprovalRequestsJob: {
        fetchGroupMembershipApprovalRequestsSnapshot: async () => ({ status: "confirmed", requests: waiting }),
    },
    WAWebGroupMembershipApprovalRequestModel: function (raw) { Object.assign(this, raw, { isModel: true }); },
    WAWebMembershipApprovalRequestAction: {
        approveMembershipApprovalRequests: act("approve"), rejectMembershipApprovalRequests: act("reject"),
    },
    WAWebWamEnumGroupJoinRequestEntrypointType: { GROUP_JOIN_REQUEST_ENTRYPOINT_TYPE: { GROUP_INFO: 3 } },
};
globalThis.window = {
    require(name) {
        if (!modules[name]) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
    __waAccessEvent() {},
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
(async () => {
    const list = await bridge.joinRequests("test@g.us");
    const approved = await bridge.answerJoinRequests("test@g.us", ["1@c.us", "9@c.us"], true);
    const errors = { "1@c.us": 409, "2@c.us": 412, "3@c.us": 404 };
    answer = (request) => ({ status: errors[String(request.id)] });
    const refused = await bridge.answerJoinRequests("test@g.us", ["1@c.us", "2@c.us", "3@c.us"], true);
    answer = () => null;
    const rejected = await bridge.answerJoinRequests("test@g.us", ["2@c.us", "3@c.us"], false);
    admin = false;
    const error = await bridge.joinRequests("test@g.us").catch((e) => e.message);
    process.stdout.write(JSON.stringify({ list, approved, refused, rejected, error, asked, loaded }));
})();
"""


def test_admins_can_answer_the_people_who_ask_to_join():
    result = subprocess.run(
        [NODE, "-e", JOIN_REQUESTS_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    data = json.loads(result.stdout)
    # The longest waiting first; who wants them added only when it is not the person themselves.
    assert [(r["name"], r["addedBy"]) for r in data["list"]] == [("Budi", ""), ("Sari", "Wati"), ("Tono", "")]
    # Someone who waits no more is not an error, nor is someone who is in the group already.
    assert data["approved"] == {"done": 1, "gone": 1, "failed": [], "code": 0}
    assert data["refused"] == {"done": 0, "gone": 2, "failed": ["Sari"], "code": 412}
    assert data["rejected"] == {"done": 2, "gone": 0, "failed": [], "code": 0}
    assert data["asked"][0] == ["approve", ["1@c.us"], True, 0, 3]
    assert data["asked"][-1][0] == "reject"
    assert data["error"] == "notAdmin"


SEND_ERRORS_HELPER = r"""
const fs = require("fs");
const wid = (value) => ({ user: value.split("@")[0], server: value.split("@")[1], toString: () => value, _serialized: value });
const chat = { id: wid("1@c.us") };
let outcome;
let reason;
const job = { encryptAndSendMsg: async () => { if (reason) throw reason; } };
const modules = {
    WAWebCollections: { Chat: { get: () => chat }, Contact: { get: () => null } },
    WAWebWidFactory: { createWid: wid },
    WAWebSendMsgJob: job,
    WAWebSendTextMsgChatAction: {
        // As WhatsApp: whatever goes wrong inside becomes ERROR_UNKNOWN.
        sendTextMsgToChat: async () => {
            try { await job.encryptAndSendMsg({ data: { to: chat.id, id: { remote: chat.id } } }); } catch (e) {}
            return outcome;
        },
    },
};
const ready = async (name) => modules[name];
globalThis.window = {
    require(name) {
        if (name === "JSResourceForInteraction") return () => ({ load: async () => {} });
        if (!modules[name]) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
    __waAccessEvent() {},
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
const send = () => bridge.sendText("1@c.us", "hello", "", []).then(() => "sent", (e) => e.message);
(async () => {
    const said = [];
    outcome = { messageSendResult: "OK" };
    said.push(await send());
    outcome = { messageSendResult: "ERROR_UNKNOWN" };
    reason = new TypeError("no session for 628123456789");
    said.push(await send());
    reason = null;
    outcome = { messageSendResult: "ERROR_UNKNOWN", ackErrorCode: 475 };
    said.push(await send());
    outcome = { messageSendResult: "ERROR_NETWORK" };
    said.push(await send());
    process.stdout.write(JSON.stringify(said));
})();
"""


def test_why_whatsapp_did_not_send_is_told():
    result = subprocess.run(
        [NODE, "-e", SEND_ERRORS_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=20,
    )
    said = json.loads(result.stdout)
    assert said[0] == "sent"
    # What went wrong inside, without anyone's number.
    assert said[1] == "sendFailed:ERROR_UNKNOWN; TypeError: no session for …"
    # Nothing of the failure before.
    assert said[2] == "sendFailed:ERROR_UNKNOWN; server 475"
    assert said[3] == "sendFailed:ERROR_NETWORK"


JOIN_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\t// The group's call when it is ringing for the user");
const end = source.indexOf("\t// Joins a call from its call link");
const S = { Rejoining: 9, Active: 6, Ending: 13, Ringing: 3 };
let clock = 0;
const now = Date.now;
Date.now = () => clock;
global.setTimeout = (f, ms) => { clock += ms; Promise.resolve().then(f); };
async function run(scene) {
	clock = 0;
	const did = [];
	const call = (id, state) => ({ id: id, isGroup: true, groupJid: "g@g.us", getState: () => state.now });
	const state = { now: scene.state };
	const calls = { activeCall: scene.active ? call(scene.active, state) : null };
	const items = (scene.calls || ["c1"]).map((id) => ({ id: { id: id } }));
	const modules = {
		WAWebCallCollection: calls,
		WAWebVoipCallStateUtils: {
			isCallTerminal: (s) => s === S.Ending,
			isCallRinging: () => false,
			isCallIncoming: (s) => s === S.Ringing,
		},
		WAWebVoipWaCallEnums: { CallState: S },
		WAWebVoipGatingUtils: { isDeviceSwitchingEnabled: () => !!scene.elsewhere },
		WAWebMsgGetters: { getSelfOtherDeviceConnected: () => !!scene.elsewhere },
		WAWebWamEnumLobbyEntryPointType: { LOBBY_ENTRY_POINT_TYPE: { CALL_LOG: 3 } },
		WAWebVoipOngoingCallCollection: { WAWebVoipOngoingCallCollection: {
			getByCallId: (id) => items.find((m) => m.id.id === id),
			getByChat: () => items[0],
		} },
		WAWebVoipStartCall: { joinOngoingWAWebVoipGroupCallPN: async (o) => {
			did.push(["join", o.callId, o.joinAndAccept, o.isDeviceSwitch, o.lobbyEntryPoint]);
			if (scene.after) { state.now = S[scene.after]; calls.activeCall = call(o.callId, state); }
		} },
	};
	const make = new Function("req", "getChat", "answerCall", "joinCallLink",
		source.slice(start, end) + "; return joinGroupCall;");
	const join = make((n) => modules[n], (id) => ({ id: id }),
		async () => { did.push(["answer"]); state.now = S.Active; return true; }, async () => did.push(["link"]));
	let outcome;
	try { outcome = await join("g@g.us", scene.id); } catch (e) { outcome = e.message; }
	return { outcome: outcome, did: did };
}
(async () => {
	const out = [];
	for (const scene of JSON.parse(process.argv[2]).map((s) => ({ ...s, state: S[s.state] }))) {
		out.push(await run(scene));
	}
	process.stdout.write(JSON.stringify(out));
})();
"""


def test_joining_a_group_call_gets_past_the_lobby():
    scenes = [
        {"after": "Active"},
        # The one that was chosen, not the group's first; it moves here from another device.
        {"after": "Active", "calls": ["c1", "c2"], "id": "c2", "elsewhere": True},
        # WhatsApp opens the lobby all the same: its Join is pressed.
        {"after": "Rejoining"},
        # Left in the lobby before.
        {"active": "c1", "state": "Rejoining"},
        # WhatsApp says nothing when it does not join.
        {},
        {"active": "c9", "state": "Active"},
        {"active": "c1", "state": "Ringing"},
        {"calls": []},
        # A call that just ended does not stand in the way.
        {"active": "c9", "state": "Ending", "after": "Active"},
    ]
    result = subprocess.run(
        [NODE, "-e", JOIN_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps(scenes)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    direct = ["join", "c1", True, False, 3]
    assert [(r["outcome"], r["did"]) for r in json.loads(result.stdout)] == [
        (True, [direct]),
        (True, [["join", "c2", True, True, 3]]),
        (True, [direct, ["answer"]]),
        (True, [["answer"]]),
        ("callLinkFailed:notJoined", [direct]),
        ("callInProgress", []),
        (True, [["answer"]]),
        ("noOngoingCall", []),
        (True, [direct]),
    ]


UPLOADS_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\t// How far files are, for the add-on");
const end = source.indexOf("\t// kind is photo, video, audio or document", start);
globalThis.window = globalThis;
const heard = [];
const modules = {
    WAWebHttpExtendedFetch: { extendedFetch: (url, options) => { options.onProgress({ loaded: 40 }); return url; } },
    WAWebMainThreadUploadManagerHandler: {
        registerUploadCallbacks: (id, callbacks) => { callbacks.handleUploadProgress(70); callbacks.other(); return id; },
    },
};
const [mode] = JSON.parse(process.argv[2]);
const req = (name) => {
    if (mode === "changed") throw new Error("gone");
    return modules[name];
};
const [watch, progress, transfers, sending] = new Function(
    "req", source.slice(start, end) + "; return [watchUploads, transferProgress, transfers, sendingFiles];")(req);
watch();
watch();
transfers.set("U1", { done: 0, total: 100 });
sending.add("U1");
if (mode === "two") sending.add("U2");
const out = { values: [], progress: [] };
const post = { method: "post", onProgress: (event) => heard.push(event.loaded) };
out.values.push(modules.WAWebHttpExtendedFetch.extendedFetch("url", post));
out.progress.push(progress("U1").done);
out.values.push(modules.WAWebMainThreadUploadManagerHandler.registerUploadCallbacks("id", {
    handleUploadProgress: (bytes) => heard.push(bytes), other: () => heard.push("other") }));
out.progress.push(progress("U1").done);
out.none = progress("other");
out.heard = heard;
process.stdout.write(JSON.stringify(out));
"""


@pytest.mark.parametrize(
    ("mode", "progress"),
    # Two files at once: nobody says whose bytes they are. Changed: WhatsApp no longer has these functions.
    [("one", [40, 70]), ("two", [0, 0]), ("changed", [0, 0])],
)
def test_uploads_are_listened_to_without_changing_them(mode, progress):
    result = subprocess.run(
        [NODE, "-e", UPLOADS_HELPER, str(PACKAGE_DIR / "pageBridge.js"), json.dumps([mode])],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout) == {
        "values": ["url", "id"],
        "progress": progress,
        "none": None,
        "heard": [40, 70, "other"],
    }


SCHEDULE_HELPER = r"""
const fs = require("fs");
const [what, mode] = [process.argv[2], process.argv[3]];
const now = Math.floor(Date.now() / 1000);
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, _serialized: value, toString: () => value };
};
const chat = { id: wid("1-2@g.us"), formattedTitle: "Keluarga" };
const calls = [];
const flags = {
    scheduled_messages_sender_enabled: mode !== "off",
    scheduled_messages_window_duration_min_seconds: 600,
    scheduled_messages_window_duration_max_seconds: 1209600,
};
const modules = {
    WAWebCollections: {
        Chat: { get: (id) => (String(id) === "1-2@g.us" ? chat : undefined) },
        Contact: { get: () => null },
    },
    WAWebWidFactory: { createWid: wid },
    WAWebABProps: { getABPropConfigValue: (name) => flags[name] },
    WAWebIsScheduledMessagesAvailableForChat: {
        isScheduledMessagesAvailableForChat: () => mode !== "not-here",
        isScheduledMediaAvailableForChat: () => mode !== "no-media",
    },
    WAWebWidToJid: { widToChatJid: (id) => "jid:" + id },
    "WAWebViewMode.flow": { ViewModeType: { SCHEDULED_MESSAGE: "SCHEDULED", VISIBLE: "VISIBLE" } },
    WAWebScheduledMsgStore: {
        isChatAtScheduleLimit: async () => mode === "full",
        getScheduledMessagesForChat: async () => [
            { msgId: "a", scheduledTimestampS: 5, status: "PENDING" },
            { msgId: "b", scheduledTimestampS: 6, status: "FAILED" },
            { msgId: "c", scheduledTimestampS: 7, status: "PENDING" },
        ],
        getScheduledMsgDataForChat: async () => [
            { msgId: "a", msgData: { type: "chat", body: "halo" } },
            { msgId: "b", msgData: { type: "image", body: "thumbnail", caption: "foto" } },
        ],
    },
    WAWebSendScheduledMsgAction: {
        sendScheduledTextMsgToChat: async (sent) => {
            calls.push([sent.text, sent.scheduledTimestampS - now]);
            return mode !== "refused";
        },
    },
    WAWebUnscheduleMsgAction: { unscheduleMsgAction: async (jid, id) => calls.push([jid, id]) },
    WAWebMediaOpaqueData: { createFromData: async () => ({}) },
    WAWebPrepRawMedia: {
        prepRawMedia: () => ({
            waitForPrep: async () => ({ type: mode === "odd-file" ? "document" : "image" }),
            sendToChat: async ({ options }) => {
                const { type, caption, isScheduledMsg, viewMode, scheduledTimestampS } = options;
                calls.push([type, caption, isScheduledMsg, viewMode, scheduledTimestampS - now]);
                return { messageSendResult: "OK" };
            },
        }),
    },
};
globalThis.window = {
    __waAccessEvent: () => {},
    require(name) {
        if (!(name in modules)) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
const at = now + { soon: 60, late: 1300000 }[mode] || now + 7200;
(async () => {
    let result = "";
    try {
        if (what === "text") {
            result = await bridge.scheduleText("1-2@g.us", "halo", at, "", []);
        } else if (what === "photo") {
            bridge.uploadStart("u");
            result = await bridge.sendFile("1-2@g.us", "u", "a.jpg", "image/jpeg", "photo", "halo", "", [], at);
        } else if (what === "cancel") {
            result = await bridge.cancelScheduled("1-2@g.us", "a");
        } else if (what === "state") {
            result = await bridge.scheduleState("1-2@g.us");
        } else {
            result = await bridge.scheduledMessages("1-2@g.us");
        }
    } catch (e) {
        result = e.message;
    }
    process.stdout.write(JSON.stringify([result, calls]));
})();
"""


def _schedule(what, mode=""):
    result = subprocess.run(
        [NODE, "-e", SCHEDULE_HELPER, str(PACKAGE_DIR / "pageBridge.js"), what, mode],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_a_message_or_photo_is_scheduled():
    assert _schedule("text") == [True, [["halo", 7200]]]
    assert _schedule("photo") == [True, [["image", "halo", True, "SCHEDULED", 7200]]]


@pytest.mark.parametrize(
    ("what", "mode", "error"),
    [
        ("text", "off", "scheduleOff"),
        ("text", "not-here", "scheduleNotHere"),
        ("text", "soon", "scheduleTime"),
        ("text", "late", "scheduleTime"),
        ("text", "full", "scheduleLimit"),
        ("photo", "off", "scheduleOff"),
        ("photo", "no-media", "scheduleNotHere"),
        ("photo", "full", "scheduleLimit"),
        ("photo", "odd-file", "notAccepted:schedule document"),
    ],
)
def test_nothing_is_sent_when_it_cannot_be_scheduled(what, mode, error):
    # Above all not at once, which is what a photo without the schedule would do.
    assert _schedule(what, mode) == [error, []]


def test_whatsapp_not_scheduling_a_message_is_said():
    assert _schedule("text", "refused")[0] == "scheduleFailed"


def test_scheduled_messages_are_listed_and_cancelled():
    assert _schedule("list")[0] == [
        {"id": "a", "at": 5, "failed": False, "type": "chat", "text": "halo"},
        {"id": "b", "at": 6, "failed": True, "type": "image", "text": "foto"},
        {"id": "c", "at": 7, "failed": False, "type": "", "text": ""},
    ]
    assert _schedule("cancel") == [True, [["jid:1-2@g.us", "a"]]]
    assert _schedule("state", "off")[0] == {"on": False}


EXTRAS_HELPER = r"""
const fs = require("fs");
const [mode, script] = [process.argv[2], process.argv[3]];
const wid = (value) => {
    const [user, server] = value.split("@");
    return { user, server, _serialized: value, toString: () => value };
};
const calls = [];
const makeChat = (id, title, more) => ({
    id: wid(id), formattedTitle: title, t: 1, unreadCount: 1, markedUnread: false,
    msgs: { getModelsArray: () => [], length: 0 }, ...more,
});
const family = makeChat("1-2@g.us", "Keluarga", {
    limitSharing: { sharingLimited: false },
    groupMetadata: { participants: { iAmAdmin: () => mode !== "not-admin", getModelsArray: () => [] } },
});
const secret = makeChat("3-4@g.us", "Rahasia", { isLocked: true });
const all = [family, secret];
let open = false;
const flags = {
    member_name_tag_web_sender_enabled: mode !== "off",
    limit_sharing_update_enabled_web: mode !== "off",
};
const poll = {
    id: { _serialized: "poll", remote: family.id }, type: "poll_creation", pollName: "Makan?",
    pollOptions: [{ localId: 0, name: "Nasi" }, { localId: 1, name: "Mie" }],
    pollEndTime: mode === "ended" ? Date.now() - 1000 : Date.now() + 100000,
    pollHideVoterNames: true,
};
class MsgKey {
    constructor(parts) { Object.assign(this, parts); }
    static async newId() { return "new"; }
}
const modules = {
    WAWebCollections: {
        Chat: { get: (id) => all.find((c) => String(c.id) === String(id)), getModelsArray: () => all },
        Contact: { get: () => null },
        Msg: { get: (id) => (id === "poll" ? poll : undefined) },
    },
    WAWebWidFactory: { createWid: wid },
    WAWebABProps: { getABPropConfigValue: (name) => flags[name] },
    WAWebChatLockUtils: {
        hasChatlockSecretCode: () => mode !== "no-code",
        chatIsAccessible: () => open,
        validateSecretCode: async (code, options) => {
            const right = code === "rahasia ";
            open = open || (right && options.unlockAppOnSuccess);
            return right;
        },
        lockChats: () => { open = false; },
    },
    WAWebWamEnumUnlockEntryPoint: { UNLOCK_ENTRY_POINT: { CHAT_LIST: 1 } },
    WAWebWamEnumLandingSurface: { LANDING_SURFACE: { FOLDER: 1 } },
    WAWebBackendRuntime: { isWebDiBackendEnabled: () => false },
    WAWebChatLockAction: {
        setChatAsLocked: async (id) => calls.push(["lock", String(id)]),
        setChatAsUnlocked: async (id) => calls.push(["unlock", String(id)]),
    },
    WAWebPollsGatingUtils: {
        isPollEndTimeSendingEnabled: () => mode !== "off",
        isPollHideVotersSendingEnabled: () => mode !== "off",
    },
    WAWebPollsSendPollCreationMsgAction: {
        sendPollCreation: async ({ poll }) => {
            calls.push([poll.name, poll.endTime ?? null, poll.hideVoterNames ?? null]);
            return { messageSendResult: "OK" };
        },
    },
    WAWebLimitSharingGatingUtils: { isChatAcp2Restricted: () => false },
    WAWebLimitSharingUIUtils: { getAcpSettingRow: () => (mode === "not-here" ? null : "limitSharing") },
    WAWebLimitSharingAIGroupBlock: { getLimitSharingAIGroupBlock: () => null },
    WAWebGroupConstants: { GROUP_SETTING_TYPE: { LIMIT_SHARING: "limit" } },
    WAWebSetPropertyGroupAction: {
        setGroupProperty: async (chat, name, value) => {
            calls.push([name, value]);
            chat.limitSharing = { sharingLimited: !!value };
        },
    },
    WAWebMemberLabelCommonUtils: { isMemberLabelStrValid: (text) => text === "" || text.length >= 2 },
    WAWebMsgKey: MsgKey,
    WAWebUserUtils: { getMeLidUserOrThrow: () => wid("9@lid") },
    WAWebSendMsgChatAction: {
        addAndSendMsgToChat: async (chat, message) => {
            calls.push([String(chat.id), message.subtype, message.memberLabelData.label]);
            return [Promise.resolve(), Promise.resolve({ messageSendResult: mode === "refused" ? "ERROR_UNKNOWN" : "OK" })];
        },
    },
    WAWebHandleMemberLabelChange: {
        handleMemberLabelChange: async ({ memberLabel }) => calls.push(["shown", memberLabel.label]),
    },
    WAWebGifProvider: { getGifPanelProvider: () => "giphy", getGifAttribution: (provider) => "from " + provider },
    "WAWebGifPanelGifSearch.react": {
        searchGiphy: async (text) => {
            calls.push(["search", text]);
            return mode === "no-gifs" ? null : [
                { gifId: "g1", url: "https://gifs.test/1", accessibilityLabel: " Kucing ", provider: "giphy" },
                { gifId: "g2", url: "https://gifs.test/2", provider: "giphy" },
            ];
        },
    },
    WAWebMediaOpaqueData: { createFromData: async (file, type) => ({ type, size: file.size }) },
    WAWebPrepRawMedia: {
        prepRawMedia: (data, options) => ({
            waitForPrep: async () => ({}),
            sendToChat: async ({ chat }) => {
                calls.push([String(chat.id), data.type, data.size, options.asGif, options.gifAttribution]);
                return { messageSendResult: "OK" };
            },
        }),
    },
};
globalThis.fetch = async (url) => ({ ok: mode !== "gone", status: 404, blob: async () => new Blob(["1234"]) });
globalThis.window = {
    __waAccessEvent: () => {},
    require(name) {
        if (!(name in modules)) throw new Error("Unavailable module: " + name);
        return modules[name];
    },
};
eval(fs.readFileSync(process.argv[1], "utf8"));
const bridge = window.__waAccess;
(async () => {
    const results = [];
    for (const [name, ...args] of JSON.parse(script)) {
        try {
            const result = await bridge[name](...args);
            results.push(Array.isArray(result) && result[0]?.title ? result.map((c) => c.title) : result);
        } catch (e) {
            results.push(e.message);
        }
    }
    process.stdout.write(JSON.stringify([results, calls]));
    process.exit(0);
})();
"""

FAMILY, SECRET = "1-2@g.us", "3-4@g.us"


def _extras(*script, mode=""):
    result = subprocess.run(
        [NODE, "-e", EXTRAS_HELPER, str(PACKAGE_DIR / "pageBridge.js"), mode, json.dumps(script)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    return json.loads(result.stdout)


def test_a_poll_can_end_and_hide_who_voted():
    assert _extras(["sendPoll", FAMILY, "Makan?", ["a", "b"], True, 5000, True]) == [
        [True],
        [["Makan?", 5000, True]],
    ]


def test_a_poll_is_not_sent_without_what_was_asked_for():
    asked = ["sendPoll", FAMILY, "Makan?", ["a", "b"], True]
    assert _extras([*asked, 5000, False], [*asked, 0, True], mode="off") == [["pollOptionOff"] * 2, []]
    assert _extras([*asked, 0, False], mode="off") == [[True], [["Makan?", None, None]]]


def test_nobody_votes_in_a_poll_that_has_ended():
    assert _extras(["vote", "poll", [0]], mode="ended") == [["pollEnded"], []]


def test_locked_chats_open_only_with_the_code():
    results, _calls = _extras(
        ["chats", {}],
        ["chats", {"locked": True}],
        ["chatState", SECRET],
        # The code is used as it was typed, spaces included.
        ["unlockChats", "rahasia"],
        ["chats", {"locked": True}],
        ["unlockChats", "rahasia "],
        ["chats", {}],
        ["lockChats"],
        ["chats", {"locked": True}],
        ["chatState", SECRET],
    )
    assert results == [
        ["Keluarga"], [], "chatLocked", "lockWrongCode", [], ["Rahasia"], ["Keluarga"], True, [], "chatLocked",
    ]  # fmt: skip


def test_locking_a_chat_needs_the_code_and_opens_none():
    assert _extras(
        ["setChatLocked", FAMILY, True, "salah"],
        ["setChatLocked", FAMILY, True, "rahasia "],
        ["setChatLocked", SECRET, False, "rahasia "],
        ["chatState", SECRET],
    ) == [["lockWrongCode", True, True, "chatLocked"], [["lock", FAMILY], ["unlock", SECRET]]]
    assert _extras(["setChatLocked", FAMILY, True, "x"], ["hasLockCode"], mode="no-code") == [
        ["lockNoCode", False],
        [],
    ]


def test_advanced_privacy_is_changed_where_whatsapp_allows_it():
    assert _extras(["chatPrivacy", FAMILY], ["setChatPrivacy", FAMILY, True], ["chatPrivacy", FAMILY]) == [
        [{"on": False, "why": ""}, True, {"on": True, "why": ""}],
        [["limit", 1]],
    ]


@pytest.mark.parametrize(
    ("mode", "why"), [("off", "phoneOnly"), ("not-admin", "admins"), ("not-here", "notHere")]
)
def test_advanced_privacy_says_why_it_cannot_be_changed(mode, why):
    assert _extras(["chatPrivacy", FAMILY], ["setChatPrivacy", FAMILY, True], mode=mode) == [
        [{"on": False, "why": why}, "privacyFailed"],
        [],
    ]


def test_the_users_member_tag_is_set_and_removed():
    assert _extras(["setMyTag", FAMILY, " Bendahara "], ["setMyTag", FAMILY, ""]) == [
        [True, True],
        [
            [FAMILY, "member_label", "Bendahara"],
            ["shown", "Bendahara"],
            [FAMILY, "member_label", ""],
            ["shown", ""],
        ],
    ]


def test_a_tag_whatsapp_would_refuse_is_not_sent():
    assert _extras(["setMyTag", FAMILY, "x"], ["setMyTag", FAMILY, "x" * 31]) == [["tagBad"] * 2, []]
    assert _extras(["setMyTag", FAMILY, "Bendahara"], mode="off") == [["tagOff"], []]


def test_a_tag_that_was_not_sent_is_not_shown():
    results, calls = _extras(["setMyTag", FAMILY, "Bendahara"], mode="refused")
    assert results[0].startswith("sendFailed")
    assert ["shown", "Bendahara"] not in calls


def test_a_gif_is_found_and_sent():
    assert _extras(["findGifs", " "], ["findGifs", "kucing"], ["sendGif", FAMILY, "g1"]) == [
        [[{"id": "g1", "name": "Kucing"}, {"id": "g2", "name": ""}]] * 2 + [True],
        [["search", "TRENDING"], ["search", "kucing"], [FAMILY, "video/mp4", 4, True, "from giphy"]],
    ]


def test_gifs_that_cannot_be_reached_are_said():
    assert _extras(["findGifs", "x"], mode="no-gifs")[0] == ["gifFailed"]
    assert _extras(["findGifs", "x"], ["sendGif", FAMILY, "g1"], mode="gone")[0][1] == "gifFailed"
    assert _extras(["sendGif", FAMILY, "unknown"])[0] == ["gifFailed"]


LOCKED_MESSAGE_HELPER = r"""
const fs = require("fs");
const source = fs.readFileSync(process.argv[1], "utf8").replace(/\r\n/g, "\n");
const start = source.indexOf("\tfunction emitMessage(");
const body = source.slice(start, source.indexOf("\n\t}\n", start) + 4);
const f = new Function("isShut", "emit", "msgId", "messageTime", "isRegularMessage", "isGroupChat", "isMutedChat",
    body + "; return emitMessage;");
const message = { id: { id: "m" }, type: "chat", body: "halo", author: "Budi" };
const chat = { id: { _serialized: "3-4@g.us" }, formattedTitle: "Rahasia" };
f(() => true, (event) => process.stdout.write(JSON.stringify(event)), () => "m", () => 5, () => true, () => true,
    () => false)(message, chat);
"""


def test_a_new_message_in_a_locked_chat_tells_nothing_of_it():
    result = subprocess.run(
        [NODE, "-e", LOCKED_MESSAGE_HELPER, str(PACKAGE_DIR / "pageBridge.js")],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
    )
    assert json.loads(result.stdout)["chat"]["locked"]
    for word in ("halo", "Budi", "Rahasia"):
        assert word not in result.stdout


def test_a_scheduled_message_leaves_a_notice_of_the_users_own():
    # Not new to WhatsApp when it comes, and in a chat with one person.
    helper = (
        TIMELINE_HELPER.replace("test@g.us", "1@c.us")
        .replace('server: "g.us"', 'server: "c.us"')
        .replace(
            'listeners.get("add")(departure);',
            'for (const subtype of ["scheduled_message_created", "scheduled_message_deleted"])'
            ' listeners.get("add")(record(subtype, "notification", Date.now() / 1000, { subtype }));',
        )
    )
    result = subprocess.run(
        [NODE, "-e", helper, str(PACKAGE_DIR / "pageBridge.js"), "false"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    notices = json.loads(result.stdout)["notices"]
    assert [(n["type"], n["notice"], n["byMe"]) for n in notices] == [
        ("schedule_notice", "created", True),
        ("schedule_notice", "deleted", True),
    ]


def test_a_pinned_message_is_a_line_in_whatsapps_words():
    helper = TIMELINE_HELPER.replace(
        "throw new Error(",
        'if (name === "WAWebFormatMsgText")'
        ' return ({ msg }) => (msg.type === "pinned_message" ? "Budi pinned a message" : ""); throw new Error(',
        1,
    )
    result = subprocess.run(
        [NODE, "-e", helper, str(PACKAGE_DIR / "pageBridge.js"), "false"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=True,
        timeout=10,
    )
    lines = [n for n in json.loads(result.stdout)["notices"] if n["type"] == "chat_line"]
    assert [line["text"] for line in lines] == ["Budi pinned a message"]
