import time

import pytest
from whatsAppAccess import messageText

NOW = time.mktime((2026, 11, 8, 10, 0, 0, 0, 0, -1))
TODAY_0815 = time.mktime((2026, 11, 8, 8, 15, 0, 0, 0, -1))
YESTERDAY_2130 = time.mktime((2026, 11, 7, 21, 30, 0, 0, 0, -1))


def test_duration():
    assert messageText.duration(8.4) == "8 sec"
    assert messageText.duration(65) == "1 min 5 sec"


def test_group_member_about_stays_in_the_same_row():
    assert messageText.groupMemberLine("Ayşe, admin", "İlk satır\r\nİkinci satır\tson") == (
        "Ayşe, admin, About: İlk satır İkinci satır son"
    )
    assert messageText.groupMemberLine("Ayşe\nKaya", " \n ") == "Ayşe Kaya"
    assert messageText.memberAboutLine("İlk satır\nİkinci satır") == "About: İlk satır İkinci satır"


PEOPLE = [{"id": "1", "name": "Alfian"}, {"id": "2", "name": "Budi", "pushname": "Sam"}]


@pytest.mark.parametrize(
    ("typed", "offered"),
    [
        ("", ["@all", "1", "2"]),
        ("all", ["@all"]),
        ("everyone", ["@all"]),
        # Half typed, it may well be someone's name: people come first, so nobody mentions all by habit.
        ("al", ["1", "@all"]),
        ("sam", ["2"]),
        ("zz", []),
    ],
)
def test_all_is_offered_among_the_people_to_mention(typed, offered):
    assert [p["id"] for p in messageText.mentionMatches(PEOPLE, typed, True, 20)] == offered
    withoutAll = [personId for personId in offered if personId != "@all"]
    assert [p["id"] for p in messageText.mentionMatches(PEOPLE, typed, False, 20)] == withoutAll


def test_all_keeps_its_place_when_many_people_match():
    many = [{"id": str(n), "name": f"Al {n}"} for n in range(30)]
    for typed, place in (("", 0), ("al", 19)):
        offered = messageText.mentionMatches(many, typed, True, 20)
        assert len(offered) == 20
        assert offered[place]["id"] == messageText.EVERYONE_ID
    # What it writes is what WhatsApp looks for in the text, in every language.
    assert messageText.mentionText(offered[place]) == "all"


def test_the_profile_about_is_one_line():
    assert messageText.oneLineAbout("Busy\r\nat work ") == "Busy at work"
    assert messageText.oneLineAbout(None) == ""


def test_profile_failure_says_what_failed_and_that_the_rest_was_saved():
    assert messageText.profileFailureText(["about"], 3) == "Could not save your About. The rest was saved."
    assert messageText.profileFailureText(["name", "photo"], 2) == (
        "Could not save your name. Could not change your profile photo."
    )


@pytest.mark.parametrize(
    ("name", "query"),
    [("IŞIK", "ışık"), ("İPEK", "ipek"), ("I\u0307PEK", "ipek"), ("MIKE", "mike")],
)
def test_name_search_handles_turkish_i_and_preserves_english_matches(name, query):
    assert messageText.nameSearchKey(name) == messageText.nameSearchKey(query)


def test_group_departure_is_read_as_a_notice_without_a_sender_prefix():
    notice = {"type": "group_departure", "t": TODAY_0815, "sender": "Işık"}
    assert messageText.messageLine(notice, isGroup=True, now=NOW) == "Işık left the group, 08:15"
    assert messageText.content({"type": "group_departure"}) == "A member left the group"


def test_a_change_to_a_group_is_a_notice_and_not_a_message():
    notice = {"type": "group_notice", "notice": "description", "t": TODAY_0815, "byMe": True}
    assert (
        messageText.messageLine(notice, isGroup=True, now=NOW) == "You changed the group description, 08:15"
    )
    assert messageText.isChatNotice(notice)
    assert messageText.firstUnreadId([{"id": "chat", "type": "chat"}, {"id": "n", **notice}], 1) == "chat"


def test_call_logs_and_group_departures_do_not_move_the_first_unread_message():
    history = [
        {"id": "chat", "type": "chat"},
        {"id": "call", "type": "call_log"},
        {"id": "leave", "type": "group_departure"},
    ]
    assert messageText.firstUnreadId(history, 1) == "chat"
    assert messageText.firstUnreadId(history[1:], 1) is None


def test_times():
    assert messageText.timeText(TODAY_0815, NOW) == "08:15"
    assert messageText.timeText(YESTERDAY_2130, NOW) == "yesterday 21:30"
    assert messageText.timeText(time.mktime((2026, 10, 1, 9, 5, 0, 0, 0, -1)), NOW) == "01/10/2026 09:05"


def test_personal_chat_message_names_the_contact():
    message = {"type": "chat", "text": "Halo", "t": TODAY_0815, "sender": "Budi"}
    assert messageText.messageLine(message, isGroup=False, now=NOW) == "Budi: Halo, 08:15"


def test_an_edited_message_says_so():
    message = {"type": "chat", "text": "Halo semua", "t": TODAY_0815, "sender": "Budi", "edited": True}
    assert messageText.messageLine(message, isGroup=False, now=NOW) == "Budi: Halo semua, edited, 08:15"


def test_own_message_says_you_and_its_state():
    message = {"type": "chat", "text": "Siap", "t": TODAY_0815, "fromMe": True, "ack": 3}
    assert messageText.messageLine(message, isGroup=False, now=NOW) == "You: Siap, 08:15, read"


def test_group_voice_message_with_reply_and_forward():
    message = {
        "type": "ptt",
        "duration": 8,
        "sender": "Dimas",
        "t": TODAY_0815,
        "isForwarded": True,
        "quoted": {"text": "Ada yang tahu cara pasang add-on?", "type": "chat", "sender": "Anas"},
    }
    assert messageText.messageLine(message, isGroup=True, now=NOW) == (
        'Dimas: Voice message, 8 sec, quoting Anas: "Ada yang tahu cara pasang add-on?", forwarded, 08:15'
    )


def test_media_shows_caption_not_thumbnail():
    assert messageText.content({"type": "image", "caption": "Pemandangan"}) == "Photo: Pemandangan"
    assert messageText.content({"type": "document", "filename": "laporan.pdf"}) == "Document laporan.pdf"


def test_chat_line():
    chat = {
        "title": "KartunetClub",
        "isGroup": True,
        "unread": 291,
        "muted": True,
        "last": {"type": "chat", "text": "Selamat pagi   semua", "sender": "Dimas", "t": TODAY_0815},
    }
    assert messageText.chatLine(chat, now=NOW) == (
        "KartunetClub, 291 unread, muted, Dimas: Selamat pagi semua, 08:15"
    )


@pytest.mark.parametrize(
    ("count", "seen", "status_notice"),
    [(1, False, "1 status update, unseen, "), (3, False, "3 status updates, unseen, "), (1, True, "")],
)
def test_chat_line_says_status_after_the_contact_name_only_while_any_are_unseen(count, seen, status_notice):
    chat = {
        "title": "Ayşe",
        "status": {"count": count, "seen": seen},
        "unread": 2,
        "last": {"type": "chat", "text": "Merhaba", "t": TODAY_0815},
    }
    assert messageText.chatLine(chat, now=NOW) == f"Ayşe, {status_notice}2 unread, Merhaba, 08:15"


def test_long_previews_are_shortened():
    chat = {"title": "A", "last": {"type": "chat", "text": "x" * 500, "t": 0}}
    line = messageText.chatLine(chat, now=NOW)
    assert len(line) < 140
    assert line.endswith("…")


def test_announcements():
    message = {"type": "chat", "text": "Halo", "sender": "Budi"}
    assert (
        messageText.announcement(message, "Budi", isGroup=False, inOpenChat=False)
        == "New message from Budi: Halo"
    )
    assert messageText.announcement(message, "Budi", isGroup=False, inOpenChat=True) == "Budi: Halo"
    assert messageText.announcement(message, "Tim", isGroup=True, inOpenChat=True) == "Budi: Halo"
    assert messageText.announcement(message, "Tim", isGroup=True, inOpenChat=False) == (
        "New message in Tim from Budi: Halo"
    )


def test_the_open_chat_says_the_message_even_when_content_is_off():
    message = {"type": "chat", "text": "Halo", "sender": "Claude"}
    assert (
        messageText.announcement(message, "Claude", isGroup=False, inOpenChat=True, withContent=False)
        == "Claude: Halo"
    )
    assert (
        messageText.announcement(message, "Claude", isGroup=False, inOpenChat=False, withContent=False)
        == "New message from Claude"
    )


def test_the_window_title_names_the_chat_without_a_phone_number():
    assert messageText.windowTitleName("Qisti") == "Qisti"
    stranger = "~Prima Agus Setiyawan (not a contact)"
    assert messageText.windowTitleName("+6285640306004 ~Prima Agus Setiyawan") == stranger
    assert messageText.windowTitleName("~Prima Agus Setiyawan") == stranger
    assert messageText.windowTitleName("+6285640306004") == "+6285640306004"
    assert messageText.windowTitleName("Tim ~Kreatif") == "Tim ~Kreatif"


def test_a_deleted_message_is_said_deleted_once():
    deleted = {"type": "revoked", "text": "This message was deleted", "sender": "~Ali"}
    assert messageText.content(deleted) == "This message was deleted"
    chat = {"title": "VoiceOver Accessibility", "isGroup": True, "last": deleted}
    assert messageText.chatLine(chat).count("This message was deleted") == 1


def test_messages_read_together_are_said_once():
    assert messageText.acksText([3, 3, 3, 3, 3]) == "read"
    assert messageText.acksText([2, 3]) == "read"
    assert messageText.acksText([2]) == "delivered"
    assert messageText.acksText([]) == ""


def test_reply_to_own_message_says_you():
    message = {
        "type": "chat",
        "text": "Oke",
        "sender": "Anas",
        "t": TODAY_0815,
        "quoted": {"text": "Jadi?", "fromMe": True},
    }
    assert messageText.messageLine(message, isGroup=True, now=NOW) == 'Anas: Oke, quoting You: "Jadi?", 08:15'


def test_presence_of_a_person():
    assert messageText.presenceText({"kind": "user", "state": "typing"}) == "typing…"
    assert messageText.presenceText({"kind": "user", "state": "recording"}) == "recording audio…"
    assert messageText.presenceText({"kind": "user", "state": "online"}) == "online"
    seen = {"kind": "user", "state": "offline", "lastSeen": TODAY_0815}
    assert messageText.presenceText(seen, now=NOW) == "last seen 08:15"
    assert messageText.presenceText({"kind": "user", "state": "offline", "lastSeen": None}) == "no info"


def test_presence_in_a_group():
    group = {"kind": "group", "typing": ["Anas", "Budi"], "recording": ["Citra"]}
    assert messageText.presenceText(group) == "Anas and Budi typing…, Citra recording audio…"
    assert messageText.presenceText({"kind": "group", "typing": [], "recording": []}) == ""


def test_only_typing_and_recording_are_read_out_as_they_happen():
    assert messageText.isActivity({"kind": "user", "state": "typing"})
    assert not messageText.isActivity({"kind": "user", "state": "online"})
    assert messageText.isActivity({"kind": "group", "typing": ["Anas"], "recording": []})
    assert not messageText.isActivity(None)


def test_poll_in_the_message_list():
    message = {"type": "poll_creation", "text": "Teknis relawan", "poll": {"options": 4, "votes": 22}}
    assert messageText.content(message) == "Poll: Teknis relawan, 4 options, 22 voted"


def test_file_kinds_follow_whatsapps_attach_menu():
    assert messageText.fileKind(r"C:\foto\Liburan.JPG") == "photo"
    assert messageText.fileKind("klip.mp4") == "video"
    assert messageText.fileKind("lagu.mp3") == "audio"
    for name in ("app.apk", "setup.exe", "laporan.pdf", "arsip.zip", "README"):
        assert messageText.fileKind(name) == "document"


def test_reactions_are_shown_with_the_users_own():
    message = {
        "type": "chat",
        "text": "Oke",
        "sender": "Anas",
        "t": TODAY_0815,
        "reactions": [
            {"emoji": "\U0001f44d", "count": 2, "mine": True},
            {"emoji": "\u2764\ufe0f", "count": 1},
        ],
    }
    assert messageText.messageLine(message, isGroup=True, now=NOW) == (
        "Anas: Oke, reactions: \U0001f44d 2, \u2764\ufe0f 1, yours \U0001f44d, 08:15"
    )
    message["reactions"] = [{"emoji": "\U0001f602", "count": 3}]
    assert "reactions: \U0001f602 3, 08:15" in messageText.messageLine(message, isGroup=True, now=NOW)


def test_links_in_a_message():
    text = "Lihat https://infiartt.com/blog, dan www.nvaccess.org. Juga https://infiartt.com/blog lagi."
    assert messageText.linksIn(text) == ["https://infiartt.com/blog", "www.nvaccess.org"]
    assert messageText.linksIn("tanpa tautan") == []


def test_message_info_in_a_group():
    # receiptLines compares with the real clock, so this message was sent today.
    today = time.mktime(time.localtime()[:3] + (8, 15, 0, 0, 0, -1))
    receipts = {
        "t": today,
        "read": [{"name": "Anas", "t": today}],
        "delivered": [{"name": "Rexya", "t": today}],
        "played": [],
        "readRemaining": 6,
        "deliveryRemaining": 1,
    }
    assert messageText.receiptLines(receipts, isGroup=True) == [
        "Sent 08:15",
        "Read by: Anas 08:15",
        "Delivered to: Rexya 08:15",
        "Not read yet by 6",
        "Not delivered yet to 1",
    ]


def test_first_unread_message_skips_the_users_own():
    messages = [
        {"id": "a"},
        {"id": "b"},
        {"id": "mine", "fromMe": True},
        {"id": "c"},
        {"id": "d"},
    ]
    assert messageText.firstUnreadId(messages, 0) is None
    assert messageText.firstUnreadId(messages, 2) == "c"
    assert messageText.firstUnreadId(messages, 3) == "b"
    assert messageText.firstUnreadId(messages, 50) == "a"


def test_status_list_and_viewer():
    person = {
        "name": "moon",
        "unread": 2,
        "items": [
            {"type": "video", "caption": "pantai", "t": TODAY_0815},
            {"type": "chat", "text": "selamat pagi", "t": TODAY_0815},
        ],
    }
    assert messageText.statusLine(person, now=NOW) == "moon, 2 new, 08:15"
    assert messageText.statusItemText(person, 1, now=NOW) == "moon, 2 of 2, 08:15, selamat pagi"
    assert messageText.statusItemText(person, 0, now=NOW) == "moon, 1 of 2, 08:15, Video: pantai"


def test_recent_calls():
    assert messageText.callLogLine({"name": "Rafli", "duration": 15, "t": TODAY_0815}, now=NOW) == (
        "Rafli, incoming voice call, 15 sec, 08:15"
    )
    assert messageText.callLogLine(
        {"name": "Qisti", "missed": True, "video": True, "t": TODAY_0815}, now=NOW
    ) == ("Qisti, missed video call, 08:15")
    assert messageText.callLogLine({"name": "Anas", "outgoing": True, "t": TODAY_0815}, now=NOW) == (
        "Anas, outgoing voice call, 08:15"
    )


def test_several_messages_are_copied_as_whatsapp_does():
    messages = [
        {"type": "chat", "text": "Gimana?", "sender": "Rexya", "t": TODAY_0815},
        {"type": "chat", "text": "Oke", "fromMe": True, "t": TODAY_0815},
        {"type": "ptt", "duration": 8, "sender": "Rexya", "t": TODAY_0815},
    ]
    assert messageText.copiedText(messages) == (
        "[08:15, 8/11/2026] Rexya: Gimana?\n[08:15, 8/11/2026] You: Oke\n[08:15, 8/11/2026] Rexya: Voice message, 8 sec"
    )


def test_notices_are_read_in_whatsapps_words():
    notice = {"type": "gp2", "text": "Anas added Qisti"}
    assert messageText.content(notice) == "Anas added Qisti"
    assert messageText.content({"type": "gp2"}) == "Message of type gp2"


def test_view_once_says_to_open_it_on_the_phone():
    message = {"type": "image", "viewOnce": True}
    assert messageText.content(message) == "View once, open it on your phone: Photo"


def test_event_details_list_who_answered():
    event = {
        "name": "Rapat Relawan",
        "start": TODAY_0815,
        "location": "Aula",
        "going": ["Anas", "Qisti"],
        "maybe": [],
        "notGoing": ["Rexya"],
    }
    lines = messageText.eventText(event).split("\n")
    assert lines[0] == "Rapat Relawan"
    assert "Location: Aula" in lines
    assert "Going (2): Anas, Qisti" in lines
    assert "Not going (1): Rexya" in lines
    assert not any(line.startswith("Maybe") for line in lines)


def test_messages_from_several_chats_name_the_chat_once():
    personal = {"type": "chat", "text": "Halo", "sender": "Gwen", "chatTitle": "Gwen", "t": TODAY_0815}
    group = {"type": "chat", "text": "Halo", "sender": "Anas", "chatTitle": "Relawan", "t": TODAY_0815}
    assert messageText.messageInChat(personal, now=NOW).startswith("Gwen: Halo")
    assert messageText.messageInChat(group, now=NOW).startswith("Relawan: Anas: Halo")


def test_chats_with_disappearing_messages_say_so():
    chat = {"title": "Rafli", "disappearing": 604800}
    assert messageText.chatLine(chat) == "Rafli, disappearing messages, 7 days"
    assert messageText.disappearingText(86400) == "disappearing messages, 1 day"
    assert messageText.disappearingText(7776000) == "disappearing messages, 90 days"


def test_group_call_people_and_changes():
    before = [
        {"id": "1", "name": "Anas", "connected": True},
        {"id": "2", "name": "Qisti", "connected": False},
        {"id": "3", "name": "Rexya", "connected": True},
    ]
    after = [
        {"id": "1", "name": "Anas", "connected": True, "hand": True},
        {"id": "2", "name": "Qisti", "connected": True, "muted": True},
        {"id": "3", "name": "Rexya", "connected": False},
    ]
    assert messageText.callChanges(before, after) == [
        ("hand", "Anas"),
        ("joined", "Qisti"),
        ("left", "Rexya"),
    ]
    assert messageText.participantLine(after[0]) == "Anas, hand raised"
    assert messageText.participantLine(after[1]) == "Qisti, muted"
    assert messageText.participantLine(after[2]) == "Rexya, not joined"


def test_group_call_reactions_are_noticed_once():
    before = [{"id": "1", "name": "Anas", "connected": True, "reaction": ""}]
    after = [{"id": "1", "name": "Anas", "connected": True, "reaction": "👍"}]
    assert messageText.callChanges(before, after) == [("reaction", "Anas 👍")]
    assert messageText.callChanges(after, after) == []


def test_ongoing_group_calls_offer_to_join():
    assert messageText.callLogLine({"name": "Relawan", "ongoing": True}) == "Relawan, call in progress, join"
    assert messageText.callLogLine({"name": "Relawan", "ongoing": True, "joined": True}) == (
        "Relawan, call in progress, you are in it"
    )
    assert messageText.chatLine({"title": "Relawan", "ongoingCall": True}) == "Relawan, call in progress"


def test_replies_say_what_they_quote():
    reply = {
        "type": "chat",
        "text": "hello",
        "fromMe": True,
        "t": TODAY_0815,
        "quoted": {"type": "chat", "text": "a", "fromMe": True},
    }
    assert 'quoting You: "a"' in messageText.messageLine(reply, False, now=NOW)


def test_formatting_marks_are_not_read():
    assert messageText.plainText("*PENTING* besok _jam 8_") == "PENTING besok jam 8"
    assert messageText.plainText("~salah~ benar, ```kode```, `x = 1`") == "salah benar, kode, x = 1"
    assert messageText.plainText("*_tebal miring_*") == "tebal miring"


def test_marks_that_are_not_formatting_stay():
    for text in ("2*3*4", "snake_case_name", "a * b * c", "harga 5*", "* poin", "_ awal", "**", "a__b"):
        assert messageText.plainText(text) == text


def test_formatting_ends_at_the_line():
    assert messageText.plainText("*satu\ndua*") == "*satu\ndua*"


def test_a_formatted_message_is_read_without_marks():
    message = {"type": "chat", "text": "*Rapat* jam 9", "t": TODAY_0815, "sender": "Budi"}
    assert messageText.messageLine(message, isGroup=False, now=NOW) == "Budi: Rapat jam 9, 08:15"


def test_polls_whatsapp_would_refuse_are_caught_first():
    assert messageText.pollProblem("Makan?", ["Nasi", "Mie"]) == ""
    assert "two options" in messageText.pollProblem("Makan?", ["Nasi"])
    assert "at most 12" in messageText.pollProblem("Makan?", [str(n) for n in range(13)])
    assert messageText.pollProblem("Makan?", [str(n) for n in range(12)]) == ""
    assert "the same" in messageText.pollProblem("Makan?", ["Nasi", "nasi"])
    assert "255 characters" in messageText.pollProblem("x" * 256, ["a", "b"])
    assert "100 characters" in messageText.pollProblem("Makan?", ["a", "b" * 101])


def test_chats_marked_unread_say_so_and_count_as_unread():
    chat = {"title": "Budi", "unread": 0, "markedUnread": True, "last": None}
    assert messageText.chatLine(chat, now=NOW) == "Budi, marked unread"
    assert messageText.isUnread(chat)
    assert messageText.isUnread({"unread": 2})
    assert not messageText.isUnread({"unread": 0, "markedUnread": False})


@pytest.mark.parametrize(
    "link",
    [
        "https://chat.whatsapp.com/AbCdEfGhIjKlMnOpQrStUv",
        "chat.whatsapp.com/invite/AbCdEfGhIjKlMnOpQrStUv",
        "https://whatsapp.com/channel/0029VaAbCdEfGhIjKlMnOp12",
        "https://www.whatsapp.com/channel/0029VaAbCdEfGhIjKlMnOp12",
        "https://call.whatsapp.com/voice/AbCdEfGhIjKlMnOpQr",
        "https://wa.me/6281234567890?text=halo",
        "wa.me/6281234567890",
        "https://api.whatsapp.com/send?phone=6281234567890",
    ],
)
def test_whatsapp_links_open_in_the_addon(link):
    assert messageText.isWhatsAppLink(link)


@pytest.mark.parametrize(
    "link",
    [
        "https://example.com/chat.whatsapp.com/AbCd",
        "https://chat.whatsapp.com.example.com/AbCd",
        "https://www.whatsapp.com/download",
        "https://web.whatsapp.com/",
        "https://infiartt.com",
    ],
)
def test_other_links_open_in_the_browser(link):
    assert not messageText.isWhatsAppLink(link)


def test_community_announcements_say_how_many_replies():
    message = {"type": "chat", "text": "Rapat besok", "sender": "Admin", "t": TODAY_0815, "replies": 13}
    assert messageText.messageLine(message, isGroup=True, now=NOW) == "Admin: Rapat besok, 13 replies, 08:15"
    assert messageText.repliesText(1) == "1 reply"


def test_chats_where_the_user_cannot_send_say_why():
    assert "Only admins" in messageText.cannotSendText({"isGroup": True, "canSend": False})
    assert "replies" in messageText.cannotSendText({"isGroup": True, "announcementGroup": True})
    assert "no longer a member" in messageText.cannotSendText({"isGroup": True, "left": True})
    assert "channel" in messageText.cannotSendText({"isChannel": True})


def test_photos_are_described_with_the_users_own_question_or_the_default():
    assert messageText.describeQuestion("  Apa ini?  ") == "Apa ini?"
    assert messageText.describeQuestion("") == messageText.defaultDescribeQuestion()
    assert messageText.describeQuestion("   ") == messageText.defaultDescribeQuestion()


def test_a_long_message_full_of_marks_is_handled_at_once():
    import time

    # A stranger's message like this froze NVDA for over a minute: the formatting took time growing with
    # the square of its length.
    for unit in (".*a", "._a", ".~a", ".`a"):
        start = time.monotonic()
        messageText.plainText(unit * 20000)
        assert time.monotonic() - start < 1
    assert messageText.plainText("*bold* and _italic_ in 2*3*4") == "bold and italic in 2*3*4"


def test_a_time_out_of_any_calendar_is_left_out_rather_than_failing():
    for bad in (-1, 10**12, 10**20, "soon"):
        assert messageText.timeText(bad) == ""


def test_a_very_long_message_is_cut_when_read_out_as_it_arrives():
    message = {"type": "chat", "text": "a" * 50000, "fromMe": False, "sender": "Budi"}
    said = messageText.announcement(message, "Budi", False, False)
    assert len(said) < messageText.ANNOUNCE_CHARS + 200
    assert said.endswith("the rest is in the chat")


def test_the_window_title_says_how_many_chats_are_unread():
    assert messageText.withUnreadCount("WhatsApp", 5) == "(5) WhatsApp"
    assert messageText.withUnreadCount("Budi - WhatsApp", 1) == "(1) Budi - WhatsApp"
    assert messageText.withUnreadCount("WhatsApp", 0) == "WhatsApp"


def test_the_check_of_what_works_names_broken_features_first():
    text = messageText.featureCheckText(
        [
            ["profile", "WAWebStatusContactAction", "", "notFound"],
            ["meWid", "WAWebUserPrefsMeUser.getMeUserOrThrow", "getMeUserOrThrow", "missing"],
            ["callState", "WAWebCallCollection.activeCall", "", "ok"],
        ]
    )
    lines = text.splitlines()
    assert lines[0] == "1 features do not work: WhatsApp changed what they use."
    assert lines[1] == "Still there: 1 of 3."
    assert "me wid: WAWebUserPrefsMeUser.getMeUserOrThrow" in lines
    assert "profile: WAWebStatusContactAction" in lines


def test_the_check_of_what_works_says_when_nothing_is_broken():
    text = messageText.featureCheckText([["joinCallLink", "WAWebVoipStartCall", "", "ok"]])
    assert text.splitlines()[0] == "Nothing found broken. 1 things checked."
    assert messageText.featureName("joinCallLink") == "join call link"


def test_an_issue_about_the_check_has_versions_and_only_whatsapp_code_names():
    check = {
        "version": "2.3000.1",
        "results": [
            ["meWid", "WAWebUserPrefsMeUser.getMeUserOrThrow", "getMeUserOrThrow", "missing"],
            ["profile", "WAWebStatusContactAction", "", "notFound"],
            ["chats", "WAWebCollections.Chat", "", "ok"],
        ],
    }
    title, body = messageText.featureIssue(check, "0.7.0", "2026.3", "Brave")
    assert title == "WhatsApp changed: me wid"
    assert "- WhatsApp Web: 2.3000.1" in body
    assert "- NVDA: 2026.3" in body
    assert "- meWid: WAWebUserPrefsMeUser.getMeUserOrThrow" in body
    assert "profile" in body
    assert "chats" not in body


@pytest.mark.parametrize(
    ("typed", "number"),
    [
        ("+64 21-123 4567", "64211234567"),
        ("(62) 812.3456", "628123456"),
        ("12345", ""),
        ("Andi 0812345678", ""),
        ("", ""),
    ],
)
def test_phone_numbers_are_told_from_names(typed, number):
    assert messageText.phoneNumberIn(typed) == number


NEW_CHAT_CONTACTS = [
    {"id": "62812345678@c.us", "number": "62812345678", "title": "Andi"},
    {"id": "900@lid", "number": "", "title": "Budi"},
]


def test_new_chat_offers_a_number_that_is_no_contacts():
    shown = messageText.newChatMatches(NEW_CHAT_CONTACTS, "+64 21 123 4567")
    assert shown == [{"id": "", "number": "64211234567", "title": "+64211234567, not in contacts"}]


def test_new_chat_lists_the_contact_with_the_number_typed_instead():
    assert messageText.newChatMatches(NEW_CHAT_CONTACTS, "62812345678") == NEW_CHAT_CONTACTS[:1]


def test_new_chat_finds_contacts_by_name_and_part_of_their_number():
    assert messageText.newChatMatches(NEW_CHAT_CONTACTS, "bud") == NEW_CHAT_CONTACTS[1:]
    assert messageText.newChatMatches(NEW_CHAT_CONTACTS, "812") == NEW_CHAT_CONTACTS[:1]
    assert messageText.newChatMatches(NEW_CHAT_CONTACTS, "") == NEW_CHAT_CONTACTS


@pytest.mark.parametrize(
    ("text", "links"),
    [
        ("look https://youtu.be/jNQXAC9IVRw!", ["https://youtu.be/jNQXAC9IVRw"]),
        ("https://vm.tiktok.com/ZMabc/ lol", ["https://vm.tiktok.com/ZMabc/"]),
        ("www.youtube.com/watch?v=1", ["https://www.youtube.com/watch?v=1"]),
        # Every video link, in order, without the links to other sites.
        (
            "https://vt.tiktok.com/A then www.nvaccess.org then https://youtu.be/B",
            ["https://vt.tiktok.com/A", "https://youtu.be/B"],
        ),
        # Only the sites themselves: not a site whose name ends the same way.
        ("https://notyoutube.com/watch", []),
        ("https://youtube.com.evil.example/x", []),
        ("no links", []),
    ],
)
def test_links_to_videos_are_found(text, links):
    assert messageText.videoLinksIn(text) == links


@pytest.mark.parametrize(
    ("url", "site"),
    [
        ("https://vm.tiktok.com/ZMabc/", "TikTok"),
        ("https://youtu.be/x", "YouTube"),
        ("https://m.youtube.com/watch?v=1", "YouTube"),
        ("https://fb.watch/abc", "Facebook"),
        ("https://twitter.com/a/status/1", "X"),
        ("https://www.nvaccess.org", ""),
        ("ftp://youtube.com/x", ""),
    ],
)
def test_video_sites_are_named(url, site):
    assert messageText.videoSiteName(url) == site


SEARCHED = [
    {"id": "1", "type": "chat", "text": "Ayo makan İstanbul'da"},
    {"id": "2", "type": "image", "caption": "Beach"},
    {"id": "3", "type": "document", "filename": "Invoice.pdf"},
    {"id": "4", "type": "chat", "text": "watch https://youtu.be/x"},
    {"id": "5", "type": "ptt"},
    {"id": "6", "type": "call_log", "text": "Missed call"},
    {"id": "7", "type": "poll_creation", "text": "Lunch?"},
]


@pytest.mark.parametrize(
    ("query", "kind", "found"),
    [
        ("", "photos", ["2"]),
        ("", "documents", ["3"]),
        ("", "links", ["4"]),
        ("", "audio", ["5"]),
        ("", "polls", ["7"]),
        # Text in what a message says, its caption or its file's name, in any case.
        ("invoice", "all", ["3"]),
        ("beach", "photos", ["2"]),
        ("beach", "documents", []),
        ("istanbul", "all", ["1"]),
        # Calls and people leaving are not messages to find.
        ("missed", "all", []),
    ],
)
def test_the_search_in_a_chat_finds_by_kind_and_text(query, kind, found):
    assert [m["id"] for m in SEARCHED if messageText.matchesChatSearch(m, query, kind)] == found


def test_the_chat_search_kinds_have_names():
    assert len(messageText.chatSearchKindNames()) == len(messageText.CHAT_SEARCH_KINDS)


def test_chat_line_counts_only_the_statuses_not_seen_yet():
    # Three seen, then a fourth posted: one is new, not four.
    chat = {"title": "Budi", "status": {"count": 4, "unseen": 1, "seen": False}}
    assert messageText.chatLine(chat).startswith("Budi, 1 status update, unseen")


def test_how_long_a_call_taken_up_again_has_lasted():
    now = 1_800_000_000.0
    assert messageText.callElapsed(now - 125, now) == 125
    # WhatsApp may give milliseconds.
    assert messageText.callElapsed((now - 30) * 1000, now) == 30
    # Not known, or nonsense: counted from now.
    for since in (None, 0, "x", now + 50):
        assert messageText.callElapsed(since, now) == 0
    assert messageText.callElapsed(1, now) == messageText.MAX_CALL_SECONDS


def test_messages_read_again_are_updated_in_place_and_keep_their_order():
    edited = {"id": "2", "t": 20, "text": "old", "aiWriting": True}
    shown = [{"id": "1", "t": 10}, edited, {"id": "4", "t": 40, "text": "came meanwhile"}]
    latest = [{"id": "2", "t": 20, "text": "new"}, {"id": "3", "t": 30}]
    merged = messageText.mergeMessages(shown, latest)
    assert [m["id"] for m in merged] == ["1", "2", "3", "4"]
    # The same object, which may be being edited, without what no longer holds.
    assert merged[1] is edited
    assert edited == {"id": "2", "t": 20, "text": "new"}


def test_messages_read_again_with_nothing_new_stay_as_they_are():
    # Same second: the order they were shown in stays.
    shown = [{"id": "b", "t": 5}, {"id": "a", "t": 5}]
    assert [m["id"] for m in messageText.mergeMessages(shown, [{"id": "a", "t": 5}])] == ["b", "a"]
    assert messageText.mergeMessages(shown, []) == shown


def test_a_changed_community_description_is_a_notice_of_its_own():
    notice = {"type": "group_notice", "notice": "parent_group_description", "t": TODAY_0815}
    byMe = messageText.messageLine({**notice, "byMe": True}, isGroup=True, now=NOW)
    assert byMe == "You changed the community description, 08:15"
    line = messageText.messageLine({**notice, "sender": "Budi"}, isGroup=True, now=NOW)
    assert line == "Budi changed the community description, 08:15"


def test_requests_to_join_are_told_from_other_changes():
    asked = {
        "type": "group_notice",
        "notice": "membership_approval_request",
        "sender": "Budi",
        "t": TODAY_0815,
    }
    assert messageText.isJoinRequest(asked)
    assert not messageText.isJoinRequest({**asked, "notice": "add"})
    assert messageText.announcement(asked, "Family", True, False) == "Family: Budi asked to join the group"
    assert messageText.announcement(asked, "Family", True, True) == "Budi asked to join the group"


def test_a_notice_about_the_user_and_others_names_the_others():
    notice = {"type": "group_notice", "notice": "add", "sender": "Budi", "withMe": True}
    assert messageText.content({**notice, "people": []}) == "Budi added you"
    assert messageText.content({**notice, "people": ["Sari"]}) == "Budi added you, Sari"


def test_the_list_of_requests_says_who_wants_them_added_and_when():
    line = messageText.joinRequestLine({"name": "Sari", "addedBy": "Wati", "t": TODAY_0815}, now=NOW)
    assert line == "Sari, Wati wants to add them, 08:15"


def test_what_came_of_requests_to_join():
    result = {"done": 2, "gone": 1, "failed": ["Sari"], "code": 412}
    assert messageText.joinAnswerText(result, True) == (
        "2 approved, 1 were no longer waiting, not approved, the group is full: Sari"
    )
    assert messageText.joinAnswerText({"done": 1}, False) == "1 declined"
    assert messageText.joinAnswerText({"failed": ["Sari"], "code": 403}, False) == "WhatsApp refused: Sari"


def test_a_link_that_is_no_address_is_no_video():
    assert messageText.videoSiteName("https://[your-site].com/watch") == ""
    assert messageText.videoLinksIn("see https://[your-site].com and https://youtu.be/x") == [
        "https://youtu.be/x"
    ]


def test_a_quoted_voice_message_says_how_long_it_is():
    message = {
        "type": "chat",
        "text": "ok",
        "sender": "Budi",
        "t": TODAY_0815,
        "quoted": {"type": "ptt", "text": "", "duration": 65, "sender": "Sari"},
    }
    line = messageText.messageLine(message, True, now=NOW)
    assert 'quoting Sari: "Voice message, 1 min 5 sec"' in line


def test_scheduled_messages_say_when_and_what():
    message = {"at": NOW + 3600, "failed": False, "type": "chat", "text": "Halo\nBudi"}
    today = time.strftime("%H:%M", time.localtime(NOW + 3600))
    assert messageText.scheduledLine(message, NOW) == f"today at {today}: Halo Budi"
    assert messageText.scheduledWhen(NOW + 86400, NOW).startswith("tomorrow at ")
    message = {"at": NOW + 5 * 86400, "failed": True, "type": "image", "text": ""}
    line = messageText.scheduledLine(message, NOW)
    assert line.startswith("Not scheduled, ") and line.endswith(": photo")
    message = {"at": NOW, "failed": False, "type": "", "text": ""}
    assert messageText.scheduledLine(message, NOW).endswith("message written on another device")


def test_a_message_in_a_locked_chat_names_nobody():
    said = messageText.announcement({"type": "chat"}, "", isGroup=True, inOpenChat=False, isLocked=True)
    assert said == "New message in a locked chat"


def test_a_gif_is_not_called_a_video():
    assert messageText.content({"type": "video", "gif": True}) == "GIF"


def test_scheduling_a_message_is_not_a_message_from_the_other_person():
    line = messageText.messageLine({"type": "schedule_notice", "notice": "created", "t": 0}, isGroup=False)
    assert line.startswith("You scheduled a message")
    deleted = {"type": "schedule_notice", "notice": "deleted"}
    assert messageText.content(deleted) == "You deleted a scheduled message"
    assert messageText.isChatNotice(deleted)


@pytest.mark.parametrize(
    ("kind", "said"),
    [
        ("album", "Photos and videos sent together"),
        ("groups_v4_invite", "Invitation to a group"),
        ("interactive", "Message from a business"),
        ("unknown", "Message that can only be opened on your phone"),
    ],
)
def test_kinds_whatsapp_has_no_words_for_are_named(kind, said):
    assert messageText.content({"type": kind}) == said
    # WhatsApp's own words come first.
    assert messageText.content({"type": kind, "text": "Halo"}) == "Halo"


def test_a_line_about_the_chat_has_no_sender():
    line = messageText.messageLine(
        {"type": "chat_line", "text": "Budi pinned a message", "sender": "Sari"}, False
    )
    assert line.startswith("Budi pinned a message")
