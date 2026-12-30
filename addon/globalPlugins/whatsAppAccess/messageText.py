# WhatsApp Access add-on
# Copyright (C) 2026 InfiArtt
# This file is covered by the GNU General Public License.

"""What NVDA says for chats and messages. Short and most important first, since it is read many times."""

import os
import re
import time
import unicodedata
import urllib.parse

from .localization import gettext as _

PREVIEW_CHARS = 120
QUOTE_CHARS = 50


def nameSearchKey(text: str) -> str:
	"""Fold case for name searches, accepting dotted and dotless I from either keyboard layout."""
	return unicodedata.normalize("NFC", text).casefold().replace("i\u0307", "i").replace("ı", "i")


# "@all" among the people to mention, as pageBridge.js knows it. WhatsApp reads "@all" in every language.
EVERYONE_ID = "@all"


def mentionText(person: dict) -> str:
	"""The name an @mention of this person writes in the message box."""
	return person.get("mention") or person.get("name", "")


def _mentionMatches(person: dict, typed: str) -> bool:
	"""Whether any word of the person's contact name or WhatsApp name starts with what was typed."""
	if not typed:
		return True
	# The name as a mention writes it, without the words saying someone is not a contact.
	name = mentionText(person)
	words = nameSearchKey(f"{name} {person.get('pushname', '')}").split()
	return any(word.startswith(typed) for word in words) or nameSearchKey(name).startswith(typed)


def mentionMatches(people: list[dict], typed: str, withEveryone: bool, limit: int) -> list[dict]:
	"""Who to offer for "@" and what was typed after it, already as nameSearchKey gives it.

	"@all" comes first, but after the people while only part of it is typed: "@al" may well be for Alice.
	"""
	matches = [person for person in people if _mentionMatches(person, typed)][:limit]
	if not withEveryone:
		return matches
	# Translators: What a user may type after "@" to find "@all", besides "all" itself. One word.
	word = _("everyone")
	# Translators: "@all" among the people to mention in a group.
	name = _("all, everyone in the group")
	everyone = {"id": EVERYONE_ID, "name": name, "mention": "all", "pushname": word}
	if typed in ("", "all", nameSearchKey(word)):
		return [everyone, *matches][:limit]
	if _mentionMatches(everyone, typed):
		return [*matches[: limit - 1], everyone]
	return matches


def aboutLine(text: str) -> str:
	# Translators: The About text in a WhatsApp contact's profile.
	return _("About: {text}").format(text=text or "-")


def oneLineAbout(text: str | None) -> str:
	"""An About as the profile dialog's one-line field shows and saves it: line breaks become spaces."""
	return " ".join((text or "").split())


def profileFailureText(failed: list[str], tried: int) -> str:
	"""What could not be saved in the profile ("name", "about", "photo"), and whether the rest was."""
	parts = []
	for part in failed:
		if part == "name":
			# Translators: Reported when saving the user's name in WhatsApp failed.
			parts.append(_("Could not save your name."))
		elif part == "about":
			# Translators: Reported when saving the user's About in WhatsApp failed.
			parts.append(_("Could not save your About."))
		else:
			# Translators: Reported when changing or removing the user's profile photo failed.
			parts.append(_("Could not change your profile photo."))
	if len(failed) < tried:
		# Translators: Said after what could not be saved in the user's profile, when the other changes were.
		parts.append(_("The rest was saved."))
	return " ".join(parts)


def memberAboutLine(text: str | None) -> str:
	if text is None:
		# Translators: Reported when the request for the group member's About fails.
		return _("Could not load About information.")
	text = " ".join(text.split())
	if text:
		return aboutLine(text)
	# Translators: Reported when WhatsApp provides no About text for the group member.
	return _("No About information is available.")


def privacyReason(why: str) -> str:
	"""Why the user cannot change advanced chat privacy here, from pageBridge.js's chatPrivacy."""
	return {
		# Translators: Why advanced chat privacy cannot be changed, as in chats with some businesses.
		"notHere": _("WhatsApp does not offer it in this chat"),
		# Translators: Why advanced chat privacy cannot be changed on this computer.
		"phoneOnly": _("For now WhatsApp only lets you change it on your phone"),
		# Translators: Why advanced chat privacy cannot be changed in a group.
		"admins": _("Only the group's admins can change it"),
		# Translators: Why advanced chat privacy cannot be turned on in a group.
		"ai": _("It cannot be on while an AI is in the group"),
		# Translators: Why advanced chat privacy cannot be turned off on this computer.
		"theirs": _("The other person turned it on. You can turn it off on your phone"),
	}[why]


def groupMemberLine(label: str, about: str) -> str:
	"""Keep the member's name, role and About text in one list row."""
	label = " ".join(label.split())
	text = " ".join(about.split())
	return f"{label}, {aboutLine(text)}" if text else label


def messageTime(message: dict) -> int | float:
	return message.get("t") or 0


def isChatNotice(message: dict) -> bool:
	"""A timeline entry that does not count as an incoming chat message."""
	return message.get("type") == "call_log" or isGroupNotice(message)


def isJoinRequest(message: dict) -> bool:
	"""A line about someone who wants to come into the group, which its admins answer."""
	return message.get("notice") in ("membership_approval_request", "created_membership_requests")


def isGroupNotice(message: dict) -> bool:
	"""A line of WhatsApp's own rather than a message: who came to the group or left, what was changed in it, or
	that the user scheduled a message."""
	return message.get("type") in ("group_departure", "group_notice", "schedule_notice", "chat_line")


def _shorten(text: str, limit: int) -> str:
	text = " ".join(text.split())
	return text if len(text) <= limit else text[: limit - 1].rstrip() + "…"


def duration(seconds: float) -> str:
	seconds = max(0, round(seconds))
	minutes, seconds = divmod(seconds, 60)
	if minutes:
		# Translators: How long a voice message lasts, such as "1 min 5 sec".
		return _("{minutes} min {seconds} sec").format(minutes=minutes, seconds=seconds)
	# Translators: How long a short voice message lasts, such as "8 sec".
	return _("{seconds} sec").format(seconds=seconds)


# A call is not counted as older than this, whatever WhatsApp says of when it began.
MAX_CALL_SECONDS = 24 * 3600


def callElapsed(since: object, now: float) -> float:
	"""How long ago a call began, from WhatsApp's time of its offer (seconds, or milliseconds, since 1970).

	For a call that went on while NVDA restarted, so its length is still said rightly when it ends.
	:return: Seconds, 0 when it is not known.
	"""
	try:
		began = float(since or 0)
	except (TypeError, ValueError):
		return 0.0
	if began <= 0:
		return 0.0
	if began > 1e11:
		began /= 1000
	return min(max(now - began, 0.0), MAX_CALL_SECONDS)


# WhatsApp's formatting: ```monospace```, `code`, *bold*, _italic_ and ~strikethrough~. A mark counts only
# next to text and not inside a word, as in WhatsApp, so 2*3*4, snake_case and "a * b" stay as they are.
# The text between two marks holds no mark of the same kind, so each try stops at the next mark and a long
# message full of marks takes linear time. Before, one message of 30,000 characters such as ".*a.*a…"
# kept NVDA's main thread busy for half a minute each time it was read.
_FORMATTING = [re.compile(r"```(.+?)```", re.DOTALL)] + [
	re.compile(r"(?<![\w{0}]){0}(?=[^\s{0}])([^\n{0}]*[^\s{0}]){0}(?![\w{0}])".format(re.escape(mark)))
	for mark in ("`", "*", "_", "~")
]
# Formatting is taken off this much of a message; the rest, if any, is left as it is.
FORMATTING_CHARS = 10000


def plainText(text: str) -> str:
	"""A message's text without WhatsApp's formatting marks, so they are not read out."""
	head, rest = text[:FORMATTING_CHARS], text[FORMATTING_CHARS:]
	for pattern in _FORMATTING:
		head = pattern.sub(r"\1", head)
	return head + rest


def _groupSetting(kind: str, value: str) -> str:
	"""What a setting of a group is now, or "" for a notice that is not about a setting."""
	isOn = value == "on"
	if kind == "announce":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("only admins can send messages")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("all members can send messages")
	if kind == "restrict":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("only admins can edit the group's info")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("all members can edit the group's info")
	if kind == "member_add_mode":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("all members can add others")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("only admins can add others")
	if kind == "member_link_mode":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("all members can invite with a link")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("only admins can invite with a link")
	if kind == "membership_approval_mode":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("admins approve new members")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("new members need no approval")
	if kind == "member_share_group_history_mode":
		if "admin" in value:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("only admins can send earlier messages to new members")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("all members can send earlier messages to new members")
	if kind == "allow_admin_reports":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("members can report messages to the admins")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("members cannot report messages to the admins")
	if kind == "no_frequently_forwarded":
		if isOn:
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("messages forwarded many times are not allowed")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("messages forwarded many times are allowed")
	if kind == "hidden_group":
		# Translators: A community's group setting, said in its messages after someone changed it.
		return _("the group is hidden in the community")
	if kind == "membership_form":
		# Translators: A group's setting, said in its messages after someone changed the questions people answer
		# when they ask to join.
		return _("the questions for people who want to join")
	if kind == "group_default_reactions":
		if value == "reset":
			# Translators: A group's setting, said in its messages after someone changed it.
			return _("the usual reactions")
		# Translators: A group's setting, said in its messages after someone changed it.
		return _("other reactions to choose from")
	if kind == "ephemeral":
		seconds = int(value) if value.isdecimal() else 0
		if seconds:
			return disappearingText(seconds)
		# Translators: A group's setting, said in its messages after someone turned disappearing messages off.
		return _("disappearing messages off")
	return ""


def _membersNotice(kind: str, message: dict) -> str:
	"""A notice about people who came into a group, were taken out, or became admins, or "" for another one."""
	byMe, name = message.get("byMe"), message.get("sender") or ""
	withMe = bool(message.get("withMe"))
	people = message.get("people") or []
	if not people and not withMe:
		return ""
	if people and withMe:
		# Translators: The user among others who were added to a group, removed from it or made admins, in the
		# place of their name, such as "Budi added you, Sari".
		people = [_("you"), *people]
	names = ", ".join(people)
	# Told about the user alone, the user is spoken to.
	withMe = withMe and len(people) < 2
	if kind == "invite" or (kind == "add" and message.get("joined")):
		if withMe:
			# Translators: In a group's messages, when the user came in with an invite link.
			return _("You joined the group")
		# Translators: In a group's messages, when someone came in with an invite link.
		return _("{names} joined the group").format(names=names)
	if kind == "add":
		if byMe:
			# Translators: In a group's messages, when the user added people to it.
			return _("You added {names}").format(names=names)
		if withMe:
			if name:
				# Translators: In a group's messages, when someone added the user to it.
				return _("{name} added you").format(name=name)
			# Translators: In a group's messages, when the user was added and WhatsApp does not say by whom.
			return _("You were added to the group")
		if name:
			# Translators: In a group's messages, when someone added others to it.
			return _("{name} added {names}").format(name=name, names=names)
		# Translators: In a group's messages, when people were added and WhatsApp does not say by whom.
		return _("Added to the group: {names}").format(names=names)
	if kind == "remove":
		if byMe:
			# Translators: In a group's messages, when the user removed people from it.
			return _("You removed {names}").format(names=names)
		if withMe:
			if name:
				# Translators: In a group's messages, when someone removed the user from it.
				return _("{name} removed you").format(name=name)
			# Translators: In a group's messages, when the user was removed and WhatsApp does not say by whom.
			return _("You were removed from the group")
		if name:
			# Translators: In a group's messages, when someone removed others from it.
			return _("{name} removed {names}").format(name=name, names=names)
		# Translators: In a group's messages, when people were removed and WhatsApp does not say by whom.
		return _("Removed from the group: {names}").format(names=names)
	if kind == "promote":
		if withMe:
			# Translators: In a group's messages, when the user was made an admin.
			return _("You are now an admin")
		# Translators: In a group's messages, when others were made admins.
		return _("Now an admin: {names}").format(names=names)
	if kind == "demote":
		if withMe:
			# Translators: In a group's messages, when the user is not an admin any more.
			return _("You are no longer an admin")
		# Translators: In a group's messages, when others are not admins any more.
		return _("No longer an admin: {names}").format(names=names)
	return ""


def _requestNotice(kind: str, message: dict) -> str:
	"""A notice about people who want to come into a group, or "" for another one."""
	byMe = message.get("byMe")
	# Translators: Who changed something about a group, when WhatsApp does not say who.
	name = message.get("sender") or _("Someone")
	names = ", ".join(message.get("people") or [])
	if kind == "created_membership_requests" and names:
		if byMe:
			# Translators: In a group's messages, when the user asked its admins to let others in.
			return _("You asked to add {names}").format(names=names)
		# Translators: In a group's messages, when a member asked its admins to let others in.
		return _("{name} asked to add {names}").format(name=name, names=names)
	if kind in ("membership_approval_request", "created_membership_requests"):
		if byMe:
			# Translators: In a group's messages, when the user asked to join.
			return _("You asked to join the group")
		# Translators: In a group's messages, when someone asked to join and waits for an admin's answer.
		return _("{name} asked to join the group").format(name=name)
	if kind == "revoked_membership_requests":
		if byMe:
			# Translators: In a group's messages, when the user took back or declined someone's request to join.
			return _("You withdrew or declined a request to join")
		# Translators: In a group's messages, when someone took back their request to join or an admin declined
		# it; WhatsApp does not say which.
		return _("{name} withdrew or declined a request to join").format(name=name)
	if kind == "join_flood_notification":
		# Translators: In a group's messages, when very many people ask to join or join at once.
		return _("Many people are joining the group at once")
	if kind == "general_chat_auto_add_disabled":
		# Translators: In a community's general chat, when it is full, so new members do not come in by
		# themselves any more.
		return _("New community members are no longer added here: the group is full")
	return ""


def groupNoticeText(message: dict) -> str:
	"""What WhatsApp writes in a group's messages when something about the group changes."""
	kind, value = message.get("notice") or "", message.get("value") or ""
	byMe = message.get("byMe")
	# Translators: Who changed something about a group, when WhatsApp does not say who.
	name = message.get("sender") or _("Someone")
	members = _membersNotice(kind, message) or _requestNotice(kind, message)
	if members:
		return members
	setting = _groupSetting(kind, value)
	if setting:
		if byMe:
			# Translators: In a group's messages, when the user changed a setting of it; {setting} is what it is
			# now, such as "only admins can send messages".
			return _("You changed a group setting: {setting}").format(setting=setting)
		# Translators: In a group's messages, when someone changed a setting of it; {setting} is what it is now,
		# such as "only admins can send messages".
		return _("{name} changed a group setting: {setting}").format(name=name, setting=setting)
	if kind == "subject":
		if byMe:
			# Translators: In a group's messages, when the user changed its name.
			return _('You changed the group name to "{title}"').format(title=value)
		# Translators: In a group's messages, when someone changed its name.
		return _('{name} changed the group name to "{title}"').format(name=name, title=value)
	if kind == "description":
		if byMe:
			# Translators: In a group's messages, when the user changed its description.
			return _("You changed the group description")
		# Translators: In a group's messages, when someone changed its description.
		return _("{name} changed the group description").format(name=name)
	if kind == "parent_group_description":
		if byMe:
			# Translators: In a community's announcement group, when the user changed the community's description.
			return _("You changed the community description")
		# Translators: In a community's announcement group, when someone changed the community's description.
		return _("{name} changed the community description").format(name=name)
	if kind == "picture" and value == "remove":
		if byMe:
			# Translators: In a group's messages, when the user removed its photo.
			return _("You removed the group photo")
		# Translators: In a group's messages, when someone removed its photo.
		return _("{name} removed the group photo").format(name=name)
	if kind == "picture":
		if byMe:
			# Translators: In a group's messages, when the user changed its photo.
			return _("You changed the group photo")
		# Translators: In a group's messages, when someone changed its photo.
		return _("{name} changed the group photo").format(name=name)
	if kind == "create":
		if byMe:
			# Translators: In a group's messages, when the user made the group.
			return _('You created the group "{title}"').format(title=value)
		# Translators: In a group's messages, when someone made the group.
		return _('{name} created the group "{title}"').format(name=name, title=value)
	if kind == "revoke_invite":
		if byMe:
			# Translators: In a group's messages, when the user replaced its invite link with a new one.
			return _("You reset the group's invite link")
		# Translators: In a group's messages, when someone replaced its invite link with a new one.
		return _("{name} reset the group's invite link").format(name=name)
	# The rest in WhatsApp's own words. Translators: A change to a group that the add-on has no words for.
	return plainText(message.get("text") or "") or _("The group was changed")


def joinRequestLine(request: dict, now: float | None = None) -> str:
	"""One person who asked to join a group: their name, who asked for them, and when."""
	parts = [request.get("name", "")]
	if request.get("addedBy"):
		# Translators: In the list of requests to join a group: the member who wants this person added.
		parts.append(_("{name} wants to add them").format(name=request["addedBy"]))
	if request.get("t"):
		parts.append(timeText(request["t"], now))
	return ", ".join(parts)


def joinAnswerText(result: dict, approve: bool) -> str:
	"""What came of approving or declining requests to join."""
	parts = []
	done, failed = result.get("done") or 0, result.get("failed") or []
	if done:
		parts.append(
			# Translators: Reported after an admin let people into a group, with how many.
			_("{count} approved").format(count=done)
			if approve
			# Translators: Reported after an admin declined people who asked to join a group, with how many.
			else _("{count} declined").format(count=done)
		)
	if result.get("gone"):
		# Translators: Reported when some people were not waiting to join any more, as another admin answered.
		parts.append(_("{count} were no longer waiting").format(count=result["gone"]))
	if failed:
		if approve and result.get("code") in (412, 500):
			# Translators: Reported when WhatsApp did not let people into a group because it is full, with names.
			parts.append(_("not approved, the group is full: {names}").format(names=", ".join(failed)))
		else:
			# Translators: Reported when WhatsApp refused to approve or decline requests to join, with names.
			parts.append(_("WhatsApp refused: {names}").format(names=", ".join(failed)))
	return ", ".join(parts)


def _kindName(kind: str) -> str:
	"""What a message is when WhatsApp gives no words for it, or "" for a kind not known yet."""
	if kind == "album":
		# Translators: In place of a message: photos and videos sent as one album; each follows as a message.
		return _("Photos and videos sent together")
	if kind == "multi_vcard":
		# Translators: In place of a message: several contact cards in one message.
		return _("Several contacts")
	if kind == "groups_v4_invite":
		# Translators: In place of a message: an invitation to a group.
		return _("Invitation to a group")
	if kind in ("newsletter_admin_invite", "newsletter_follower_invite"):
		# Translators: In place of a message: an invitation to a channel.
		return _("Invitation to a channel")
	if kind == "sharable_event_invite":
		# Translators: In place of a message: an invitation to an event.
		return _("Invitation to an event")
	if kind == "instant_image":
		# Translators: In place of a message: a photo taken and sent at once.
		return _("Instant photo")
	if kind == "instant_video":
		# Translators: In place of a message: a video taken and sent at once.
		return _("Instant video")
	if kind == "music":
		# Translators: In place of a message: a song shared in a chat.
		return _("Music")
	if kind == "sticker-pack":
		# Translators: In place of a message: a set of stickers.
		return _("Sticker pack")
	if kind == "poll_result_snapshot":
		# Translators: In place of a message: the results of a poll, forwarded.
		return _("Poll results")
	if kind == "product":
		# Translators: In place of a message: something a business sells.
		return _("Product")
	if kind == "order":
		# Translators: In place of a message: an order sent to a business.
		return _("Order")
	if kind == "payment":
		# Translators: In place of a message: a payment or a request for one.
		return _("Payment")
	if kind == "request_phone_number":
		# Translators: In place of a message: someone asks for the user's phone number.
		return _("Request for a phone number")
	if kind in (
		"interactive",
		"native_flow",
		"hsm",
		"list",
		"automated_greeting_message",
		"biz_content_placeholder",
		"biz-cover-photo",
	):
		# Translators: In place of a message: a business message, such as with buttons to choose from.
		return _("Message from a business")
	if kind in ("interactive_response", "buttons_response", "list_response", "template_button_reply"):
		# Translators: In place of a message: what someone chose in a business's message.
		return _("Answer to a business")
	if kind in ("group-history", "message_history_notice"):
		# Translators: In place of a message: a group's older messages were given to someone new.
		return _("Earlier messages shared with a new member")
	if kind == "comment":
		# Translators: In place of a message: a reply to a community announcement.
		return _("Reply to an announcement")
	if kind in ("status", "status_notification"):
		# Translators: In place of a message: about a status.
		return _("Status update")
	if kind == "rich_response":
		# Translators: In place of a message: an answer from Meta AI that has no text.
		return _("Answer from Meta AI")
	if kind in ("oversized", "quarantined", "unknown"):
		# Translators: In place of a message: a message WhatsApp Web cannot show.
		return _("Message that can only be opened on your phone")
	return ""


def content(message: dict) -> str:
	"""What a message says or holds, without who sent it."""
	kind = message.get("type", "")
	if kind == "group_notice":
		return groupNoticeText(message)
	if kind == "chat_line":
		return plainText(message.get("text", ""))
	if kind == "schedule_notice":
		if message.get("notice") == "deleted":
			# Translators: A line in a chat, as WhatsApp's: the user canceled a message that was to be sent later.
			return _("You deleted a scheduled message")
		# Translators: A line in a chat, as WhatsApp's: the user had a message sent later. Enter lists those waiting.
		return _("You scheduled a message")
	if kind == "group_departure":
		if message.get("sender"):
			# Translators: In a group's message list, when a member leaves the group.
			return _("{name} left the group").format(name=message["sender"])
		# Translators: A group member left, but WhatsApp did not provide their name.
		return _("A member left the group")
	text = plainText(message.get("text", ""))
	caption = plainText(message.get("caption", ""))
	if kind == "chat":
		return text
	if kind == "ptt":
		# Translators: A voice message (voice note), with how long it lasts.
		label = _("Voice message, {duration}").format(duration=duration(message.get("duration", 0)))
	elif kind == "audio":
		# Translators: An audio file sent in a chat, with how long it lasts.
		label = _("Audio, {duration}").format(duration=duration(message.get("duration", 0)))
	elif kind == "image":
		# Translators: A photo sent in a chat.
		label = _("Photo")
	elif message.get("gif"):
		# Translators: A GIF, a short moving picture without sound, sent in a chat.
		label = _("GIF")
	elif kind in ("video", "ptv"):
		# Translators: A video sent in a chat.
		label = _("Video")
	elif kind == "document":
		# Translators: A file sent in a chat, with its name.
		label = _("Document {name}").format(name=message.get("filename", "")).strip()
	elif kind == "sticker":
		# Translators: A sticker sent in a chat.
		label = _("Sticker")
	elif kind == "location":
		# Translators: A location shared in a chat.
		label = _("Location")
	elif kind == "vcard":
		# Translators: A contact card shared in a chat, with the contact's name.
		label = _("Contact {name}").format(name=text).strip()
		text = ""
	elif kind == "revoked":
		# Translators: In place of a message its sender deleted for everyone.
		label = _("This message was deleted")
		# WhatsApp may still give the words it shows in its place, which would only say this again.
		text = caption = ""
	elif kind == "call_log":
		# Translators: A voice or video call shown in a chat.
		label = _("Call")
	elif kind == "poll_creation":
		poll = message.get("poll") or {}
		# Translators: A poll in a chat: its question, how many options and how many people voted.
		label = _("Poll: {question}, {options} options, {votes} voted").format(
			question=text, options=poll.get("options", 0), votes=poll.get("votes", 0)
		)
		text = ""
	elif kind == "event_creation":
		event = message.get("event") or {}
		# Translators: An event in a group, with its name and when it starts.
		label = _("Event: {name}, {when}").format(name=text, when=timeText(event.get("start", 0)))
		if event.get("canceled"):
			# Translators: Added to an event that was canceled.
			label += ", " + _("canceled")
		text = ""
	elif text:
		# Notices and other kinds, in WhatsApp's own words.
		return text
	elif kind == "newsletter_notification":
		# Translators: A notice from a channel, such as a change to its name or settings.
		label = _("Channel update")
	elif name := _kindName(kind):
		label = name
	else:
		# Translators: A message of a kind this add-on cannot show yet, with WhatsApp's name for the kind.
		label = _("Message of type {type}").format(type=kind)
	if message.get("viewOnce"):
		# Translators: Before a photo, video or voice message that can be opened only once, on the phone.
		label = _("View once, open it on your phone: {content}").format(content=label)
	extra = caption or text
	return f"{label}: {extra}" if extra else label


def eventText(event: dict) -> str:
	"""An event's details and who answered, one item per line, to read in a text box."""
	lines = [event.get("name", "")]
	if event.get("canceled"):
		# Translators: Added to an event that was canceled, in its details.
		lines.append(_("canceled"))
	# Translators: When an event starts, in its details.
	lines.append(_("Starts: {when}").format(when=timeText(event.get("start", 0))))
	if event.get("end"):
		# Translators: When an event ends, in its details.
		lines.append(_("Ends: {when}").format(when=timeText(event["end"])))
	if event.get("location"):
		# Translators: Where an event is, in its details.
		lines.append(_("Location: {place}").format(place=event["location"]))
	if event.get("link"):
		# Translators: An event's call link, in its details.
		lines.append(_("Call link: {link}").format(link=event["link"]))
	if event.get("description"):
		lines.append(event["description"])
	for key, label in (
		# Translators: Who answered an event, in its details, with their names.
		("going", _("Going ({count}): {names}")),
		# Translators: Who answered an event, in its details, with their names.
		("maybe", _("Maybe ({count}): {names}")),
		# Translators: Who answered an event, in its details, with their names.
		("notGoing", _("Not going ({count}): {names}")),
	):
		people = event.get(key) or []
		if people:
			lines.append(label.format(count=len(people), names=", ".join(people)))
	return "\n".join(line for line in lines if line)


def sender(message: dict) -> str:
	if message.get("fromMe"):
		# Translators: Who sent a message, when it was the user.
		return _("You")
	# Translators: Who sent a message, when WhatsApp does not know a name.
	return message.get("sender") or _("Unknown")


def timeText(timestamp: float, now: float | None = None) -> str:
	if not timestamp:
		return ""
	now = time.time() if now is None else now
	try:
		when = time.localtime(timestamp)
	except (OverflowError, OSError, ValueError, TypeError):
		# A time no calendar has, such as an event someone sent with a made-up start: said without it,
		# rather than failing the whole chat list.
		return ""
	today = time.localtime(now)
	clock = time.strftime("%H:%M", when)
	if when[:3] == today[:3]:
		return clock
	yesterday = time.localtime(now - 86400)
	if when[:3] == yesterday[:3]:
		# Translators: When a message was sent yesterday, such as "yesterday 21:30".
		return _("yesterday {time}").format(time=clock)
	return time.strftime("%d/%m/%Y %H:%M", when)


def scheduledWhen(timestamp: float, now: float | None = None) -> str:
	"""When a scheduled message goes out."""
	now = time.time() if now is None else now
	when = time.localtime(timestamp)
	clock = time.strftime("%H:%M", when)
	if when[:3] == time.localtime(now)[:3]:
		# Translators: When a scheduled message goes out: today.
		return _("today at {time}").format(time=clock)
	if when[:3] == time.localtime(now + 86400)[:3]:
		# Translators: When a scheduled message goes out: tomorrow.
		return _("tomorrow at {time}").format(time=clock)
	# Translators: When a scheduled message goes out, such as "25/12/2026 at 10:00".
	return _("{date} at {time}").format(date=time.strftime("%d/%m/%Y", when), time=clock)


def scheduledLine(message: dict, now: float | None = None) -> str:
	"""A scheduled message in the list of those waiting."""
	kinds = {
		# Translators: What a scheduled message is, in the list of scheduled messages.
		"image": _("photo"),
		# Translators: What a scheduled message is, in the list of scheduled messages.
		"video": _("video"),
	}
	what = [part for part in (kinds.get(message["type"], ""), " ".join(message["text"].split())) if part]
	if not what:
		# Translators: A scheduled message whose words are not known on this computer.
		what.append(_("message written on another device"))
	line = f"{scheduledWhen(message['at'], now)}: {', '.join(what)}"
	if message["failed"]:
		# Translators: Said before a scheduled message that WhatsApp did not take.
		line = _("Not scheduled") + ", " + line
	return line


def ackText(ack: int | None) -> str:
	if ack is None or ack < 2:
		return ""
	if ack == 2:
		# Translators: The state of a message the user sent: it reached the other person's phone.
		return _("delivered")
	if ack == 3:
		# Translators: The state of a message the user sent: the other person opened it.
		return _("read")
	# Translators: The state of a voice message the user sent: the other person listened to it.
	return _("played")


def windowTitleName(title: str) -> str:
	"""A chat's name for the window title: someone outside the contacts by the name they chose, without
	the phone number in front, such as "~Budi" for "+62812… ~Budi". A number alone stays."""
	number, separator, name = title.partition(" ~")
	if separator and number.startswith("+") and name:
		title = "~" + name
	if title.startswith("~"):
		# NVDA usually does not read "~": without this, a stranger named "Mom" would be heard as Mom.
		# Translators: Said after the name of someone who is not in the user's contacts.
		return "{name} ({notContact})".format(name=title, notContact=_("not a contact"))
	return title


# WhatsApp's own limits for a poll, as its poll window enforces them.
POLL_MAX_OPTIONS = 12
POLL_QUESTION_CHARS = 255
POLL_OPTION_CHARS = 100


def pollProblem(question: str, options: list[str]) -> str:
	"""Why WhatsApp would not take this poll, in words to say; "" when it would."""
	if not question or len(options) < 2:
		# Translators: Reported when a poll has no question or fewer than two options.
		return _("A poll needs a question and at least two options")
	if len(options) > POLL_MAX_OPTIONS:
		# Translators: Reported when a poll has more options than WhatsApp allows.
		return _("A poll can have at most {count} options").format(count=POLL_MAX_OPTIONS)
	if len(question) > POLL_QUESTION_CHARS:
		# Translators: Reported when a poll's question is longer than WhatsApp allows.
		return _("The question can be at most {count} characters").format(count=POLL_QUESTION_CHARS)
	for option in options:
		if len(option) > POLL_OPTION_CHARS:
			# Translators: Reported when one of a poll's options is longer than WhatsApp allows.
			return _("Each option can be at most {count} characters: {option}").format(
				count=POLL_OPTION_CHARS, option=option[:30]
			)
	seen: set[str] = set()
	for option in options:
		if option.casefold() in seen:
			# Translators: Reported when two of a poll's options are the same, which WhatsApp does not allow.
			return _("Two options are the same: {option}").format(option=option)
		seen.add(option.casefold())
	return ""


def acksText(acks: list[int]) -> str:
	"""What to say when several messages change state together: the furthest state, once.

	When someone opens the chat, all the user's unread messages turn read at the same moment; "read" is
	said once, not once a message.
	"""
	return ackText(max(acks)) if acks else ""


def messageInChat(message: dict, now: float | None = None) -> str:
	"""A message in a list from several chats: the chat's name first, unless the sender already says it."""
	line = messageLine(message, True, now)
	chat = message.get("chatTitle", "")
	if not chat or (not message.get("fromMe") and message.get("sender") == chat):
		return line
	# Translators: A message in a list from several chats, such as starred messages: the chat, then the message.
	return _("{chat}: {message}").format(chat=chat, message=line)


def messageLine(message: dict, isGroup: bool, now: float | None = None) -> str:
	"""One message in a conversation: who sent it ("You" or their contact name), content, time, state.

	isGroup is kept for callers; the sender is named in every chat, as the user asked.
	"""
	if isGroupNotice(message):
		return ", ".join(filter(None, (content(message), timeText(messageTime(message), now))))
	parts = [f"{sender(message)}: {content(message)}"]
	quoted = message.get("quoted")
	if quoted:
		quotedText = _shorten(quoted.get("text") or content(quoted), QUOTE_CHARS)
		# Translators: After a message that answers an earlier one: who wrote the earlier one, and its start
		# in quotation marks, such as: quoting Anas: "Ada yang tahu cara pasang add-on?"
		parts.append(_('quoting {sender}: "{text}"').format(sender=sender(quoted), text=quotedText))
	if message.get("edited"):
		# Translators: Said after a message its sender changed after sending it, as WhatsApp shows "Edited".
		parts.append(_("edited"))
	if message.get("isForwarded"):
		# Translators: Said after a message that was forwarded from another chat.
		parts.append(_("forwarded"))
	if message.get("starred"):
		# Translators: Said after a message the user starred.
		parts.append(_("starred"))
	replies = message.get("replies") or 0
	if replies:
		parts.append(repliesText(replies))
	reactions = reactionsText(message.get("reactions"))
	if reactions:
		parts.append(reactions)
	parts.append(timeText(message.get("t", 0), now))
	if message.get("fromMe"):
		parts.append(ackText(message.get("ack")))
	return ", ".join(p for p in parts if p)


def reactionsText(reactions: list[dict] | None) -> str:
	"""The reactions on a message, such as "reactions: 👍 2, ❤️ 1, yours 👍"."""
	if not reactions:
		return ""
	counts = ", ".join(f"{r['emoji']} {r['count']}" for r in reactions)
	mine = [r["emoji"] for r in reactions if r.get("mine")]
	if mine:
		# Translators: Reactions on a message and which one is the user's, such as "reactions: 👍 2, yours 👍".
		return _("reactions: {counts}, yours {mine}").format(counts=counts, mine=" ".join(mine))
	# Translators: Reactions on a message, such as "reactions: 👍 2, ❤️ 1".
	return _("reactions: {counts}").format(counts=counts)


def disappearingText(seconds: int) -> str:
	"""That a chat's new messages disappear, and after how long, as WhatsApp's timer says."""
	days = round(seconds / 86400)
	if days == 1:
		# Translators: Said for a chat whose new messages disappear after a day.
		return _("disappearing messages, 1 day")
	if days >= 2:
		# Translators: Said for a chat whose new messages disappear after some days, such as 7.
		return _("disappearing messages, {count} days").format(count=days)
	# Translators: Said for a chat whose new messages disappear after some hours, such as 24.
	return _("disappearing messages, {count} hours").format(count=max(1, round(seconds / 3600)))


def cannotSendText(chat: dict) -> str:
	"""Why the user cannot send messages in a chat, and what they can do there, as WhatsApp's bar says."""
	if chat.get("isChannel"):
		# Translators: In place of the message box in a channel the user follows but does not run.
		return _("Only the channel's admins can post. Alt+Y reacts to a post.")
	if chat.get("left"):
		# Translators: In place of the message box in a group the user left or was removed from.
		return _("You can't send messages to this group because you're no longer a member.")
	if chat.get("announcementGroup"):
		# Translators: In place of the message box in a community's announcement group.
		return _(
			"Only community admins can send announcements. Alt+R lists an announcement's replies and replies to it."
		)
	# Translators: In place of the message box in a group where only admins may send messages.
	return _("Only admins can send messages. Alt+R replies privately to the sender of a message.")


def defaultDescribeQuestion() -> str:
	"""What Alt+P asks Meta AI about a photo, unless the user wrote their own question in the settings."""
	# Translators: What the add-on asks Meta AI when it sends it a photo to describe (Alt+P). It is sent in
	# the user's language, so the answer comes in it too. Short first, details after, as a screen reader
	# reads it from the start.
	return _(
		"Describe this image for a blind person. Start with one sentence saying what it is. Then give the "
		"important details in a few short sentences. Read out any text in it word for word. Leave out "
		"colours, background and lighting unless they matter."
	)


def describeQuestion(written: str) -> str:
	"""The question for Meta AI: the user's own, or the default when they wrote none."""
	return written.strip() or defaultDescribeQuestion()


def repliesText(count: int) -> str:
	"""How many replies a community announcement has."""
	if count == 1:
		# Translators: Said after a community announcement with one reply.
		return _("1 reply")
	# Translators: Said after a community announcement with several replies, such as "13 replies".
	return _("{count} replies").format(count=count)


def withUnreadCount(title: str, unreadChats: int) -> str:
	"""A window title with how many chats are unread in front, as WhatsApp Web's tab: "(5) WhatsApp"."""
	return f"({unreadChats}) {title}" if unreadChats > 0 else title


def isUnread(chat: dict) -> bool:
	"""Whether a chat has unread messages, or was marked unread."""
	return bool(chat.get("unread") or chat.get("markedUnread"))


def chatLine(chat: dict, now: float | None = None) -> str:
	"""One chat in the list: name, any unseen status notice, unread count, then the last message."""
	parts = [chat.get("title", "")]
	status = chat.get("status")
	# Only the statuses not seen yet: a new one after three seen is "1 status update", not 4.
	count = (status.get("unseen", status.get("count", 0)) or 0) if status else 0
	if status and not status.get("seen") and count:
		if count == 1:
			# Translators: After a name in the chat list, when this person has one active WhatsApp status.
			parts.append(_("1 status update"))
		else:
			# Translators: After a name in the chat list, how many active WhatsApp statuses this person posted.
			parts.append(_("{count} status updates").format(count=count))
		# Translators: In the chat list, at least one of this contact's active statuses is unseen.
		parts.append(_("unseen"))
	unread = chat.get("unread", 0)
	if unread:
		# Translators: How many messages in a chat the user has not read.
		parts.append(_("{count} unread").format(count=unread))
	elif chat.get("markedUnread"):
		# Translators: Said for a chat the user marked as unread, as WhatsApp's menu can.
		parts.append(_("marked unread"))
	if chat.get("pinned"):
		# Translators: Said for a chat the user pinned to the top of the list.
		parts.append(_("pinned"))
	if chat.get("muted"):
		# Translators: Said for a chat whose notifications the user turned off.
		parts.append(_("muted"))
	if chat.get("disappearing"):
		parts.append(disappearingText(chat["disappearing"]))
	if chat.get("ongoingCall"):
		# Translators: Said for a group with a voice or video call going on now, which the user can join.
		parts.append(_("call in progress"))
	last = chat.get("last")
	if last:
		preview = content(last)
		if last.get("fromMe") or chat.get("isGroup"):
			preview = f"{sender(last)}: {preview}"
		parts.append(_shorten(preview, PREVIEW_CHARS))
		parts.append(timeText(last.get("t", 0), now))
	return ", ".join(p for p in parts if p)


# A message read out as it arrives is cut here: someone could otherwise keep NVDA talking for minutes. The
# whole message is in the chat.
ANNOUNCE_CHARS = 1000


def shortened(text: str) -> str:
	if len(text) <= ANNOUNCE_CHARS:
		return text
	# Translators: Said after the beginning of a long message read out as it arrives.
	return text[:ANNOUNCE_CHARS].rstrip() + " … " + _("the rest is in the chat")


def announcement(
	message: dict,
	chatTitle: str,
	isGroup: bool,
	inOpenChat: bool,
	withContent: bool = True,
	isLocked: bool = False,
) -> str:
	"""What to say when a message arrives, in place of WhatsApp's notification.

	In the open chat it is just the message, as in the list, even when the user chose not to hear what
	messages say: that choice is for messages from elsewhere. Elsewhere it says where it came from, and
	without content only who it is from.
	"""
	if isLocked:
		# Translators: Read out when a message arrives in a locked chat, whose name is not said.
		return _("New message in a locked chat")
	said = shortened(content(message))
	if isChatNotice(message):
		# Translators: Something that happened in a group that is not open, such as "Family: Budi joined the group".
		return said if inOpenChat else _("{chat}: {message}").format(chat=chatTitle, message=said)
	if inOpenChat:
		return f"{sender(message)}: {said}"
	if not withContent:
		if isGroup:
			# Translators: Read out for a new group message when the user chose not to hear what it says.
			return _("New message in {chat} from {sender}").format(chat=chatTitle, sender=sender(message))
		# Translators: Read out for a new message when the user chose not to hear what it says.
		return _("New message from {sender}").format(sender=chatTitle)
	if isGroup:
		# Translators: Read out when a message arrives in a group that is not open in the add-on's window.
		return _("New message in {chat} from {sender}: {message}").format(
			chat=chatTitle, sender=sender(message), message=said
		)
	# Translators: Read out when a message arrives in a personal chat that is not open in the add-on's window.
	return _("New message from {sender}: {message}").format(sender=chatTitle, message=said)


PHOTO_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp", ".gif", ".bmp"}
VIDEO_EXTENSIONS = {".mp4", ".3gp", ".mov", ".m4v", ".webm", ".mkv"}
AUDIO_EXTENSIONS = {".mp3", ".m4a", ".aac", ".ogg", ".opus", ".wav", ".amr", ".flac"}


def fileKind(name: str) -> str:
	"""How WhatsApp should send a file, from its extension: photo, video, audio or document.
	Anything else, such as apk, exe, pdf or zip, goes as a document, as in WhatsApp's attach menu."""
	extension = os.path.splitext(name)[1].lower()
	if extension in PHOTO_EXTENSIONS:
		return "photo"
	if extension in VIDEO_EXTENSIONS:
		return "video"
	if extension in AUDIO_EXTENSIONS:
		return "audio"
	return "document"


def fileKindName(kind: str) -> str:
	if kind == "photo":
		# Translators: How an attached file will be sent.
		return _("photo")
	if kind == "video":
		# Translators: How an attached file will be sent.
		return _("video")
	if kind == "audio":
		# Translators: How an attached file will be sent.
		return _("audio")
	# Translators: How an attached file will be sent: as a file, not shown as a photo or video.
	return _("document")


def _names(names: list[str]) -> str:
	if len(names) <= 1:
		return "".join(names)
	# Translators: Joins the last two names in a list, such as "Anas and Budi".
	return _("{first} and {last}").format(first=", ".join(names[:-1]), last=names[-1])


def presenceText(presence: dict | None, now: float | None = None) -> str:
	"""What WhatsApp shows under a chat's name: online, last seen, typing, recording audio."""
	if not presence:
		return ""
	if presence.get("kind") == "group":
		typing, recording = presence.get("typing") or [], presence.get("recording") or []
		parts = []
		if typing:
			# Translators: Who is typing in a group, such as "Anas and Budi typing…".
			parts.append(_("{names} typing…").format(names=_names(typing)))
		if recording:
			# Translators: Who is recording a voice message in a group.
			parts.append(_("{names} recording audio…").format(names=_names(recording)))
		return ", ".join(parts)
	state = presence.get("state")
	if state == "typing":
		# Translators: The other person in a chat is typing.
		return _("typing…")
	if state == "recording":
		# Translators: The other person in a chat is recording a voice message.
		return _("recording audio…")
	if state == "online":
		# Translators: The other person in a chat is using WhatsApp now.
		return _("online")
	lastSeen = presence.get("lastSeen")
	if lastSeen:
		# Translators: When the other person in a chat last used WhatsApp, such as "last seen 09:55".
		return _("last seen {time}").format(time=timeText(lastSeen, now))
	# Translators: WhatsApp does not say when the other person was last online; they may hide it.
	return _("no info")


def isActivity(presence: dict | None) -> bool:
	"""Whether someone is typing or recording, which is read out as it happens."""
	if not presence:
		return False
	if presence.get("kind") == "group":
		return bool(presence.get("typing") or presence.get("recording"))
	return presence.get("state") in ("typing", "recording")


_LINK_PATTERN = re.compile(r"(?:https?://|www\.)[^\s<>\"']+", re.IGNORECASE)


# Links WhatsApp itself opens: groups, channels, call links and chats with a number.
_WHATSAPP_LINK = re.compile(
	r"^(?:https?://)?(?:chat\.whatsapp\.com/|(?:www\.)?whatsapp\.com/channel/|call\.whatsapp\.com/"
	r"|wa\.me/|api\.whatsapp\.com/send)",
	re.IGNORECASE,
)


def phoneNumberIn(text: str) -> str:
	"""The digits of text when it is a phone number, such as "+64 21-123 4567"; else ""."""
	text = text.strip()
	digits = "".join(ch for ch in text if ch.isdigit())
	if len(digits) < 6 or any(not (ch.isdigit() or ch in "+-() .") for ch in text):
		return ""
	return digits


def newChatMatches(contacts: list[dict], text: str) -> list[dict]:
	"""The contacts the New chat dialog lists for what was typed: by name or number. A phone number that is
	no saved contact's comes first, as in WhatsApp: "+64 21 123 4567, not in contacts", to message them."""
	query = nameSearchKey(text.strip())
	digits = "".join(ch for ch in query if ch.isdigit())
	shown = [
		c
		for c in contacts
		if not query
		or query in nameSearchKey(c.get("title", ""))
		or (len(digits) >= 3 and digits in c.get("number", ""))
	]
	number = phoneNumberIn(text)
	if number and not any(c.get("number") == number for c in shown):
		# Translators: In the New chat dialog, a phone number typed that is not a saved contact's.
		title = _("+{number}, not in contacts").format(number=number)
		shown.insert(0, {"id": "", "number": number, "title": title})
	return shown


def isWhatsAppLink(link: str) -> bool:
	"""Whether a link is one the add-on opens itself, as WhatsApp does, rather than in the browser."""
	return bool(_WHATSAPP_LINK.match((link or "").strip()))


def linksIn(text: str) -> list[str]:
	"""Web links in a message, in order, without repeats or trailing punctuation."""
	links = []
	for match in _LINK_PATTERN.findall(text or ""):
		link = match.rstrip(".,;:!?)]}")
		if link not in links:
			links.append(link)
	return links


# What the Show choice beside a chat's search box keeps, in its order, and the message types of each.
CHAT_SEARCH_KINDS = ("all", "photos", "videos", "audio", "documents", "links", "polls")
_SEARCH_KIND_TYPES = {
	"photos": ("image",),
	"videos": ("video", "ptv"),
	"audio": ("ptt", "audio"),
	"documents": ("document",),
	"polls": ("poll_creation",),
}


def chatSearchKindNames() -> list[str]:
	"""The names in the Show choice, in the order of CHAT_SEARCH_KINDS."""
	return [
		# Translators: In the Show choice beside a chat's search box: every kind of message.
		_("All messages"),
		# Translators: In the Show choice beside a chat's search box.
		_("Photos"),
		# Translators: In the Show choice beside a chat's search box.
		_("Videos"),
		# Translators: In the Show choice beside a chat's search box.
		_("Voice messages and audio"),
		# Translators: In the Show choice beside a chat's search box.
		_("Documents"),
		# Translators: In the Show choice beside a chat's search box.
		_("Links"),
		# Translators: In the Show choice beside a chat's search box.
		_("Polls"),
	]


def matchesChatSearch(message: dict, query: str, kind: str) -> bool:
	"""Whether a message is one the search in a chat finds: of the kind chosen, and with the text typed in
	what it says, its caption or its file's name, in any case."""
	if isChatNotice(message):
		return False
	said = " ".join(message.get(key) or "" for key in ("text", "caption", "filename"))
	if kind == "links":
		if not linksIn(said):
			return False
	elif kind in _SEARCH_KIND_TYPES and message.get("type") not in _SEARCH_KIND_TYPES[kind]:
		return False
	return not query or nameSearchKey(query.strip()) in nameSearchKey(said)


# Sites whose links Enter plays in the hidden browser, as WhatsApp plays their videos in a chat, with
# their names: each with the sites under it, such as m.youtube.com and vm.tiktok.com.
VIDEO_SITES = {
	"youtube.com": "YouTube",
	"youtu.be": "YouTube",
	"tiktok.com": "TikTok",
	"instagram.com": "Instagram",
	"facebook.com": "Facebook",
	"fb.watch": "Facebook",
	"vimeo.com": "Vimeo",
	"dailymotion.com": "Dailymotion",
	"dai.ly": "Dailymotion",
	"streamable.com": "Streamable",
	"x.com": "X",
	"twitter.com": "X",
}


def videoSiteName(url: str) -> str:
	"""The name of the video site a web address is on, such as "TikTok"; "" for any other address."""
	try:
		parts = urllib.parse.urlsplit(url if "://" in url else "https://" + url)
		host = (parts.hostname or "").lower()
	except ValueError:
		# Such as "https://[your-site].com", which is no address.
		return ""
	if parts.scheme.lower() not in ("http", "https"):
		return ""
	return next((name for site, name in VIDEO_SITES.items() if host == site or host.endswith("." + site)), "")


def videoLinksIn(text: str) -> list[str]:
	"""The links in a message to video sites, in order, as web addresses."""
	urls = (link if "://" in link else "https://" + link for link in linksIn(text))
	return [url for url in urls if videoSiteName(url)]


def receiptLines(receipts: dict, isGroup: bool) -> list[str]:
	"""What message info says, one line each: sent, then who received, read and played it."""
	lines = []
	if receipts.get("t"):
		# Translators: In message info: when the message was sent.
		lines.append(_("Sent {time}").format(time=timeText(receipts["t"])))
	groups = (
		# Translators: In message info: who opened the message, with times.
		(_("Read by"), receipts.get("read") or []),
		# Translators: In message info: who listened to the voice message, with times.
		(_("Played by"), receipts.get("played") or []),
		# Translators: In message info: whose phones the message reached, with times.
		(_("Delivered to"), receipts.get("delivered") or []),
	)
	for label, people in groups:
		if people:
			names = ", ".join(f"{p['name']} {timeText(p['t'])}" for p in people)
			lines.append(f"{label}: {names}")
	if isGroup:
		if receipts.get("readRemaining"):
			# Translators: In message info: how many people have not read the message yet.
			lines.append(_("Not read yet by {count}").format(count=receipts["readRemaining"]))
		if receipts.get("deliveryRemaining"):
			# Translators: In message info: how many people's phones have not received the message yet.
			lines.append(_("Not delivered yet to {count}").format(count=receipts["deliveryRemaining"]))
	elif len(lines) == 1:
		state = ackText(receipts.get("ack"))
		if state:
			lines.append(state)
	return lines


def mergeMessages(shown: list[dict], latest: list[dict]) -> list[dict]:
	"""The messages of a chat after reading them again, oldest first.

	Those in both are brought up to date in place, as one may be being edited or replied to. Those only in
	shown stay, such as one that came while the chat was read, or older ones loaded since.
	"""
	byId = {m.get("id"): m for m in latest}
	for message in shown:
		new = byId.pop(message.get("id"), None)
		if new is not None and new is not message:
			message.clear()
			message.update(new)
	return sorted([*shown, *byId.values()], key=messageTime) if byId else list(shown)


def firstUnreadId(messages: list[dict], unread: int) -> str | None:
	"""The first of the last `unread` messages from other people: where WhatsApp's "unread" divider is."""
	if unread <= 0:
		return None
	incoming = [m for m in messages if not m.get("fromMe") and not isChatNotice(m)]
	# Fewer were loaded than were unread: the oldest loaded one from someone else.
	return incoming[-min(unread, len(incoming))].get("id") if incoming else None


def statusLine(person: dict, now: float | None = None) -> str:
	"""One person in the status list: name, how many statuses are new, and when the last was posted."""
	parts = [person.get("name", "")]
	unread = person.get("unread", 0)
	total = len(person.get("items") or [])
	if unread:
		# Translators: In the status list: how many of a person's statuses the user has not seen.
		parts.append(_("{count} new").format(count=unread))
	else:
		# Translators: In the status list: how many statuses a person posted, all seen.
		parts.append(_("{count} seen").format(count=total))
	items = person.get("items") or []
	if items:
		parts.append(timeText(items[-1].get("t", 0), now))
	return ", ".join(p for p in parts if p)


def statusItemText(person: dict, index: int, now: float | None = None) -> str:
	"""One status as the viewer says it: who, which of how many, when, and what it is."""
	items = person.get("items") or []
	item = items[index]
	# Translators: Which status of a person is shown, such as "2 of 5".
	position = _("{position} of {count}").format(position=index + 1, count=len(items))
	return ", ".join(
		p for p in (person.get("name", ""), position, timeText(item.get("t", 0), now), content(item)) if p
	)


def callLogLine(call: dict, now: float | None = None) -> str:
	"""One call in the recent calls: who, which way and kind, how long, and when."""
	if call.get("ongoing"):
		if call.get("joined"):
			# Translators: The group call the user is in, at the top of the recent calls.
			return _("{name}, call in progress, you are in it").format(name=call.get("name", ""))
		# Translators: A group call going on now, at the top of the recent calls; Enter joins it.
		return _("{name}, call in progress, join").format(name=call.get("name", ""))
	kind = (
		# Translators: A video call in the recent calls list.
		_("video call")
		if call.get("video")
		# Translators: A voice call in the recent calls list.
		else _("voice call")
	)
	if call.get("outgoing"):
		# Translators: In the recent calls list, a call the user made, such as "outgoing voice call".
		what = _("outgoing {kind}").format(kind=kind)
	elif call.get("missed"):
		# Translators: In the recent calls list, a call the user did not answer.
		what = _("missed {kind}").format(kind=kind)
	else:
		# Translators: In the recent calls list, a call the user answered.
		what = _("incoming {kind}").format(kind=kind)
	parts = [call.get("name", ""), what]
	if call.get("duration"):
		parts.append(duration(call["duration"]))
	parts.append(timeText(call.get("t", 0), now))
	return ", ".join(p for p in parts if p)


def copiedText(messages: list[dict]) -> str:
	"""Several messages as WhatsApp copies them: "[10:15, 8/11/2026] Anas: Oke", one per line."""
	lines = []
	for message in messages:
		when = time.localtime(message.get("t") or 0)
		stamp = f"{time.strftime('%H:%M', when)}, {when.tm_mday}/{when.tm_mon}/{when.tm_year}"
		if isGroupNotice(message):
			lines.append(f"[{stamp}] {content(message)}")
			continue
		text = message.get("text") or message.get("caption") or content(message)
		lines.append(f"[{stamp}] {sender(message)}: {text}")
	return "\n".join(lines)


def participantLine(person: dict) -> str:
	"""One person in a group call: their name, then whether they joined, are muted or raised a hand."""
	parts = [person.get("name", "")]
	if not person.get("connected"):
		# Translators: Said for someone invited to a group call who has not joined.
		parts.append(_("not joined"))
	else:
		if person.get("hand"):
			# Translators: Said for someone in a group call who raised their hand.
			parts.append(_("hand raised"))
		if person.get("muted"):
			# Translators: Said for someone in a group call whose microphone is off.
			parts.append(_("muted"))
	return ", ".join(p for p in parts if p)


def callChanges(before: list[dict], after: list[dict]) -> list[tuple[str, str]]:
	"""What changed among a group call's people: (kind, name) with kind joined, left, hand or reaction;
	for a reaction, name also holds the emoji."""
	old = {p["id"]: p for p in before}
	changes = []
	for person in after:
		was = old.get(person["id"], {})
		name = person.get("name", "")
		if person.get("connected") and not was.get("connected"):
			changes.append(("joined", name))
		elif was.get("connected") and not person.get("connected"):
			changes.append(("left", name))
		if person.get("connected") and person.get("hand") and not was.get("hand"):
			changes.append(("hand", name))
		reaction = person.get("reaction") or ""
		if person.get("connected") and reaction and reaction != was.get("reaction"):
			changes.append(("reaction", f"{name} {reaction}"))
	return changes


def featureName(function: str) -> str:
	"""A bridge function's name as words: joinCallLink is "join call link"."""
	return re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", function).lower()


def featureCheckText(results: list[list]) -> str:
	"""The result of Settings' "Check what works", from WhatsAppSession.checkFeatures()["results"]."""
	broken: dict[str, list[str]] = {}
	unchecked: dict[str, list[str]] = {}
	working = 0
	for function, what, part, status in results:
		if status == "ok":
			working += 1
		elif status == "missing":
			broken.setdefault(featureName(function), []).append(what)
		else:
			unchecked.setdefault(featureName(function), []).append(what)
	lines = []
	if not broken:
		# Translators: The first line of the check of what works, when nothing is broken.
		lines.append(_("Nothing found broken. {count} things checked.").format(count=len(results)))
	else:
		lines.append(
			# Translators: The first line of the check of what works, with how many features are broken.
			_("{count} features do not work: WhatsApp changed what they use.").format(count=len(broken))
		)
	# Translators: In the check of what works: how many of the things checked are still there.
	lines.append(_("Still there: {count} of {total}.").format(count=working, total=len(results)))
	if broken:
		lines.append("")
		# Translators: A heading in the check of what works, before the features that are broken.
		lines.append(_("Broken:"))
		lines.extend(f"{name}: {', '.join(whats)}" for name, whats in sorted(broken.items()))
	if unchecked:
		lines.append("")
		# Translators: A heading in the check of what works, before features WhatsApp loads only when they
		# are used, or that it renamed: the check cannot tell which.
		lines.append(_("Not found now; WhatsApp may load them only when used, or renamed them:"))
		lines.extend(f"{name}: {', '.join(whats)}" for name, whats in sorted(unchecked.items()))
	return "\n".join(lines)


def featureIssue(check: dict, addonVersion: str, nvdaVersion: str, browser: str) -> tuple[str, str]:
	"""The title and text of a GitHub issue about what the check found broken, in English for the developers.

	Only versions and the names of WhatsApp's own code: nothing about the user, their chats or contacts.
	"""
	results = check.get("results") or []
	broken = sorted({featureName(r[0]) for r in results if r[3] == "missing"})
	unchecked = sorted({featureName(r[0]) for r in results if r[3] not in ("ok", "missing")})
	title = "WhatsApp changed: " + (", ".join(broken[:4]) if broken else "check of what works")
	lines = [
		"Found with Settings > Check what works with WhatsApp now.",
		"",
		f"- WhatsApp Access: {addonVersion}",
		f"- NVDA: {nvdaVersion}",
		f"- Browser: {browser}",
		f"- WhatsApp Web: {check.get('version') or 'unknown'}",
		"",
		"Broken (a module or function is missing):",
	]
	lines.extend(f"- {r[0]}: {r[1]}" for r in results if r[3] == "missing")
	if not broken:
		lines.append("- none")
	lines += ["", "Not found now (loaded only when used, or renamed): " + (", ".join(unchecked) or "none")]
	lines += ["", "What I was doing when it failed:", ""]
	return title, "\n".join(lines)[:6000]
