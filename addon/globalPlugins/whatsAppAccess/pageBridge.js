// WhatsApp Access add-on
// Copyright (C) 2026 InfiArtt
// This file is covered by the GNU General Public License.
//
// Installed into the WhatsApp Web page by the add-on through the browser's remote debugging.
// It reads chats and messages from WhatsApp Web's own modules and sends what the user writes or records.
// Everything WhatsApp-specific lives here, so a WhatsApp update usually needs changes in this file only.
// It never sends anything on its own: every send is a call the user started in the add-on.
(() => {
	"use strict";
	const VERSION = 1;
	const EVENT_BINDING = "__waAccessEvent";
	// The add-on installs this once per connection or page load. A copy from an earlier connection is replaced.
	const old = window.__waAccess;
	if (old && old.unhook) {
		old.unhook();
	}

	// While WhatsApp loads, or loads again after updating itself, its module loader is not there yet. A call
	// that comes then fails before it can do anything, with a code the add-on waits out and tries again.
	const req = (name) => {
		if (typeof window.require !== "function") {
			throw new Error("notReady");
		}
		return window.require(name);
	};
	const collections = () => req("WAWebCollections");

	function emit(event) {
		const binding = window[EVENT_BINDING];
		if (typeof binding === "function") {
			try {
				binding(JSON.stringify(event));
			} catch (e) {
				// The add-on is gone; nothing to tell.
			}
		}
	}

	function ready() {
		try {
			return typeof window.require === "function" && collections().Chat.getModelsArray().length > 0;
		} catch (e) {
			return false;
		}
	}

	// Logging in --------------------------------------------------------------------------------------

	// Where WhatsApp Web is: still loading, waiting to be linked to a phone, or linked with chats loaded.
	function authState() {
		// WhatsApp is moving logging in to a page of its own, web.whatsapp.com/login/, which shows the QR code
		// and "Link with phone number" with only the code for that loaded: no WAWebSocketModel (it is null
		// there) and no chats. Being there means WhatsApp waits to be linked. Once linked it opens the app.
		if (/^\/login(\/|$)/.test(location.pathname)) {
			// Only once its linking code has loaded, so "Link with phone number" can start at once.
			return { socket: "LOGIN_PAGE", needsLink: !!linkingApi(), ready: false, account: hasAccount() };
		}
		let socket = "LOADING";
		try {
			socket = req("WAWebSocketModel").Socket.state || "LOADING";
		} catch (e) {
			// Not loaded yet.
		}
		const linked = socket !== "LOADING" && !String(socket).startsWith("UN") && socket !== "PAIRING";
		return {
			socket: String(socket),
			needsLink: String(socket).startsWith("UNPAIRED"),
			ready: linked && ready(),
			account: hasAccount(),
		};
	}

	// Whether an account is still noted in this browser, as WhatsApp itself looks before it loads anything else.
	// Logging out removes the note.
	function hasAccount() {
		try {
			return !!(localStorage.getItem("last-wid-md") || localStorage.getItem("WALid"));
		} catch (e) {
			return false;
		}
	}

	// Asks the browser to keep WhatsApp's data for good. Otherwise it may remove a site's databases when the disk
	// is nearly full, and WhatsApp then asks to be linked again. WhatsApp asks once, perhaps before it was allowed.
	async function keepStorage() {
		const storage = navigator.storage;
		if (!storage || !storage.persist) {
			return false;
		}
		return (await storage.persisted()) || (await storage.persist());
	}

	// What is left of WhatsApp's data; no contents, only what is there.
	async function storageState() {
		const state = { page: location.pathname, account: hasAccount(), kept: null, databases: null };
		try {
			state.kept = await navigator.storage.persisted();
			state.databases = (await indexedDB.databases()).map((d) => d.name).sort();
		} catch (e) {
			state.error = String(e && e.name);
		}
		return state;
	}

	// Asks WhatsApp for the 8-character code to type on the phone, instead of scanning the QR code.
	// The phone shows a notification asking for it.
	function linkingApi() {
		try {
			return req("WAWebAltDeviceLinkingApi") || null;
		} catch (e) {
			return null;
		}
	}

	async function requestLinkCode(phone) {
		const digits = String(phone || "").replace(/[^0-9]/g, "");
		if (digits.length < 6) {
			throw new Error("badNumber");
		}
		// The login page loads its linking code a moment after it shows the QR code.
		let linking = linkingApi();
		for (let i = 0; !linking && i < 40; i++) {
			await new Promise((resolve) => setTimeout(resolve, 500));
			linking = linkingApi();
		}
		if (!linking) {
			throw new Error("notReady");
		}
		linking.setPairingType("ALT_DEVICE_LINKING");
		// Just after the login page appears, its linking code is there but not set up yet, and refuses;
		// it is ready a few seconds later.
		for (let attempt = 0; ; attempt++) {
			try {
				await linking.initializeAltDeviceLinking();
				break;
			} catch (e) {
				if (attempt >= 20) {
					throw e;
				}
				await new Promise((resolve) => setTimeout(resolve, 1000));
			}
		}
		return String(await linking.startAltLinkingFlow(digits, true));
	}

	// Unlinks this browser from the phone's linked devices, as "Log out" in WhatsApp Web does.
	async function logout() {
		await req("WAWebSocketModel").Socket.logout();
		return true;
	}

	// Chats ----------------------------------------------------------------------------------------------

	function isListedChat(chat) {
		const server = chat.id && chat.id.server;
		return server !== "broadcast" && server !== "newsletter";
	}

	// Newer WhatsApp versions have no isGroup on chats; group ids end in @g.us.
	function isGroupChat(chat) {
		return !!(chat.isGroup || (chat.id && chat.id.server === "g.us"));
	}

	function chatTitle(chat) {
		return (
			chat.formattedTitle ||
			chat.name ||
			(chat.contact && chat.contact.formattedName) ||
			(chat.id.server === "lid" ? contactName(chat.id) : chat.id.user) ||
			""
		);
	}

	// Sending to "status@broadcast" posts the user's own status; that chat is not in the chat list.
	function chatOrStatus(chatId) {
		return chatId === "status@broadcast" ? req("WAWebStatusJidUtils").getStatusChat() : getChat(chatId);
	}

	// Channels are not in Chat but in their own collection; they open, read and react like chats.
	function anyChat(chatId) {
		const C = collections();
		const chat = C.Chat.get(chatId) || (C.WAWebNewsletterCollection && C.WAWebNewsletterCollection.get(chatId));
		if (!chat) {
			throw new Error("chatNotFound");
		}
		return chat;
	}

	// Not a locked chat, until the user gave their secret code.
	function getChat(chatId) {
		const chat = anyChat(chatId);
		if (isShut(chat)) {
			throw new Error("chatLocked");
		}
		return chat;
	}

	function isShut(chat) {
		if (!chat.isLocked) {
			return false;
		}
		try {
			return !req("WAWebChatLockUtils").chatIsAccessible(chat);
		} catch (e) {
			return true;
		}
	}

	// Whether two ids are the same person's: WhatsApp knows people by a phone number id and a newer "lid".
	function isSamePerson(a, b) {
		const idsOf = (id) => [String(id), alternateStatusId(id)].filter(Boolean);
		const ids = idsOf(a);
		const me = myIdSet();
		return idsOf(b).some((id) => ids.includes(id)) || (me.has(String(a)) && me.has(String(b)));
	}

	// The chat to send to. WhatsApp moves chats with one person from their phone number to their lid, and the
	// one in memory can then be missing from its database: sending to it fails with "Lid is missing in chat
	// table". So the chat is looked up as WhatsApp does when the user opens one, which also asks its server
	// for a lid it does not know yet. This comes before sending, never after a failure: by then the message
	// may already be in the chat, and it would go out twice.
	async function chatToSendTo(chat) {
		if (!["c.us", "lid"].includes(chat.id?.server) || isAiChat(chat)) {
			return chat;
		}
		try {
			const result = await req("WAWebFindChatAction").findOrCreateLatestChat(chat.id);
			const found = (result && result.chat) || result;
			const current = found && found.id && (collections().Chat.get(String(found.id)) || found);
			// Never to someone else, whatever WhatsApp answers.
			return current && isSamePerson(chat.id, current.id) ? current : chat;
		} catch (e) {
			// WhatsApp then says itself why this chat cannot be sent to.
			return chat;
		}
	}

	// Sends with the chat to send to. When that is another one than the add-on asked for, the add-on is told
	// once it is sent, so its window goes on in the chat the message is in.
	async function sendIn(asked, send) {
		const chat = await chatToSendTo(asked);
		await watchSending();
		sendErrors.delete(String(chat.id));
		let result;
		try {
			result = await send(chat);
		} catch (e) {
			// WhatsApp's own page asks here whether to unblock them.
			throw /contact is blocked/i.test((e && e.message) || "") ? new Error("sendFailed:contact_blocked") : e;
		}
		if (String(chat.id) !== String(asked.id)) {
			try {
				emit({ type: "chatMoved", chatId: String(asked.id), chat: chatInfo(chat) });
			} catch (e) {
				// It is sent: failing now would make the user send it again.
			}
		}
		checkSent(result, chat);
		return result;
	}

	// Why a message was not sent. WhatsApp's page only learns that it was not ("unknown_error"), so what went
	// wrong while it encrypted, uploaded or sent is noted on its way, for each chat.
	const sendErrors = new Map();
	// WhatsApp loads the code that sends with the first message; without a connection that never ends.
	const SEND_CODE_WAIT_MS = 5000;
	let watchedSending = null;
	let watchingUploads = false;

	async function watchSending() {
		try {
			if (!watchedSending) {
				let timer = null;
				const late = new Promise((resolve) => {
					timer = setTimeout(resolve, SEND_CODE_WAIT_MS);
				});
				await Promise.race([loadBundle("WAWebSendMsgJob"), late]);
				clearTimeout(timer);
			}
			const job = req("WAWebSendMsgJob");
			if (!watchedSending || job.encryptAndSendMsg !== watchedSending.watched) {
				const original = job.encryptAndSendMsg;
				const watched = async function (record) {
					try {
						return await original.apply(this, arguments);
					} catch (e) {
						noteSendError(record && record.data, e);
						throw e;
					}
				};
				job.encryptAndSendMsg = watched;
				watchedSending = { job: job, original: original, watched: watched };
			}
		} catch (e) {
			// WhatsApp changed: messages are sent all the same, and a failure has less to say.
		}
		try {
			if (!watchingUploads) {
				on(req("WAWebMediaUploadEvents").MediaUploadEvents, "upload_failed", (m, stage) => {
					noteSendError(m, new Error("upload failed: " + stage));
				});
				watchingUploads = true;
			}
		} catch (e) {
			// As above.
		}
	}

	function unwatchSending() {
		if (watchedSending && watchedSending.job.encryptAndSendMsg === watchedSending.watched) {
			watchedSending.job.encryptAndSendMsg = watchedSending.original;
		}
		watchedSending = null;
	}

	function noteSendError(m, error) {
		const chatId = m && m.id && m.id.remote && String(m.id.remote);
		// The first is the cause; what fails after it only follows from it.
		if (chatId && !sendErrors.has(chatId)) {
			sendErrors.set(chatId, error);
		}
	}

	// Throws when WhatsApp says a message did not go out, with everything known about why: its own words, the
	// number its server refused it with, and the error behind it. Never with a phone number, as it is logged.
	function checkSent(result, chat) {
		const answers = (Array.isArray(result) ? result : [result]).filter((a) => a && a.messageSendResult);
		const failed = answers.find((a) => a.messageSendResult !== "OK");
		if (!failed) {
			return;
		}
		const error = chat && sendErrors.get(String(chat.id));
		const refused = failed.ackErrorCode || (error && error.ackErrorCode);
		const reasons = [failed.messageSendResult, failed.failureReason, refused && "server " + refused];
		if (error) {
			reasons.push(`${error.name || "Error"}: ${error.message || error}`);
		} else {
			reasons.push(failed.failureErrorName);
		}
		const words = reasons.filter(Boolean).join("; ");
		throw new Error("sendFailed:" + words.replace(/\d{5,}/g, "…").replace(/\s+/g, " ").slice(0, 400));
	}

	// Newer WhatsApp versions no longer fill in _serialized for message ids; toString() gives the same text.
	function msgId(m) {
		return m.id._serialized || m.id.toString();
	}

	function getMsg(messageId) {
		const C = collections();
		let m = C.Msg.get(messageId);
		if (!m && C.Status) {
			for (const status of C.Status.getModelsArray()) {
				const found = status.msgs && status.msgs.get(messageId);
				if (found) {
					m = found;
					break;
				}
			}
		}
		if (!m) {
			throw new Error("messageNotFound");
		}
		return m;
	}

	// The level WhatsApp gives a business whose name it has checked.
	const VERIFIED_HIGH = 2;

	// A person's phone number, also for people known only by their newer id (lid); null when hidden.
	function phoneWidOf(id) {
		if (!id) {
			return null;
		}
		if (id.server === "c.us") {
			return id;
		}
		if (id.server === "lid") {
			try {
				return req("WAWebApiContact").getPhoneNumber(id) || null;
			} catch (e) {
				return null;
			}
		}
		return null;
	}

	function memberPhone(id) {
		const phone = phoneWidOf(id);
		return phone && /^[0-9]+$/.test(phone.user) ? "+" + phone.user : "";
	}

	function contactUsername(contact) {
		const username = typeof contact?.username === "string" ? contact.username.trim().replace(/^@/, "") : "";
		return /^[A-Za-z0-9._]{3,35}$/.test(username) ? "@" + username : "";
	}

	// The contact WhatsApp keeps for an id, or just the id when it keeps none.
	function contactOf(wid) {
		const id = typeof wid === "string" ? req("WAWebWidFactory").createWid(wid) : wid;
		return collections().Contact.get(id) || { id: id };
	}

	// A person's name as WhatsApp shows it: the name the user saved, else a business name WhatsApp has
	// verified, else "~" and the name people give themselves, so a stranger calling themselves "Mom" or
	// "Bank" is not taken for a saved contact. The phone number comes before "~" when the user wants it, as
	// in WhatsApp; someone with no name of their own is always their number.
	// (Contacts no longer have formattedName; WhatsApp works it out in WAWebFrontendContactGetters.)
	// pushname is the name a message came with, for when the contact has none. Unless plain is set, a
	// name people gave themselves ends in words saying they are not a contact: NVDA reads "~" only at its
	// higher punctuation levels, and "~Mom" would otherwise sound like a contact saved as "Mom".
	function personName(contact, pushname, plain) {
		if (!contact) {
			return null;
		}
		const text = (value) => String(value || "").trim();
		const phone = phoneWidOf(contact.id);
		const known = [contact];
		if (phone && String(phone) !== String(contact.id)) {
			// The name may be saved under the number rather than under the newer id.
			const byNumber = collections().Contact.get(phone);
			if (byNumber) {
				known.push(byNumber);
			}
		}
		for (const c of known) {
			if (text(c.name)) {
				return text(c.name);
			}
		}
		for (const c of known) {
			if (c.verifiedLevel === VERIFIED_HIGH && text(c.verifiedName)) {
				return text(c.verifiedName);
			}
		}
		let own = "";
		for (const c of known) {
			own = own || text(c.pushname);
		}
		own = own || text(pushname);
		for (const c of known) {
			own = own || text(c.verifiedName);
		}
		const number = phone && phone.user ? "+" + phone.user : "";
		if (own) {
			// The number before "~" is the user's choice.
			const name = showNumbers && number ? number + " ~" + own : "~" + own;
			return plain || !notContact ? name : name + " (" + notContact + ")";
		}
		return number || null;
	}

	// Whether people outside the contacts are named with their phone number before "~" and their name.
	let showNumbers = false;
	// The words after a name people gave themselves, in the user's language, such as "not a contact".
	let notContact = "";

	function setShowNumbers(on, notContactWords, unknownWords) {
		showNumbers = !!on;
		if (typeof notContactWords === "string") {
			notContact = notContactWords.trim();
		}
		if (typeof unknownWords === "string") {
			unknownPerson = unknownWords.trim();
		}
		return showNumbers;
	}

	// What a mention of someone WhatsApp has no name or number for says, in the user's language.
	let unknownPerson = "";

	function widOf(id) {
		return typeof id === "string" ? req("WAWebWidFactory").createWid(id) : id;
	}

	// The name someone's messages in this chat came with, for people WhatsApp keeps no contact for.
	function nameInChat(m, wid) {
		try {
			const chat = collections().Chat.get(m.id.remote);
			const id = String(wid);
			const theirs = chat.msgs.getModelsArray().find((x) => x.notifyName && String(x.author || "") === id);
			return theirs ? theirs.notifyName : "";
		} catch (e) {
			return "";
		}
	}

	// Who a mention names. The user is their own name alone: they are nobody's stranger to themselves.
	function mentionedName(m, wid) {
		const contact = contactOf(wid);
		try {
			if (myIdSet().has(String(wid))) {
				const own = String(contact.name || contact.pushname || "").trim();
				if (own) {
					return own;
				}
			}
		} catch (e) {}
		let name = personName(contact);
		if (!name || /^\+[0-9]+$/.test(name)) {
			name = personName(contact, nameInChat(m, wid)) || name;
		}
		return name || contactUsername(contact).slice(1) || unknownPerson || String(wid.user || wid);
	}

	// The person or group a number in a text stands for, only if WhatsApp knows them: quotes and replies
	// come without the list of who they mention.
	function knownByNumber(number, server) {
		const C = collections();
		for (const s of server ? [server.slice(1)] : ["lid", "c.us", "g.us"]) {
			try {
				if (s === "g.us") {
					const group = C.Chat.get(number + "@g.us");
					if (group) {
						return { label: chatTitle(group), wid: null };
					}
					continue;
				}
				const wid = widOf(number + "@" + (s === "s.whatsapp.net" ? "c.us" : s));
				if (C.Contact.get(wid) || (s === "lid" && phoneWidOf(wid))) {
					return { label: null, wid: wid };
				}
			} catch (e) {
				// Not an id WhatsApp can make sense of.
			}
		}
		return null;
	}

	// Mentions arrive as "@" and a number, which may be the person's hidden id or a group's, not their phone
	// number. What each stands for, by how it is written: its name, and the id when m says it is a mention.
	function mentionLabels(m, text) {
		const labels = new Map();
		if (!text || !text.includes("@")) {
			return labels;
		}
		const listed = new Map();
		for (const id of m.mentionedJidList || []) {
			try {
				const wid = widOf(id);
				// Written with their phone number though listed by the hidden id, or the other way round.
				const phone = phoneWidOf(wid);
				for (const known of [wid, phone]) {
					if (known && known.user && !listed.has(String(known.user))) {
						listed.set(String(known.user), wid);
					}
				}
			} catch (e) {}
		}
		const groups = new Map();
		for (const group of m.groupMentions || []) {
			const id = String((group && group.groupJid) || "");
			if (id && group.groupSubject) {
				groups.set(id.split("@")[0], String(group.groupSubject));
			}
		}
		const people = new Map();
		// Only whole numbers: a mention of 62812 is not in "@6281234567".
		for (const match of text.matchAll(/@([0-9]{5,20})(?![0-9])(@(?:lid|g\.us|c\.us|s\.whatsapp\.net|bot)(?!\w))?/g)) {
			const [written, number, server] = match;
			if (labels.has(written)) {
				continue;
			}
			const wid = listed.get(number) || null;
			let label = groups.get(number) || null;
			let person = wid;
			if (!label && !wid) {
				// Not after a letter or digit, where it is part of an address.
				const found = /[\w.]$/.test(text.slice(0, match.index)) ? null : knownByNumber(number, server);
				if (!found) {
					continue;
				}
				label = found.label;
				person = found.wid;
			}
			label = label || mentionedName(m, person);
			// Two people of the same name stay apart, also when the text is edited and sent again.
			const who = person ? String(person) : number;
			const base = label;
			for (let n = 2; people.has(label) && people.get(label) !== who; n++) {
				label = base + " " + n;
			}
			people.set(label, who);
			labels.set(written, { label: label, wid: wid });
		}
		return labels;
	}

	// A message's text with the names of the people and groups it mentions.
	function withMentionNames(m, text) {
		let out = text;
		// The longest first: "@123@g.us" before "@123".
		const labels = [...mentionLabels(m, text)].sort((a, b) => b[0].length - a[0].length);
		if (!labels.length) {
			return out;
		}
		const names = new Map(labels.map(([written, found]) => [written, found.label]));
		const pattern = labels.map(([written]) => written.replace(/\./g, "\\.")).join("|");
		out = text.replace(new RegExp("(?:" + pattern + ")(?![0-9])", "g"), (written) => "@" + names.get(written));
		return out;
	}

	// The people a message mentions, for the add-on to open their info: not the user, and nobody twice.
	function mentionedPeople(m) {
		const people = new Map();
		for (const id of m.mentionedJidList || []) {
			try {
				const wid = widOf(id);
				if (!myIdSet().has(String(wid))) {
					people.set(String(wid), { id: String(wid), name: mentionedName(m, wid) });
				}
			} catch (e) {}
		}
		return [...people.values()];
	}

	function senderName(m) {
		if (m.id.fromMe) {
			return null;
		}
		// Without a sender, a personal chat's own title names the other person (remoteTitle).
		try {
			return personName(m.senderObj || (m.author ? contactOf(m.author) : null), m.notifyName);
		} catch (e) {
			return null;
		}
	}

	// In a personal chat WhatsApp may not know a sender object; the chat's name is the other person's name.
	function remoteTitle(m) {
		try {
			const chat = m.id.remote && collections().Chat.get(m.id.remote);
			return chat && !isGroupChat(chat) ? chatTitle(chat) : null;
		} catch (e) {
			return null;
		}
	}

	// The reactions on a message: each emoji, how many people chose it, and whether the user did.
	// WhatsApp keeps them by message id; they are loaded when the chat is opened in its view.
	function reactionSummary(model) {
		try {
			const list = model && model.reactions;
			const items = list ? (list.getModelsArray ? list.getModelsArray() : Array.from(list)) : [];
			return items
				.map((r) => {
					const senders = r.senders;
					const count = senders ? (typeof senders.length === "number" ? senders.length : 0) : 0;
					return { emoji: r.aggregateEmoji || String(r.id || ""), count: count, mine: !!r.hasReactionByMe };
				})
				.filter((r) => r.emoji && r.count > 0);
		} catch (e) {
			return [];
		}
	}

	function reactionsOf(m) {
		try {
			if (m.id.remote && m.id.remote.server === "newsletter") {
				return channelReactions(m);
			}
			return reactionSummary(collections().Reactions.get(m.id));
		} catch (e) {
			return [];
		}
	}

	const MEDIA_TYPES = new Set(["image", "video", "document", "ptt", "audio", "sticker", "ptv"]);

	function messageInfo(m) {
		const type = m.type;
		if (isScheduleNotice(m)) {
			return {
				id: msgId(m),
				chatId: m.id.remote && m.id.remote._serialized,
				fromMe: !!m.id.fromMe,
				byMe: true,
				type: "schedule_notice",
				notice: SCHEDULE_NOTICES[m.subtype],
				t: messageTime(m),
			};
		}
		if (isGroupNotice(m)) {
			return noticeInfo(m);
		}
		if (isGroupDeparture(m)) {
			const actor = m.author || (m.recipients || [])[0];
			return {
				id: msgId(m),
				chatId: m.id.remote && m.id.remote._serialized,
				fromMe: !!m.id.fromMe,
				type: "group_departure",
				t: messageTime(m),
				sender: actor ? contactName(actor) : "",
			};
		}
		if (isChatLine(m)) {
			return {
				id: msgId(m),
				chatId: m.id.remote && m.id.remote._serialized,
				fromMe: !!m.id.fromMe,
				byMe: !!m.id.fromMe,
				type: "chat_line",
				t: messageTime(m),
				text: whatsAppWords(m),
			};
		}
		const info = {
			id: msgId(m),
			chatId: m.id.remote && m.id.remote._serialized,
			fromMe: !!m.id.fromMe,
			type: type,
			t: messageTime(m),
			sender: senderName(m) || (m.id.fromMe ? null : remoteTitle(m)),
			ack: typeof m.ack === "number" ? m.ack : null,
			text: "",
			caption: "",
			filename: "",
			duration: m.duration ? Number(m.duration) || 0 : 0,
			isForwarded: !!m.isForwarded,
			starred: !!m.star,
			reactions: reactionsOf(m),
		};
		if (type === "chat") {
			info.text = withMentionNames(m, m.body || "");
		} else if (MEDIA_TYPES.has(type)) {
			// For media, body holds a thumbnail, not text.
			info.caption = withMentionNames(m, m.caption || "");
			info.filename = m.filename || "";
		} else if (type === "location") {
			info.text = m.loc || "";
		} else if (type === "vcard") {
			info.text = m.vcardFormattedName || "";
		} else if (type === "poll_creation") {
			info.text = m.pollName || "";
			info.poll = {
				options: (m.pollOptions || []).length,
				multiple: (m.pollSelectableOptionsCount || 0) !== 1,
				votes: pollVotes(m).length,
			};
		}
		if ((m.mentionedJidList || []).length) {
			info.mentions = mentionedPeople(m);
		}
		if (m.isGif) {
			info.gif = true;
		}
		if (m.isViewOnce) {
			info.viewOnce = true;
		}
		if (m.latestEditMsgKey && !isAiAnswer(m)) {
			info.edited = true;
		}
		if (isAiWriting(m)) {
			// Said once it is finished, not while Meta AI writes it.
			info.aiWriting = true;
		}
		if (m.replyCount > 0) {
			// Replies to a community announcement, which WhatsApp calls comments.
			info.replies = Number(m.replyCount) || 0;
		}
		try {
			const pin = req("WAWebPinInChatCollection").PinInChatCollection.getByParentMsgKey(m.id);
			info.pinned = !!(pin && req("WAWebPinInChatCollection").isPinValid(pin));
		} catch (e) {}
		if (type === "event_creation") {
			info.text = m.eventName || "";
			info.event = {
				start: m.eventStartTime || 0,
				canceled: !!m.isEventCanceled,
			};
		}
		if (!info.text && !info.caption && !MEDIA_TYPES.has(type) && type !== "chat") {
			// Left empty without them: the add-on names the type instead.
			info.text = whatsAppWords(m);
		}
		if (m.quotedMsg) {
			try {
				// The quote is plain data without an id; who wrote it is in quotedParticipant.
				const q = m.quotedMsg;
				const author = m.quotedParticipant ? String(m.quotedParticipant) : "";
				const fromMe = q.id ? !!q.id.fromMe : !!author && myIdSet().has(author);
				info.quoted = {
					text: withMentionNames(
						{ mentionedJidList: q.mentionedJidList, groupMentions: q.groupMentions, id: m.id },
						(q.type === "chat" ? q.body : q.caption) || q.pollName || q.eventName || "",
					),
					type: q.type,
					duration: Number(q.duration) || 0,
					filename: q.filename || "",
					sender: fromMe ? null : author ? contactName(author) : remoteTitle(m),
					fromMe: fromMe,
				};
			} catch (e) {
				// A quote that cannot be read is left out.
			}
		}
		return info;
	}

	// A channel post's reactions are counts only: channels do not say who reacted.
	function channelReactions(m) {
		const r = req("WAWebNewsletterReactionCollection").NewsletterMessageReactionsCollection.get(m.id);
		return r && r.reactionCountMap
			? [...r.reactionCountMap].map(([emoji, count]) => ({ emoji: emoji, count: count, mine: r.myReaction === emoji }))
			: [];
	}

	function chatInfo(chat) {
		const msgs = chat.msgs ? chat.msgs.getModelsArray() : [];
		let last = null;
		for (let i = msgs.length - 1; i >= 0; i--) {
			const candidate = msgs[i];
			if ((!last || messageTime(candidate) > messageTime(last)) && isRegularMessage(candidate)) {
				last = candidate;
			}
		}
		const info = {
			id: chat.id._serialized || chat.id.toString(),
			title: chatTitle(chat),
			isGroup: isGroupChat(chat),
			unread: Math.max(0, chat.unreadCount || 0),
			// Marked unread by the user, as WhatsApp's menu does, which leaves the count at 0.
			markedUnread: !!chat.markedUnread,
			t: chat.t || 0,
			pinned: !!chat.pin,
			archived: !!chat.archive,
			locked: !!chat.isLocked,
			muted: isMutedChat(chat),
			favorite: !!chat.isFavorite,
			// Meta AI: no presence to watch, and its answers are said once written.
			isAi: isAiChat(chat),
			last: last ? messageInfo(last) : null,
			disappearing: 0,
			ongoingCall: false,
		};
		if (isGroupChat(chat)) {
			// A community's announcement group: its announcements take replies (Alt+R).
			// (Meta AI is not a group; isAi is set for every chat below.)
			info.announcementGroup = isAnnouncementGroup(chat);
			// Whether the user may send messages here: not after leaving the group, and only as an admin
			// where its settings let only admins send, as in announcement groups.
			info.left = !!chat.isReadOnly;
			info.canSend = !chat.isReadOnly;
			try {
				const gm = chat.groupMetadata;
				if (gm && gm.announce && !gm.participants.iAmAdmin()) {
					info.canSend = false;
				}
			} catch (e) {}
			try {
				info.ongoingCall = !!req("WAWebVoipOngoingCallCollection").WAWebVoipOngoingCallCollection.getByChat(chat);
			} catch (e) {}
		}
		try {
			// Seconds after which new messages disappear, when someone turned that on; 0 when off.
			info.disappearing = Number(chat.ephemeralDuration) || 0;
		} catch (e) {}
		if (chat.id.server === "newsletter") {
			const md = chat.newsletterMetadata || {};
			const expiry = chat.muteExpiration || 0;
			info.isChannel = true;
			info.title = chat.name || md.name || "";
			info.muted = expiry === -1 || expiry * 1000 > Date.now();
			info.canPost = md.membershipType === "admin" || md.membershipType === "owner";
			info.followers = md.size || 0;
			info.verified = !!md.verified;
		} else if (chat.groupType && chat.groupType !== "DEFAULT") {
			info.groupType = String(chat.groupType);
		}
		return info;
	}

	// Locked chats are in neither list but in one of their own, as in WhatsApp, which needs the secret code.
	function chats(options) {
		const archived = !!(options && options.archived);
		const locked = !!(options && options.locked);
		const C = collections();
		let statuses = new Map();
		try {
			statuses = chatStatuses(C);
		} catch (e) {
			// The chat list still works if the status store has not loaded.
		}
		return C.Chat.getModelsArray()
			.filter((c) => isListedChat(c) && !!c.isLocked === locked && (locked ? !isShut(c) : !!c.archive === archived))
			.sort((a, b) => (b.pin || 0) - (a.pin || 0) || (b.t || 0) - (a.t || 0))
			.map((chat) => {
				const info = chatInfo(chat);
				const status = !info.isGroup && statuses.get(info.id);
				if (status) {
					info.status = status;
				}
				return info;
			});
	}

	// Messages from different chats, each with its chat's name, without those in chats that are locked now.
	function outsideLockedChats(messages) {
		const result = [];
		for (const m of messages) {
			const chat = req("WAWebFrontendMsgGetters").getChat(m);
			if (!chat || !isShut(chat)) {
				result.push({ ...messageInfo(m), chatTitle: chat ? chatTitle(chat) : "" });
			}
		}
		return result;
	}

	// Messages -------------------------------------------------------------------------------------------

	// What WhatsApp keeps for itself: votes, reactions, edits and the like, which show on the message they are for.
	const HIDDEN_TYPES = new Set([
		"e2e_notification", "notification_template", "gp2", "protocol", "ciphertext", "history_bundle", "debug",
		"debug_placeholder", "event_edit_encrypted", "event_response", "keep_in_chat", "loading_media",
		"message_edit_encrypted", "pin_message", "poll_add_option_decrypted", "poll_add_option_encrypted",
		"poll_edit_encrypted", "poll_update", "reaction", "reaction_enc", "guest_upsell_system_msg",
	]);

	// Lines about the chat rather than messages in it, such as that someone pinned a message. They say who did it
	// themselves; those WhatsApp has no words for are left out.
	const LINE_TYPES = new Set(["notification", "broadcast_notification", "pinned_message"]);

	function isChatLine(m) {
		return LINE_TYPES.has(m.type) && !isScheduleNotice(m) && !!whatsAppWords(m);
	}

	function whatsAppWords(m) {
		try {
			return String(req("WAWebFormatMsgText")({ msg: m }) || "").trim();
		} catch (e) {
			return "";
		}
	}

	// What WhatsApp writes in a chat when the user, and only they, scheduled a message or took one back.
	const SCHEDULE_NOTICES = { scheduled_message_created: "created", scheduled_message_deleted: "deleted" };

	function isScheduleNotice(m) {
		return m.type === "notification" && m.subtype in SCHEDULE_NOTICES;
	}

	function messageTime(m) {
		return Number(m.t) || 0;
	}

	function isGroupDeparture(m) {
		return m.type === "gp2" && m.subtype === "leave";
	}

	// What WhatsApp writes in a group's messages when something about the group changes: someone added or removed,
	// a new name, description or photo, and its settings.
	function isGroupNotice(m) {
		return m.type === "gp2" && m.subtype !== "leave";
	}

	// The notices the add-on words itself, in the user's language and with the names it uses everywhere else.
	const WORDED_NOTICES = new Set([
		"add", "invite", "remove", "promote", "demote", "subject", "description", "picture", "create", "announce",
		"restrict", "member_add_mode", "member_link_mode", "membership_approval_mode", "ephemeral", "revoke_invite",
		"parent_group_description", "membership_approval_request", "created_membership_requests",
		"revoked_membership_requests", "join_flood_notification", "hidden_group", "group_default_reactions",
		"member_share_group_history_mode", "membership_form", "general_chat_auto_add_disabled",
		"allow_admin_reports", "no_frequently_forwarded",
	]);

	// The many ways into a group, most of them of communities, which all say that someone came in: by themselves
	// or through someone else. Also who became an admin with the community.
	const NOTICES_LIKE = new Map([
		["linked_group_join", "invite"],
		["invite_auto_add", "invite"],
		["v4_add_invite_join", "invite"],
		["subgroup_admin_triggered_invite_auto_add", "invite"],
		["community_invite_rich", "invite"],
		["community_invite_auto_add_rich", "invite"],
		["sub_group_invite_rich", "invite"],
		["auto_add", "add"],
		["default_sub_group_admin_add", "add"],
		["subgroup_admin_triggered_auto_add", "add"],
		["community_participant_add_rich", "add"],
		["sub_group_participant_add_rich", "add"],
		["general_chat_add", "add"],
	]);

	// What a notice is to the add-on. One that names nobody stays what it is, in WhatsApp's words.
	function noticeKind(m) {
		return ((m.recipients || []).length && NOTICES_LIKE.get(m.subtype)) || m.subtype;
	}

	// WhatsApp's words for the other notices. Names in them are pieces of its page, which its own conversion to
	// text leaves out without a word, so they are put in here.
	function noticePartText(part) {
		if (part === null || part === undefined || typeof part === "boolean") {
			return "";
		}
		if (typeof part !== "object") {
			return String(part);
		}
		if (Array.isArray(part)) {
			return part.map(noticePartText).join("");
		}
		if (typeof part.getContents === "function") {
			return noticePartText(part.getContents());
		}
		if (part.props) {
			const { contactId, text, children } = part.props;
			return contactId ? contactName(contactId) : noticePartText(text === undefined ? children : text);
		}
		return "";
	}

	function noticeText(m) {
		try {
			return noticePartText(req("WAWebFormatMsgText")({ msg: m })).trim();
		} catch (e) {
			return "";
		}
	}

	function isShownNotice(m) {
		try {
			// Some are kept only for WhatsApp itself. It shows more than those it marks VISIBLE, such as people who
			// joined, so it is asked.
			if (
				m.viewMode &&
				!req("WAWebViewModeUtils").isViewModeVisibleInSurface(
					req("WAWebViewMode.flow").ViewModeSurface.CHAT,
					m.viewMode
				)
			) {
				return false;
			}
		} catch (e) {
			// A WhatsApp that does not tell them apart.
		}
		return WORDED_NOTICES.has(noticeKind(m)) || !!noticeText(m);
	}

	function noticeInfo(m) {
		let mine = new Set();
		try {
			mine = myIdSet();
		} catch (e) {
			// Not loaded yet: the user is named like anyone else, rather than the chat not opening.
		}
		const kind = noticeKind(m);
		let recipients = m.recipients || [];
		let by = m.author;
		if (kind === "created_membership_requests") {
			// Who asked, then the people they want added.
			const asked = (m.templateParams || []).map((id) => req("WAWebWidFactory").createWid(String(id)));
			by = asked[0] || by;
			recipients = asked.slice(1);
		}
		const people = recipients.map(String);
		const author = by ? String(by) : "";
		const byMe = mine.has(author);
		const setting = (m.templateParams || [])[0];
		const isText = ["subject", "create", "picture"].includes(m.subtype);
		return {
			id: msgId(m),
			chatId: m.id.remote && m.id.remote._serialized,
			fromMe: !!m.id.fromMe,
			type: "group_notice",
			t: messageTime(m),
			notice: kind,
			byMe: byMe,
			sender: author && !byMe ? contactName(by) : "",
			// Who it happened to: the others by name, and whether the user is one of them.
			people: recipients.filter((id) => !mine.has(String(id))).map(contactName),
			withMe: people.some((id) => mine.has(id)),
			// Someone who came in by themselves.
			joined: people.length === 1 && people[0] === author,
			value: String((isText ? m.body : setting === undefined || setting === null ? m.body : setting) || ""),
			text: WORDED_NOTICES.has(kind) ? "" : noticeText(m),
		};
	}

	// WhatsApp keeps a scheduled message among the chat's own until its time, marked so its page leaves it out.
	function isWaitingScheduled(m) {
		return !!m.isScheduledMsg && m.viewMode === req("WAWebViewMode.flow").ViewModeType.SCHEDULED_MESSAGE;
	}

	function isRegularMessage(m) {
		return !HIDDEN_TYPES.has(m.type) && !LINE_TYPES.has(m.type) && !m.isNotification && !isAiPlaceholder(m) && !isWaitingScheduled(m);
	}

	function isVisibleMessage(m, chat) {
		if (isGroupNotice(m)) {
			return isGroupChat(chat) && isShownNotice(m);
		}
		if (!isGroupDeparture(m)) {
			return isRegularMessage(m) || isScheduleNotice(m) || isChatLine(m);
		}
		// WhatsApp shows voluntary departures only to group admins. Display its actual notice.
		try {
			return isGroupChat(chat) && !!chat.groupMetadata.participants.iAmAdmin();
		} catch (e) {
			return false;
		}
	}

	function visibleMessages(chat) {
		// History sync can append older call records after current messages in the model collection.
		return chat.msgs.getModelsArray()
			.filter((m) => isVisibleMessage(m, chat))
			.sort((a, b) => messageTime(a) - messageTime(b));
	}

	// Meta AI ---------------------------------------------------------------------------------------------
	// Meta AI writes its answers bit by bit: WhatsApp adds the answer at once and edits it as it is
	// written, botEditType "last" marking the finished one. Those edits are not edits by a person.

	function isAiChat(chat) {
		try {
			return !!req("WAWebBotUtils").isAnyMetaAiBot(chat.id);
		} catch (e) {
			return false;
		}
	}

	function isAiAnswer(m) {
		return !!(m && (m.botResponseId || m.botEditType || m.type === "rich_response"));
	}

	// An answer still being written. Older answers have no botEditType, or "last".
	function isAiWriting(m) {
		return isAiAnswer(m) && !!m.botEditType && m.botEditType !== "last";
	}

	// The empty message Meta AI shows while it starts to answer, which says nothing.
	function isAiPlaceholder(m) {
		if (!m || (m.id && m.id.fromMe) || MEDIA_TYPES.has(m.type)) {
			return false;
		}
		try {
			const chat = m.id.remote && collections().Chat.get(m.id.remote);
			if (!chat || !isAiChat(chat)) {
				return false;
			}
			if (chat.botInitialTypingIndicatorMsgId && String(chat.botInitialTypingIndicatorMsgId) === msgId(m)) {
				return true;
			}
		} catch (e) {
			return false;
		}
		return !isAiAnswer(m) && !String(m.body || m.caption || "").trim();
	}

	async function loadEarlierOnce(chat) {
		const before = chat.msgs.length;
		try {
			await req("WAWebChatLoadMessages").loadEarlierMsgs({ chat: chat });
		} catch (e) {
			return 0;
		}
		return chat.msgs.length - before;
	}

	// The last count messages, with the group's notices among them. Those are not counted, as WhatsApp does not
	// count them as unread: the first unread message must be reached however many people joined since.
	function lastMessages(all, count) {
		let start = all.length;
		for (let left = count; start > 0 && left > 0; start--) {
			if (!isGroupNotice(all[start - 1])) {
				left--;
			}
		}
		return all.slice(start);
	}

	async function messages(chatId, count) {
		const chat = getChat(chatId);
		const enough = () => visibleMessages(chat).filter((m) => !isGroupNotice(m)).length >= count;
		for (let i = 0; i < 4 && !enough(); i++) {
			if ((await loadEarlierOnce(chat)) === 0) {
				break;
			}
		}
		return lastMessages(visibleMessages(chat), count).map(messageInfo);
	}

	// beforeTime finds the place when the message itself is gone, such as one deleted meanwhile.
	async function loadEarlier(chatId, beforeId, beforeTime) {
		const chat = getChat(chatId);
		await loadEarlierOnce(chat);
		const all = visibleMessages(chat);
		const index = all.findIndex((m) => msgId(m) === beforeId);
		const earlier = index >= 0 ? all.slice(0, index) : all.filter((m) => messageTime(m) < (beforeTime || 0));
		return earlier.map(messageInfo);
	}

	// The user's own ids: WhatsApp knows the user by a phone number id and a newer "lid".
	function myIdSet() {
		const me = req("WAWebUserPrefsMeUser");
		const ids = new Set();
		for (const getter of ["getMaybeMeLidUser", "getMaybeMePnUser"]) {
			try {
				const wid = me[getter]();
				if (wid) {
					ids.add(wid.toString());
				}
			} catch (e) {
				// Older or newer WhatsApp versions may lack one of these.
			}
		}
		return ids;
	}

	// Whether a name is a phone number or one the person gave themselves, not a saved or verified one.
	function unsaved(name) {
		return /^[+~0-9]/.test(name);
	}

	// The people in a group, for @mentions. The user is left out.
	function participants(chatId, includeAbout = false) {
		const chat = getChat(chatId);
		if (!isGroupChat(chat) || !chat.groupMetadata) {
			return [];
		}
		const C = collections();
		const myIds = myIdSet();
		const now = includeAbout ? Date.now() : 0;
		return chat.groupMetadata.participants
			.getModelsArray()
			.map((p) => {
				const contact = C.Contact.get(p.id);
				const id = String(p.id);
				const about = includeAbout ? cachedMemberAbout(id, now) : null;
				const phone = includeAbout ? memberPhone(p.id) : "";
				const username = includeAbout ? contactUsername(contact) : "";
				return {
					id: id,
					...(about ? { about } : {}),
					...(phone ? { phone } : {}),
					...(username ? { username } : {}),
					// Not in the contacts: their phone number and "~" their own name, as WhatsApp shows it, not the hidden id.
					name: contactName(p.id),
					// What an @mention writes in the message box: the name without "not a contact".
					mention: personName(contactOf(p.id), "", true) || String(p.id.user || p.id),
					pushname: (contact && contact.pushname) || "",
					isAdmin: !!(p.isAdmin || p.isSuperAdmin),
					isMe: myIds.has(p.id.toString()) || !!(contact && contact.isMe),
				};
			})
			.filter((p) => !p.isMe)
			// Named people first, then phone numbers and names people gave themselves, as in WhatsApp.
			.sort((a, b) => unsaved(a.name) - unsaved(b.name) || a.name.localeCompare(b.name));
	}

	// The id the add-on gives "@all", which is nobody's own.
	const EVERYONE_ID = "@all";

	// Whether the user may mention everyone in the group with "@all": in larger groups only its admins, from
	// the size WhatsApp sets.
	function canMentionAll(chat) {
		try {
			const people = chat.groupMetadata.participants;
			if (typeof req("WAWebNonJidMentionUtils").hasMentionAll !== "function") {
				return false;
			}
			const adminsOnlyFrom =
				Number(req("WAWebABProps").getABPropConfigValue("admin_only_mention_everyone_group_size")) || 33;
			return !!people.iAmAdmin() || people.length < adminsOnlyFrom;
		} catch (e) {
			// A WhatsApp without it.
			return false;
		}
	}

	// Who the message box offers after "@": the group's people, and whether "@all" is offered too.
	function mentionChoices(chatId) {
		const people = participants(chatId);
		return { people: people, everyone: people.length > 0 && canMentionAll(getChat(chatId)) };
	}

	// Emoji by name, for ":grin" in the message box: WhatsApp's own emoji search, which puts the user's
	// recent emoji first. Its names are English; WhatsApp has none in Indonesian.
	const EMOJI_DICTIONARY = "WAWebLocalesCldrEmojiSuggestionEn";
	let emojiTrie = null;

	async function emojiSuggestions(query, limit) {
		if (!emojiTrie) {
			let dictionary;
			try {
				dictionary = req(EMOJI_DICTIONARY);
			} catch (e) {
				// WhatsApp loads it the first time its emoji panel is searched.
				dictionary = await req("JSResource")(EMOJI_DICTIONARY).load();
			}
			emojiTrie = await req("WAWebEmojiSearch").emojiLocaleDictsToTrie([dictionary.default || dictionary]);
		}
		return req("WAWebEmojiSearch")
			.emojiSearch(String(query || ""), emojiTrie)
			.slice(0, limit || 20);
	}

	// "@Name" becomes "@number" only where the whole name was written: the longest names go first and a
	// letter or digit may not follow, so with "An" and "Andi" in a group, "@Andi" stays Andi's.
	function replaceMentions(text, mentions) {
		const used = new Set();
		const sorted = mentions.slice().sort((a, b) => b.name.length - a.name.length);
		const pattern = sorted.map((m) => m.name.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")).join("|");
		if (!pattern) {
			return { text: text, used: used };
		}
		const numbers = new Map(sorted.map((m) => [m.name, m.number]));
		const result = text.replace(new RegExp("@(" + pattern + ")(?![\\p{L}\\p{N}_])", "gu"), (whole, name) => {
			used.add(name);
			return "@" + numbers.get(name);
		});
		return { text: result, used: used };
	}

	// The add-on shows "@Name"; WhatsApp sends "@" and the person's number, with their ids in the options.
	function mentionInto(options, chat, text, mentions) {
		if (!mentions || !mentions.length || !chat.groupMetadata) {
			return text;
		}
		const participants = chat.groupMetadata.participants.getModelsArray();
		const found = mentions
			.map((mention) => ({
				name: mention.name,
				participant: participantOf(participants, mention.id),
			}))
			.filter((mention) => mention.participant);
		const replaced = replaceMentions(
			text,
			found.map((mention) => ({ name: mention.name, number: mention.participant.id.user })),
		);
		const wids = found.filter((mention) => replaced.used.has(mention.name)).map((m) => m.participant.id);
		if (wids.length) {
			options.mentionedJidList = wids;
		}
		return replaced.text;
	}

	// The one with this id among people of a group, whichever of a person's two ids the group knows them by.
	function participantOf(people, id) {
		return people.find((p) => String(p.id) === id) || people.find((p) => isSamePerson(String(p.id), id));
	}

	async function sendText(chatId, text, quotedId, mentions) {
		if (typeof text !== "string" || !text.trim()) {
			throw new Error("emptyMessage");
		}
		const options = quotedId ? { quotedMsg: getMsg(quotedId) } : {};
		if ((mentions || []).some((mention) => mention.id === EVERYONE_ID)) {
			// WhatsApp then looks for "@all" in the text itself. One message tells everyone; nobody is listed.
			options.maybeNonJidMentioned = true;
		}
		await sendIn(getChat(chatId), (chat) =>
			req("WAWebSendTextMsgChatAction").sendTextMsgToChat(chat, mentionInto(options, chat, text, mentions), options)
		);
		return true;
	}

	// Scheduled messages ---------------------------------------------------------------------------------

	// Whether WhatsApp lets the user schedule in this chat, which it turns on for one account after another,
	// and how many seconds ahead a message may go.
	async function scheduleState(chatId) {
		const chat = getChat(chatId);
		let props;
		try {
			props = req("WAWebABProps");
			if (!props.getABPropConfigValue("scheduled_messages_sender_enabled")) {
				return { on: false };
			}
		} catch (e) {
			// A WhatsApp without scheduled messages.
			return { on: false };
		}
		const available = req("WAWebIsScheduledMessagesAvailableForChat");
		return {
			on: true,
			here: !!available.isScheduledMessagesAvailableForChat(chat),
			media: !!available.isScheduledMediaAvailableForChat(chat),
			soonest: Number(props.getABPropConfigValue("scheduled_messages_window_duration_min_seconds")) || 600,
			latest: Number(props.getABPropConfigValue("scheduled_messages_window_duration_max_seconds")) || 1209600,
		};
	}

	// Asked before sending: where WhatsApp refuses, it only opens a dialog in its own page, which nobody sees.
	async function checkSchedule(chat, at, isMedia) {
		const state = await scheduleState(String(chat.id));
		if (!state.on) {
			throw new Error("scheduleOff");
		}
		if (!state.here || (isMedia && !state.media)) {
			throw new Error("scheduleNotHere");
		}
		const ahead = at - Date.now() / 1000;
		if (!(ahead >= state.soonest && ahead <= state.latest)) {
			throw new Error("scheduleTime");
		}
		const jid = req("WAWebWidToJid").widToChatJid(chat.id);
		if (await req("WAWebScheduledMsgStore").isChatAtScheduleLimit(jid)) {
			throw new Error("scheduleLimit");
		}
	}

	async function scheduleText(chatId, text, at, quotedId, mentions) {
		if (typeof text !== "string" || !text.trim()) {
			throw new Error("emptyMessage");
		}
		const options = quotedId ? { quotedMsg: getMsg(quotedId) } : {};
		if ((mentions || []).some((mention) => mention.id === EVERYONE_ID)) {
			options.maybeNonJidMentioned = true;
		}
		await sendIn(getChat(chatId), async (chat) => {
			await checkSchedule(chat, at, false);
			const isScheduled = await req("WAWebSendScheduledMsgAction").sendScheduledTextMsgToChat({
				chat: chat,
				text: mentionInto(options, chat, text, mentions),
				scheduledTimestampS: at,
				options: options,
			});
			if (!isScheduled) {
				// It says no more than that, and may have kept the message in its list.
				throw new Error("scheduleFailed");
			}
		});
		return true;
	}

	// What sendToChat needs besides a photo's or video's own options for it to wait until its time.
	function scheduleOptions(at) {
		return {
			isScheduledMsg: true,
			scheduledTimestampS: at,
			viewMode: req("WAWebViewMode.flow").ViewModeType.SCHEDULED_MESSAGE,
		};
	}

	async function scheduledMessages(chatId) {
		const chat = getChat(chatId);
		let store;
		try {
			store = req("WAWebScheduledMsgStore");
		} catch (e) {
			return [];
		}
		const jid = req("WAWebWidToJid").widToChatJid(chat.id);
		const waiting = await store.getScheduledMessagesForChat(jid);
		const known = new Map((await store.getScheduledMsgDataForChat(jid)).map((s) => [s.msgId, s.msgData]));
		return waiting.map((s) => {
			// One this computer cannot read can still be cancelled.
			const data = known.get(s.msgId) || {};
			let text = String((data.type === "chat" ? data.body : data.caption) || "");
			for (const wid of data.mentionedJidList || []) {
				text = text.split("@" + wid.user).join("@" + contactName(wid));
			}
			return {
				id: s.msgId,
				at: s.scheduledTimestampS,
				failed: s.status === "FAILED",
				type: data.type || "",
				text: text,
			};
		});
	}

	async function cancelScheduled(chatId, messageId) {
		const chat = getChat(chatId);
		const jid = req("WAWebWidToJid").widToChatJid(chat.id);
		await req("WAWebUnscheduleMsgAction").unscheduleMsgAction(jid, messageId);
		return true;
	}

	// Marks the chat read and sends read receipts, as opening it in WhatsApp does. WhatsApp normally waits
	// until its page is being looked at ("afterAvailable"); the add-on's user reads it here instead, with
	// the browser in the background, so it is sent now. It is sent even when WhatsApp's count is already
	// zero, since opening the chat in WhatsApp's view can clear the count without sending the receipt.
	async function markSeen(chatId) {
		const chat = getChat(chatId);
		await req("WAWebUpdateUnreadChatAction").sendSeen({ chat: chat, threadId: undefined, afterAvailable: false });
		return true;
	}

	// Polls ----------------------------------------------------------------------------------------------

	// The latest vote of each person on a poll. WhatsApp loads them when the chat is opened in its view.
	function pollVotes(m) {
		try {
			const key = req("WAWebReferentialMsgKey").getReferentialMsgKey(m);
			const votes = req("WAWebPollsPollVoteCollection").PollVoteCollection.getForParentAddressingModeInsensitive([key])[0];
			return votes ? votes.getModelsArray().filter((v) => (v.selectedOptionLocalIds || []).length) : [];
		} catch (e) {
			return [];
		}
	}

	function pollEnded(m) {
		return Number(m.pollEndTime) > 0 && Number(m.pollEndTime) <= Date.now();
	}

	function pollInfo(messageId) {
		const m = getMsg(messageId);
		if (m.type !== "poll_creation") {
			throw new Error("notAPoll");
		}
		const myIds = myIdSet();
		const getters = req("WAWebFrontendPollVoteGetters");
		const options = (m.pollOptions || []).map((o) => ({ id: o.localId, name: o.name, voters: [], mine: false }));
		const byId = new Map(options.map((o) => [o.id, o]));
		const votes = pollVotes(m);
		for (const vote of votes) {
			const sender = String(vote.sender || "");
			const isMe = myIds.has(sender);
			let name = null;
			try {
				name = personName(getters.getSenderObj(vote));
			} catch (e) {
				// Fall back to the number below.
			}
			for (const id of vote.selectedOptionLocalIds || []) {
				const option = byId.get(id);
				if (!option) {
					continue;
				}
				if (isMe) {
					option.mine = true;
				} else {
					option.voters.push(name || contactName(sender));
				}
			}
		}
		return {
			id: messageId,
			question: m.pollName || "",
			multiple: (m.pollSelectableOptionsCount || 0) !== 1,
			voters: votes.length,
			// In milliseconds; 0 for a poll that stays open.
			endTime: Number(m.pollEndTime) || 0,
			ended: pollEnded(m),
			options: options.map((o) => ({
				...o,
				count: o.voters.length + (o.mine ? 1 : 0),
				voters: m.pollHideVoterNames ? [] : o.voters,
			})),
			hideVoters: !!m.pollHideVoterNames,
		};
	}

	// Sends the user's choice. An empty choice takes the user's vote back, as in WhatsApp.
	async function vote(messageId, optionIds) {
		const m = getMsg(messageId);
		if (m.type !== "poll_creation") {
			throw new Error("notAPoll");
		}
		if (pollEnded(m)) {
			throw new Error("pollEnded");
		}
		const valid = new Set((m.pollOptions || []).map((o) => o.localId));
		const chosen = (optionIds || []).filter((id) => valid.has(id));
		if ((m.pollSelectableOptionsCount || 0) === 1 && chosen.length > 1) {
			throw new Error("oneOptionOnly");
		}
		await req("WAWebPollsSendVoteMsgAction").sendVote(m, new Set(chosen));
		return true;
	}

	// Opens the chat in WhatsApp's own view too, as the user would. WhatsApp then loads what it shows
	// with the messages, such as poll votes and reactions.
	async function openInWhatsApp(chatId) {
		const chat = getChat(chatId);
		try {
			await req("WAWebCmd").Cmd.openChatBottom({ chat: chat });
			return true;
		} catch (e) {
			return false;
		}
	}

	// Closes the chat in WhatsApp's own view, which otherwise keeps its messages drawn, and in memory.
	function closeInWhatsApp(chatId) {
		req("WAWebCmd").Cmd.closeChat(anyChat(chatId));
		return true;
	}

	// Less to download and keep ----------------------------------------------------------------------------

	// WhatsApp Web downloads the photos and voice messages of a chat by itself, to show them. In the hidden
	// browser nobody sees them, and the add-on fetches what the user opens itself (downloadMedia), so
	// everything came twice, which a slow connection feels. The user's own setting is not touched: WhatsApp
	// saves and syncs that, so it is only answered with "off" in this page.
	const AUTO_DOWNLOADS = ["getAutoDownloadPhotos", "getAutoDownloadAudio", "getAutoDownloadVideos", "getAutoDownloadDocuments"];
	let autoDownloads = null;
	// Whether this is the hidden browser, which the add-on says with setLowData.
	let nobodyLooks = false;

	function setLowData(on) {
		nobodyLooks = !!on;
		if (!on) {
			setPageDrawn(true);
		}
		try {
			if (on && !autoDownloads) {
				const prefs = req("WAWebUserPrefsGeneral");
				const originals = {};
				for (const name of AUTO_DOWNLOADS) {
					if (typeof prefs[name] === "function") {
						originals[name] = prefs[name];
						prefs[name] = () => false;
					}
				}
				autoDownloads = { prefs: prefs, originals: originals };
			} else if (!on && autoDownloads) {
				Object.assign(autoDownloads.prefs, autoDownloads.originals);
				autoDownloads = null;
			}
		} catch (e) {
			// WhatsApp changed it: it downloads as before.
		}
		return !!autoDownloads;
	}

	// WhatsApp's call screen moves all the time, such as the rings around who speaks. The hidden browser has no
	// graphics card to draw it, so the processor did, for nobody, and took that time from the call's sound and
	// from NVDA. During a call its page is laid out but not drawn. Animations end at once rather than never:
	// WhatsApp waits for some to end.
	const UNDRAWN =
		"body{visibility:hidden!important}" +
		"*,*::before,*::after{animation-duration:.01ms!important;animation-iteration-count:1!important;" +
		"transition-duration:.01ms!important}";
	let undrawnSheet = null;

	function setPageDrawn(drawn) {
		try {
			if (!drawn && nobodyLooks && !undrawnSheet) {
				// Not a <style> element, which the page's security policy could refuse.
				const sheet = new CSSStyleSheet();
				sheet.replaceSync(UNDRAWN);
				document.adoptedStyleSheets = [...document.adoptedStyleSheets, sheet];
				undrawnSheet = sheet;
			} else if (drawn && undrawnSheet) {
				const sheet = undrawnSheet;
				undrawnSheet = null;
				document.adoptedStyleSheets = [...document.adoptedStyleSheets].filter((s) => s !== sheet);
			}
		} catch (e) {
			// It is drawn as before, only heavier.
		}
	}

	// Empties what WhatsApp keeps only to be faster, as it does itself when the browser runs out of memory.
	function releaseCaches() {
		try {
			req("WAWebGetters").clearAllGetterCaches();
			for (const cache of req("WAWebMemoryPressureCacheRegistry").getMemoryPressureCaches()) {
				cache.release();
			}
		} catch (e) {
			return false;
		}
		return true;
	}

	// Typing, forwarding, message info, new chats and search -----------------------------------------

	// Tells the other person the user is typing ("composing"), recording, or stopped ("paused").
	async function setTyping(chatId, state) {
		const chat = getChat(chatId);
		const presence = req("WAWebPresenceChatAction");
		if (state === "composing") {
			await presence.markComposing(chat);
		} else if (state === "recording") {
			await presence.markRecording(chat);
		} else {
			await presence.markPaused(chat);
		}
		return true;
	}

	// Forwards the messages WhatsApp lets be forwarded, as its Forward does, and says how many those were.
	async function forward(messageIds, chatIds) {
		await req("WAWebForwardMessageFlowLoadable").requireBundle();
		const cap = req("WAWebMsgActionCapability");
		const msgs = messageIds.map(getMsg).filter((m) => {
			try {
				return !!cap.canForwardMsg(m);
			} catch (e) {
				return false;
			}
		});
		if (msgs.length === 0) {
			throw new Error("cannotForward");
		}
		const chats = await Promise.all(chatIds.map(getChat).map(chatToSendTo));
		await req("WAWebForwardMessagesToChat").forwardMessagesToChats({
			msgs: msgs,
			chats: chats,
			includeCaption: true,
		});
		return { forwarded: msgs.length, skipped: messageIds.length - msgs.length };
	}

	// Who received, read and played one of the user's messages, with times.
	async function messageReceipts(messageId) {
		const m = getMsg(messageId);
		if (!m.id.fromMe) {
			throw new Error("notMine");
		}
		const C = collections();
		const list = (people) =>
			(people && people.getModelsArray ? people.getModelsArray() : [])
				.map((p) => ({ name: contactName(p.id), t: p.t || 0 }))
				.sort((a, b) => a.t - b.t);
		let info = null;
		try {
			info = await C.MsgInfo.find(m.id);
		} catch (e) {
			// Personal chats may have no per-person info; the message's state still says enough.
		}
		return {
			ack: typeof m.ack === "number" ? m.ack : 0,
			t: m.t || 0,
			delivered: list(info && info.delivery),
			read: list(info && info.read),
			played: list(info && info.played),
			deliveryRemaining: (info && info.deliveryRemaining) || 0,
			readRemaining: (info && info.readRemaining) || 0,
		};
	}

	// A chat with a phone number, made if it does not exist yet, as WhatsApp's "new chat" does.
	async function chatWithNumber(phone) {
		const digits = String(phone || "").replace(/[^0-9]/g, "");
		if (digits.length < 6) {
			throw new Error("badNumber");
		}
		const wid = req("WAWebWidFactory").createWid(digits + "@c.us");
		const found = await req("WAWebQueryExistsJob").queryWidExists(wid);
		if (!found || !found.wid) {
			throw new Error("notOnWhatsApp");
		}
		const result = await req("WAWebFindChatAction").findOrCreateLatestChat(found.wid);
		const chat = (result && result.chat) || result;
		if (!chat || !chat.id) {
			throw new Error("notOnWhatsApp");
		}
		return chatInfo(chat);
	}

	// Saves a contact, as WhatsApp's New contact: names and a phone number with country code. toPhone also
	// saves it in the phone's contacts, as WhatsApp's "Sync contact to phone". Returns the chat with them.
	async function saveContact(phone, firstName, lastName, toPhone) {
		const digits = String(phone || "").replace(/[^0-9]/g, "");
		if (digits.length < 6) {
			throw new Error("badNumber");
		}
		const found = await req("WAWebQueryExistsJob").queryWidExists(
			req("WAWebWidFactory").createWid(digits + "@c.us")
		);
		if (!found || !found.wid) {
			throw new Error("notOnWhatsApp");
		}
		await req("WAWebSaveContactAction").saveContactAction({
			firstName: String(firstName || "").trim(),
			lastName: String(lastName || "").trim(),
			phoneNumber: digits,
			prevPhoneNumber: digits,
			syncToAddressbook: !!toPhone,
			username: undefined,
		});
		return chatWithNumber(digits);
	}

	function groupMemberWid(groupId, memberId) {
		const group = getChat(groupId);
		const people = isGroupChat(group) && group.groupMetadata?.participants;
		const member = people && participantOf(people.getModelsArray(), memberId);
		if (!member || !["c.us", "lid"].includes(member.id.server)) {
			throw new Error("chatNotFound");
		}
		return member.id;
	}

	// Use the chosen participant's WhatsApp identity, including LIDs with no exposed phone number.
	async function chatWithGroupMember(groupId, memberId) {
		const wid = groupMemberWid(groupId, memberId);
		if (myIdSet().has(memberId)) {
			throw new Error("chatNotFound");
		}
		return personChat(wid);
	}

	// A chat with a saved contact by the id WhatsApp keeps them under, for one whose number it does not show.
	async function chatWithContact(contactId) {
		const contact = collections().Contact.get(contactId);
		if (!contact || !["c.us", "lid"].includes(contact.id?.server) || myIdSet().has(String(contact.id))) {
			throw new Error("chatNotFound");
		}
		return personChat(contact.id);
	}

	// The chat with one person, made if there is none yet.
	async function personChat(wid) {
		const result = await req("WAWebFindChatAction").findOrCreateLatestChat(wid);
		const chat = (result && result.chat) || result;
		if (!chat || !["c.us", "lid"].includes(chat.id?.server) || isGroupChat(chat)) {
			throw new Error("chatNotFound");
		}
		return chatInfo(chat);
	}

	// WhatsApp links ---------------------------------------------------------------------------------------

	// WhatsApp's group-join code is loaded with its join window; the add-on loads it without the window.
	async function loadGroupInviteCode() {
		await req("JSResourceForInteraction")("WAWebGroupInviteLinkModal.react")
			.__setRef("WAWebGroupInviteLinkModalLoadable.react")
			.load();
	}

	// A group's details from its invite code. A link that was reset or never existed gives inviteInvalid.
	async function queryInvite(code) {
		await loadGroupInviteCode();
		try {
			return await req("WAWebQueryGroupAction").queryGroupInviteInfo(code);
		} catch (e) {
			const status = e && e.status;
			// 400 for a code that never existed, 404, 406 or 410 for one reset or gone.
			if (status === 400 || status === 404 || status === 406 || status === 410) {
				throw new Error("inviteInvalid:" + status);
			}
			throw new Error("joinFailed:" + (status || (e && e.message) || e));
		}
	}

	// What a WhatsApp link leads to, as WhatsApp itself reads links, without acting on it: a group to
	// join, a channel to follow, a chat with a number, or something the add-on cannot open.
	async function linkInfo(url) {
		const parsed = req("WAWebApiParse").parseAPICmd(String(url || "").trim());
		const data = (parsed && parsed.data) || {};
		switch (parsed && parsed.resultType) {
			case "GROUP_INVITE": {
				const info = await queryInvite(data.code);
				const gm = info.groupMetadata;
				let size = 0;
				try {
					size = gm.size || (gm.participants ? gm.participants.length : 0) || 0;
				} catch (e) {}
				return {
					kind: "group",
					code: data.code,
					chatId: gm.id.toString(),
					name: String(info.subject || ""),
					description: String(gm.desc || ""),
					community: String(info.parentGroupSubject || ""),
					size: size,
					inGroup: !!info.inGroup,
					needsApproval: !!gm.membershipApprovalMode,
					requested: !!info.membershipApprovalRequest,
					chat: info.inGroup ? chatInfo(getChat(gm.id.toString())) : null,
				};
			}
			case "NEWSLETTER": {
				if (data.type !== "view") {
					return { kind: "unsupported" };
				}
				const chat = await req("WAWebLoadNewsletterPreviewChatAction").loadNewsletterPreviewChat(data.identifier);
				if (!chat) {
					throw new Error("channelNotFound");
				}
				const info = chatInfo(chat);
				const md = chat.newsletterMetadata || {};
				return {
					kind: "channel",
					chat: info,
					name: info.title,
					description: String(md.description || ""),
					// WhatsApp fills in size when it fetches the channel; a followed one may lack it.
					followers: Number(md.size || 0) || 0,
					following: FOLLOWING.has(md.membershipType),
				};
			}
			case "MSG_SEND": {
				const phone = String((data.phone && (data.phone.user || data.phone)) || "").split("@")[0];
				if (!phone) {
					return { kind: "unsupported" };
				}
				return { kind: "chat", phone: phone, text: String(data.text || "") };
			}
			case "CALL_LINK":
				return { kind: "call", video: data.callType === "video", token: String(data.token || "") };
			default:
				return { kind: "unsupported" };
		}
	}

	// Joins a group from its invite link, as WhatsApp's join window does. A group whose admins approve
	// new members gets a request instead. Returns the chat, or requested.
	async function joinGroupLink(code) {
		const info = await queryInvite(code);
		const gm = info.groupMetadata;
		if (info.inGroup) {
			return { chat: chatInfo(getChat(gm.id.toString())) };
		}
		const ask = !!gm.membershipApprovalMode;
		try {
			const chat = await req("WAWebGroupInviteAction").joinGroupViaInvite(code, ask, gm);
			if (ask) {
				return { requested: true };
			}
			if (chat && chat.contact && info.subject) {
				chat.contact.set({ name: info.subject });
			}
			return { chat: chatInfo(chat || getChat(gm.id.toString())) };
		} catch (e) {
			// 304: already asked, or already in; WhatsApp then says the request was sent.
			if (e && e.status === 304) {
				return { requested: true };
			}
			// The group turned out to need approval, or the answer came in another shape.
			if (e && e.gid) {
				if (e.membershipApprovalMode) {
					return { requested: true };
				}
				const found = await req("WAWebFindChatAction").findOrCreateLatestChat(e.gid, "newGroupInviteLink");
				return { chat: chatInfo((found && found.chat) || found) };
			}
			throw new Error("joinFailed:" + ((e && e.status) || (e && e.message) || e));
		}
	}

	// Every chat with unread messages, or marked unread, archived ones too, marked read as WhatsApp's
	// "Mark all as read" does. Returns how many.
	async function markAllRead() {
		const unread = collections()
			.Chat.getModelsArray()
			.filter((c) => isListedChat(c) && !isShut(c) && ((c.unreadCount || 0) !== 0 || c.markedUnread));
		let done = 0;
		for (const chat of unread) {
			try {
				await markRead(chat);
				done++;
			} catch (e) {}
		}
		return done;
	}

	// Marks a chat read or unread as WhatsApp's own menu does. It takes options now; an older add-on
	// passed true, which WhatsApp reads as "not unread" and so marked the chat read instead.
	function setUnread(chat, unread) {
		return req("WAWebUpdateUnreadChatAction").markUnread(chat, {
			allowAction: false,
			showToast: false,
			unread: !!unread,
		});
	}

	// A chat the user marked unread is cleared as WhatsApp's "Mark as read" does: sendSeen skips it while
	// the mark is on. Otherwise read receipts are sent now, as markSeen explains.
	async function markRead(chat) {
		if (chat.markedUnread) {
			await setUnread(chat, false);
			return;
		}
		await markSeen(chat.id._serialized || chat.id.toString());
	}

	// Replies to community announcements ------------------------------------------------------------------
	// WhatsApp calls them comments: members reply to an announcement, and everyone sees the replies under
	// it, while the announcement group stays closed to messages.

	// Whether a chat is a community's announcement group, where announcements take replies.
	function isAnnouncementGroup(chat) {
		const gm = chat && chat.groupMetadata;
		return !!(gm && (gm.defaultSubgroup || groupKind(gm) === "LINKED_ANNOUNCEMENT_GROUP"));
	}

	// The replies to an announcement, oldest first, loaded from WhatsApp's store as its replies view does.
	async function replies(messageId) {
		const parent = getMsg(messageId);
		if (!parent) {
			throw new Error("messageNotFound");
		}
		await req("WAWebAddonHydrationUtils").hydrateAddons({
			ids: [parent.id],
			hydrationType: req("WAWebMsgType").MSG_TYPE.COMMENT,
		});
		const key = parent.id.toString();
		const myIds = myIdSet();
		return req("WAWebCommentCollection")
			.CommentCollection.getModelsArray()
			.filter((c) => c.parentMsgKey && c.parentMsgKey.toString() === key)
			.sort((a, b) => (a.t || 0) - (b.t || 0))
			.map((c) => {
				const fromMe = !!(c.id && c.id.fromMe) || (c.author && myIds.has(c.author.toString()));
				const revoked = c.type === "revoked" || !!c.revokeTimestamp;
				return {
					id: c.id.toString(),
					fromMe: fromMe,
					sender: fromMe ? null : c.author ? contactName(c.author) : "",
					text: revoked ? "" : withMentionNames(c, String(c.body || "")),
					revoked: revoked,
					t: c.t || 0,
				};
			});
	}

	// Replies to an announcement, as its replies view does.
	async function sendReply(messageId, text) {
		const parent = getMsg(messageId);
		if (!parent) {
			throw new Error("messageNotFound");
		}
		const words = String(text || "").trim();
		if (!words) {
			throw new Error("emptyMessage");
		}
		await watchSending();
		sendErrors.delete(String(parent.id.remote));
		const result = await req("WAWebSendCommentMessageAction").sendCommentMessage(parent, words);
		checkSent(result, { id: parent.id.remote });
		return true;
	}

	// Messages in a chat whose text contains the query, loading older ones as WhatsApp's search would.
	async function searchMessages(chatId, query, batches) {
		const chat = getChat(chatId);
		const needle = String(query || "").toLowerCase();
		if (!needle) {
			return [];
		}
		for (let i = 0; i < (batches || 10); i++) {
			if ((await loadEarlierOnce(chat)) === 0) {
				break;
			}
		}
		return visibleMessages(chat)
			.filter((m) => {
				const text = withMentionNames(m, (m.type === "chat" ? m.body : m.caption) || "");
				return text.toLowerCase().includes(needle) || (m.filename || "").toLowerCase().includes(needle);
			})
			.map(messageInfo);
	}

	// Every loaded message of a chat, after a search loaded older ones.
	function allMessages(chatId) {
		return visibleMessages(getChat(chatId)).map(messageInfo);
	}

	// Every loaded message of a chat, after loading older ones until one message is among them, as WhatsApp
	// does to go to a message its search found. At most batches loads, each of WhatsApp's own size.
	async function messagesUntil(chatId, messageId, batches) {
		const chat = getChat(chatId);
		for (let i = 0; i < (batches || 100); i++) {
			if (visibleMessages(chat).some((m) => msgId(m) === messageId)) {
				break;
			}
			if ((await loadEarlierOnce(chat)) === 0) {
				break;
			}
		}
		return visibleMessages(chat).map(messageInfo);
	}

	// Message and chat actions, as in WhatsApp's menus ---------------------------------------------------

	function messageActions(messageId) {
		const m = getMsg(messageId);
		const cap = req("WAWebMsgActionCapability");
		const check = (name) => {
			try {
				return !!cap[name](m);
			} catch (e) {
				return false;
			}
		};
		return {
			star: check("canStarMsg"),
			starred: !!m.star,
			// Whether WhatsApp's menu has Forward for it: the user's own messages and others' alike, but not
			// such as calls, notices, deleted messages or photos viewed once.
			forward: check("canForwardMsg"),
			edit: !!m.id.fromMe && m.type === "chat" && check("canEditText"),
			// Why it cannot be edited: not the user's, not text, or too late, as WhatsApp allows a while only.
			editBlocked: !m.id.fromMe ? "notMine" : m.type !== "chat" ? "notText" : check("canEditText") ? "" : "tooLate",
			deleteForMe: true,
			deleteForEveryone: check("canSenderRevokeMsg") || check("canAdminRevokeMsg"),
			react: m.type !== "revoked" && m.type !== "call_log",
			// With names, to copy or edit; editText puts the numbers back.
			text: withMentionNames(m, (m.type === "chat" ? m.body : m.caption) || ""),
			reactions: reactionsOf(m),
		};
	}

	// The reactions, asking WhatsApp to look them up if they are not loaded yet.
	async function reactions(messageId) {
		const m = getMsg(messageId);
		try {
			const model = await collections().Reactions.find(m.id);
			const found = reactionSummary(model);
			if (found.length) {
				return found;
			}
		} catch (e) {
			// Fall back to what is loaded.
		}
		return reactionsOf(m);
	}

	async function react(messageId, emoji) {
		await req("WAWebSendReactionMsgAction").sendReactionToMsg(getMsg(messageId), emoji || "");
		return true;
	}

	// WhatsApp's commands may return a promise. Waiting for it means a failure, such as deleting for
	// everyone after the time allowed, reaches the user instead of "Deleted". A command that only
	// settles after something else happens is taken as done after a while, as before.
	const COMMAND_WAIT_MS = 15000;

	async function settled(result) {
		if (!result || typeof result.then !== "function") {
			return result;
		}
		let timer = null;
		try {
			return await Promise.race([
				result,
				new Promise((resolve) => {
					timer = setTimeout(resolve, COMMAND_WAIT_MS);
				}),
			]);
		} catch (e) {
			throw new Error("sendFailed:" + String((e && e.message) || e).slice(0, 200));
		} finally {
			clearTimeout(timer);
		}
	}

	async function star(messageId, starred) {
		const m = getMsg(messageId);
		const chat = getChat(m.id.remote._serialized);
		const Cmd = req("WAWebCmd").Cmd;
		if (starred) {
			await settled(Cmd.sendStarMsgs(chat, [m], false));
		} else {
			await settled(Cmd.sendUnstarMsgs(chat, [m], false));
		}
		return true;
	}

	async function editText(messageId, text, mentions) {
		if (typeof text !== "string" || !text.trim()) {
			throw new Error("emptyMessage");
		}
		const m = getMsg(messageId);
		// The user edits the text with names; WhatsApp needs the numbers and who is still mentioned.
		const labels = [...mentionLabels(m, m.body || "")];
		const replaced = replaceMentions(
			text,
			labels.map(([written, found]) => ({ name: found.label, number: written.slice(1) })),
		);
		const wids = labels.filter(([, found]) => found.wid && replaced.used.has(found.label)).map(([, f]) => f.wid);
		// People mentioned while editing.
		if (mentions && mentions.length) {
			const added = {};
			replaced.text = mentionInto(added, getChat(String(m.id.remote)), replaced.text, mentions);
			const known = new Set(wids.map(String));
			wids.push(...(added.mentionedJidList || []).filter((wid) => !known.has(String(wid))));
		}
		const options = wids.length ? { mentionedJidList: wids } : {};
		if ((m.groupMentions || []).length) {
			options.groupMentions = m.groupMentions;
		}
		await req("WAWebSendMessageEditAction").sendMessageEdit(m, replaced.text, options);
		return true;
	}

	// A message deleted for everyone is not changed: WhatsApp drops it and adds a new "revoked" model with
	// a new id in its place. That model's protocolMessageKey names the message it replaced, so the add-on
	// is told both ids and can redraw the right line.
	function revokedMessageInfo(m) {
		const info = messageInfo(m);
		const key = m.protocolMessageKey;
		if (key) {
			info.replacesId = key._serialized || String(key);
		}
		return info;
	}

	function emitRevoked(m) {
		if (m && m.type === "revoked" && m.id && m.id.remote) {
			emit({ type: "edited", chatId: m.id.remote._serialized, message: revokedMessageInfo(m) });
		}
	}

	// After deleting for everyone: wait for the revoked model that replaces messageId, and hand back its line.
	async function revokedInfo(chat, messageId) {
		const deadline = Date.now() + 5000;
		while (Date.now() < deadline) {
			const replacement = chat.msgs
				.getModelsArray()
				.slice(-200)
				.find((x) => {
					const key = x.type === "revoked" && x.protocolMessageKey;
					return key && (key._serialized || String(key)) === messageId;
				});
			if (replacement) {
				return revokedMessageInfo(replacement);
			}
			await new Promise((resolve) => setTimeout(resolve, 200));
		}
		return null;
	}

	async function deleteMessage(messageId, forEveryone) {
		const m = getMsg(messageId);
		const chat = getChat(m.id.remote._serialized);
		const Cmd = req("WAWebCmd").Cmd;
		if (forEveryone) {
			if (!messageActions(messageId).deleteForEveryone) {
				throw new Error("cannotRevoke");
			}
			await settled(Cmd.sendRevokeMsgs(chat, { list: [m], type: "message" }, { clearMedia: true }));
			return (await revokedInfo(chat, messageId)) || true;
		} else {
			await settled(Cmd.sendDeleteMsgs(chat, { list: [m], type: "message" }, true));
		}
		return true;
	}

	// Several messages at once, as WhatsApp's "Select messages" does. They are grouped by chat.
	function byChat(messageIds) {
		const groups = new Map();
		for (const messageId of messageIds) {
			const m = getMsg(messageId);
			const chatId = m.id.remote._serialized;
			if (!groups.has(chatId)) {
				groups.set(chatId, []);
			}
			groups.get(chatId).push(m);
		}
		return groups;
	}

	// What can be done with all of them: delete for everyone only if every one may be.
	function messagesActions(messageIds) {
		const all = messageIds.map((id) => messageActions(id));
		return {
			deleteForEveryone: all.length > 0 && all.every((a) => a.deleteForEveryone),
			star: all.some((a) => a.star),
			allStarred: all.length > 0 && all.every((a) => a.starred || !a.star),
			forwardable: messageIds.filter((id, i) => all[i].forward),
		};
	}

	async function deleteMessages(messageIds, forEveryone) {
		const Cmd = req("WAWebCmd").Cmd;
		if (forEveryone && !messagesActions(messageIds).deleteForEveryone) {
			throw new Error("cannotRevoke");
		}
		for (const [chatId, msgs] of byChat(messageIds)) {
			const chat = getChat(chatId);
			if (forEveryone) {
				await settled(Cmd.sendRevokeMsgs(chat, { list: msgs, type: "message" }, { clearMedia: true }));
			} else {
				await settled(Cmd.sendDeleteMsgs(chat, { list: msgs, type: "message" }, true));
			}
		}
		return true;
	}

	async function starMessages(messageIds, starred) {
		const Cmd = req("WAWebCmd").Cmd;
		for (const [chatId, msgs] of byChat(messageIds)) {
			const chat = getChat(chatId);
			if (starred) {
				await settled(Cmd.sendStarMsgs(chat, msgs, false));
			} else {
				await settled(Cmd.sendUnstarMsgs(chat, msgs, false));
			}
		}
		return true;
	}

	// Several chats at once. A group the user is still in is left alone: WhatsApp asks to exit it first.
	async function chatsAction(chatIds, action, seconds) {
		let done = 0;
		let skipped = 0;
		let failed = 0;
		for (const chatId of chatIds) {
			try {
				if (action === "delete") {
					const chat = getChat(chatId);
					if (isGroupChat(chat) && !chat.isReadOnly) {
						skipped++;
						continue;
					}
					await req("WAWebDeleteChatAction").sendDelete(chat);
				} else {
					await chatAction(chatId, action, seconds);
				}
				done++;
			} catch (e) {
				failed++;
			}
		}
		if (!done && failed) {
			throw new Error("chatsActionFailed");
		}
		return { done: done, skipped: skipped, failed: failed };
	}

	// Starred messages, channels and communities ------------------------------------------------------

	// All starred messages, newest first; WhatsApp loads them 50 at a time from its database.
	async function starredMessages() {
		const starred = collections().StarredMsg;
		for (let i = 0; i < 40 && !starred.isSynced; i++) {
			const before = starred.length;
			await starred.sync();
			if (starred.length === before) {
				break;
			}
		}
		return outsideLockedChats(starred.getModelsArray());
	}

	const FOLLOWING = new Set(["subscriber", "admin", "owner"]);

	// The channels the user follows. A directory search adds others as guests, which are left out.
	function channels() {
		const list = collections().WAWebNewsletterCollection;
		return (list ? list.getModelsArray() : [])
			.filter((n) => FOLLOWING.has(n.newsletterMetadata && n.newsletterMetadata.membershipType))
			.sort((a, b) => (b.t || 0) - (a.t || 0))
			.map(chatInfo);
	}

	async function searchChannels(text) {
		const found = await req("WAWebNewsletterDirectorySearchAction").fetchNewsletterDirectories({
			searchText: String(text || ""),
			categories: [],
			countryCodes: [],
			cursorToken: undefined,
			skipSubscribedNewsletters: false,
			view: undefined,
		});
		return (found.newsletters || []).map((n) => {
			const info = chatInfo(n);
			const md = n.newsletterMetadata || {};
			info.following = FOLLOWING.has(md.membershipType);
			info.description = md.description || "";
			return info;
		});
	}

	async function followChannel(channelId, follow) {
		const channel = getChat(channelId);
		if (follow) {
			await req("WAWebFollowNewsletter").followNewsletter(channel, {});
		} else {
			await req("WAWebNewsletterUnsubscribeAction").unsubscribeFromNewsletterAction(channel, {
				eventSurface: req("WAWebWamEnumChannelEventSurface").CHANNEL_EVENT_SURFACE.CHANNEL_PROFILE,
				discoverySurface: req("WAWebWamEnumTsSurface").TS_SURFACE.CHANNEL_PROFILE,
			});
		}
		return true;
	}

	function groupKind(metadata) {
		try {
			return String(req("WAWebGroupMetadataGetters").getGroupType(metadata) || "DEFAULT");
		} catch (e) {
			return "DEFAULT";
		}
	}

	// The user's communities, each with its announcement group, the groups the user is in, and the
	// others they could join.
	async function communities() {
		const C = collections();
		const metadata = C.WAWebGroupMetadataCollection;
		const unjoined = C.WAWebUnjoinedSubgroupMetadataCollection;
		const result = [];
		for (const parent of metadata.getModelsArray().filter((g) => g.isParentGroup)) {
			try {
				await req("WAWebQuerySubGroupAction").queryAndUpdateSubgroupsMetadata(parent.id, parent.joinedSubgroups);
			} catch (e) {
				// The groups already known are shown.
			}
			const joined = (parent.joinedSubgroups || [])
				.map((id) => metadata.get(id))
				.filter((g) => g && !isShut(C.Chat.get(g.id) || {}));
			const groupInfo = (g) => {
				const chat = C.Chat.get(g.id);
				const info = chat ? chatInfo(chat) : { id: g.id.toString(), title: g.subject || "", unread: 0 };
				info.announcement = !!g.defaultSubgroup || groupKind(g) === "LINKED_ANNOUNCEMENT_GROUP";
				info.joined = true;
				return info;
			};
			const others = unjoined
				? unjoined
						.getModelsArray()
						.filter((u) => u.parentGroupId && u.parentGroupId.equals(parent.id))
						.map((u) => ({
							id: u.id.toString(),
							title: u.subject || "",
							announcement: !!u.defaultSubgroup,
							joined: false,
							size: u.size || 0,
							needsApproval: !!u.membershipApprovalMode,
							requested: !!u.membershipApprovalRequest,
						}))
				: [];
			const groups = joined.map(groupInfo).concat(others);
			groups.sort((a, b) => Number(b.announcement) - Number(a.announcement));
			result.push({
				id: parent.id.toString(),
				title: parent.subject || "",
				description: parent.desc || "",
				groups: groups,
				unread: groups.reduce((sum, g) => sum + (g.unread || 0), 0),
			});
		}
		return result;
	}

	// Joins a group of a community, or asks to when its admins approve new members.
	async function joinCommunityGroup(communityId, groupId) {
		const wf = req("WAWebWidFactory");
		const parent = wf.createWid(communityId);
		const group = wf.createWid(groupId);
		try {
			await req("JSResourceForInteraction")("WAWebSubgroupJoinModal.react").load();
		} catch (e) {
			// Already loaded, or loaded differently; the join below says if it is missing.
		}
		const join = req("WAWebJoinSubgroupAction");
		const info = await req("WAWebQuerySubGroupAction").querySubgroupInfo(group, parent);
		if (info && info.defaultSubgroup && join.joinAnnouncementGroup) {
			await join.joinAnnouncementGroup(parent, group);
			return "joined";
		}
		const request = !!(info && info.membershipApprovalMode);
		try {
			await join.joinSubgroup({ parentGroupId: parent, subgroupId: group, request: request });
		} catch (e) {
			if (e && e.membershipApprovalMode) {
				await join.joinSubgroup({ parentGroupId: parent, subgroupId: group, request: true });
				return "requested";
			}
			throw e;
		}
		return request ? "requested" : "joined";
	}

	// Groups and chats: what WhatsApp's chat and group info offer -------------------------------------

	function serverError(e) {
		const status = e && (e.status || e.statusCode);
		return new Error(status ? "server" + status : (e && e.message) || "failed");
	}

	// How long to wait for a group as it is on WhatsApp's server.
	const GROUP_ANSWER_MS = 10000;

	// Communities whose details this computer does not keep, as far as the server told them.
	const unknownCommunities = new Map();

	// Whose description a group shows. A community's announcement group has one of its own, which stays as it was
	// when the community was made; WhatsApp shows and changes the community's instead.
	function describedBy(gm) {
		const parent = gm && gm.parentGroup;
		if (!parent || !(gm.defaultSubgroup || groupKind(gm) === "LINKED_ANNOUNCEMENT_GROUP")) {
			return gm;
		}
		const all = collections().WAWebGroupMetadataCollection;
		const kept = all && all.get(parent);
		if (kept) {
			return kept;
		}
		const id = String(parent);
		if (!unknownCommunities.has(id)) {
			unknownCommunities.set(id, { id: parent, set(values) { Object.assign(this, values); } });
		}
		return unknownCommunities.get(id);
	}

	// A group as WhatsApp's server has it now. Two ways are asked at once and the first to answer is used: the
	// question alone, and the job WhatsApp's own group info runs, which also keeps the answer on this computer
	// but waits its turn and stores every member first, which takes long in a big group.
	function askForGroup(id, left) {
		const context = "enter_group_info";
		const ways = [
			async () => {
				const question = { groupId: String(id), includeMembershipForm: false, queryContext: context };
				const answer = await req("WAWebMexFetchGroupInfoJob").mexGetGroupInfo(question);
				if (!answer || !answer.groupInfo) {
					throw new Error("empty");
				}
				return answer.groupInfo;
			},
		];
		if (!left) {
			ways.push(async () => {
				const answer = await req("WAWebGroupQueryGroupJob").queryGroupJob(id, context, {});
				if (answer.status !== "success") {
					throw new Error(answer.status);
				}
				return answer.groupInfo;
			});
		}
		return Promise.any(ways.map((way) => way()));
	}

	// Brings what this computer keeps of a group up to date, as WhatsApp does when its group info opens: a copy
	// can be years old, as for a description changed while this computer was not told. Returns whether it is
	// current, and for the log what happened, without anything of what the group says.
	async function refreshGroup(id, gm, title, left) {
		const started = Date.now();
		const about = (group) =>
			`${String(group.desc || "").length} characters of ` +
			(group.descTime ? new Date(group.descTime * 1000).toISOString().slice(0, 16) : "no date");
		const before = about(gm);
		let timer = null;
		try {
			const late = new Promise((resolve, reject) => {
				timer = setTimeout(() => reject(new Error("no answer")), GROUP_ANSWER_MS);
			});
			const now = await Promise.race([askForGroup(id, left), late]);
			// Without a description there is none in the answer: the old one goes.
			const current = { desc: now.desc, descId: now.descId, descTime: now.descTime, descOwner: now.descOwner };
			for (const key of ["restrict", "announce", "membershipApprovalMode"]) {
				current[key] = !!now[key];
			}
			if (now.memberAddMode !== undefined) {
				current.memberAddMode = now.memberAddMode;
			}
			gm.set(current);
			if (now.subject && now.subject !== title) {
				try {
					req("WAWebGroupQueryBridge").updateSubject(id, now.subject);
					await new Promise((resolve) => setTimeout(resolve, 50));
				} catch (e) {
					// Only the name stays as it was here.
				}
			}
			const took = Date.now() - started;
			return { upToDate: true, report: `answered in ${took} ms; description: ${before}, now ${about(gm)}` };
		} catch (e) {
			const reasons = (e && e.errors) || [e];
			const why = reasons.map((reason) => String((reason && reason.message) || reason).slice(0, 120));
			const took = Date.now() - started;
			return { upToDate: false, report: `failed after ${took} ms (${why.join("; ")}); description: ${before}` };
		} finally {
			clearTimeout(timer);
		}
	}

	// For Manage group: what the user may do in the group and what can be changed, as it is now. upToDate is
	// false when WhatsApp did not say, and it is what this computer keeps.
	async function groupAbilities(chatId) {
		const chat = getChat(chatId);
		const gm = chat.groupMetadata;
		const described = describedBy(gm);
		const asked = [];
		if (gm) {
			asked.push(refreshGroup(chat.id, gm, chatTitle(chat), !!chat.isReadOnly));
		}
		if (described && described !== gm) {
			asked.push(refreshGroup(described.id, described, described.subject, false));
		}
		const answers = await Promise.all(asked);
		return {
			...chatAbilities(chatId),
			title: chatTitle(chat),
			ofCommunity: described !== gm,
			upToDate: answers.length > 0 && answers.every((answer) => answer.upToDate),
			report: answers.map((answer, n) => (n ? "community " : "group ") + answer.report).join("; "),
		};
	}

	// What the user may do in a chat, for its More options and info.
	function chatAbilities(chatId) {
		const chat = getChat(chatId);
		const result = {
			isGroup: isGroupChat(chat),
			isChannel: chat.id.server === "newsletter",
			favoritesEnabled: false,
			favorite: !!chat.isFavorite,
			ephemeral: 0,
			canSetEphemeral: false,
			blocked: false,
		};
		try {
			result.favoritesEnabled = !!req("WAWebInboxFiltersGatingUtils").inboxFavoritesEnabled();
		} catch (e) {}
		try {
			result.ephemeral = chat.ephemeralDuration || 0;
			result.canSetEphemeral = !!req("WAWebChatEphemerality").shouldShowEphemeralSetting(chat);
		} catch (e) {}
		if (!result.isGroup && chat.contact) {
			result.blocked = !!chat.contact.isContactBlocked;
		}
		const gm = chat.groupMetadata;
		if (result.isGroup && gm) {
			const people = gm.participants;
			const ask = (f) => {
				try {
					return !!f();
				} catch (e) {
					return false;
				}
			};
			Object.assign(result, {
				member: ask(() => people.iAmMember()),
				admin: ask(() => people.iAmAdmin()),
				canAdd: ask(() => people.canAdd()),
				canSetSubject: ask(() => gm.canSetSubject()),
				canSetDescription: ask(() => gm.canSetDescription()),
				canSetSettings: ask(() => gm.canSetGroupProperty()),
				canSetPhoto: ask(() => people.iAmMember() && !people.iAmRestrictedMember()),
				description: (describedBy(gm) || {}).desc || "",
				announce: !!gm.announce,
				restrict: !!gm.restrict,
				approval: !!gm.membershipApprovalMode,
				memberAdd: String(gm.memberAddMode || "") === "all_member_add",
				readOnly: !!chat.isReadOnly,
				groupType: groupKind(gm),
			});
		}
		return result;
	}

	function contactsOf(ids) {
		const C = collections();
		return ids.map((id) => C.Contact.get(id)).filter(Boolean);
	}

	// Contacts to choose from for a new chat or call, a group or sending contacts: saved contacts with
	// WhatsApp. WhatsApp keeps some under their phone number and some only under their newer id (lid);
	// someone kept under both is listed once, under the number. number is "" when WhatsApp does not show it.
	function contactChoices() {
		const myIds = myIdSet();
		const byPerson = new Map();
		for (const c of collections().Contact.getModelsArray()) {
			if (!c.id || !["c.us", "lid"].includes(c.id.server) || !String(c.name || "").trim()) {
				continue;
			}
			if (c.isMe || c.isBot || myIds.has(c.id.toString())) {
				continue;
			}
			const phone = phoneWidOf(c.id);
			const key = phone ? phone.toString() : c.id.toString();
			if (byPerson.has(key) && c.id.server !== "c.us") {
				continue;
			}
			byPerson.set(key, {
				id: c.id.toString(),
				number: phone && phone.user ? String(phone.user) : "",
				title: personName(c) || (phone && phone.user ? "+" + phone.user : c.id.user),
			});
		}
		return [...byPerson.values()].sort((a, b) => a.title.localeCompare(b.title));
	}

	async function createGroup(title, contactIds) {
		await req("WAWebNewGroupFlowLoadable").requireBundle();
		// The same settings WhatsApp's own "New group" starts with (WAWebNewGroupFlow.react). Here restrict and
		// announce mean the opposite of a group's metadata: WAWebGroupCreateJob sends hasLocked: !restrict
		// and hasAnnouncement: !announce, so true lets every member edit the group's info and send messages.
		const result = await req("WAWebCreateGroupAction").createGroup(
			{
				title: String(title),
				ephemeralDuration: 0,
				restrict: true,
				announce: true,
				membershipApprovalMode: false,
				memberAddMode: true,
				memberShareGroupHistoryMode: true,
			},
			contactsOf(contactIds),
			[],
			req("WAWebWamEnumGroupCreateEntryPoint").GROUP_CREATE_ENTRY_POINT.MENU
		);
		if (!result) {
			throw new Error("createFailed");
		}
		return {
			chatId: result.gid.toString(),
			failed: (result.participants || []).filter((x) => String(x.code) !== "200").length,
		};
	}

	function participantModels(chat, ids) {
		const people = chat.groupMetadata.participants;
		return ids.map((id) => people.get(id) || participantOf(people.getModelsArray(), id)).filter(Boolean);
	}

	// add, remove, promote or demote. Returns how many could not be done, such as people whose privacy
	// asks for an invite instead (WhatsApp then offers to send them one).
	async function changeParticipants(chatId, action, ids) {
		const chat = getChat(chatId);
		const M = req("WAWebModifyParticipantsGroupAction");
		try {
			if (action === "add") {
				const result = await M.addParticipants(
					chat,
					contactsOf(ids),
					[],
					req("WAWebWamEnumAddMembersEntrypointType").ADD_MEMBERS_ENTRYPOINT_TYPE.GROUP_INFO_ACTION_BUTTON
				);
				return ((result && result.participants) || []).filter((x) => String(x.code) !== "200").length;
			}
			const models = participantModels(chat, ids);
			const change = { remove: "removeParticipants", promote: "promoteParticipants", demote: "demoteParticipants" };
			if (!models.length) {
				// They left meanwhile.
				return ids.length;
			}
			const result = await M[change[action]](chat, models);
			const refused = ((result && result.participants) || []).filter((x) => x.code && String(x.code) !== "200");
			return ids.length - models.length + refused.length;
		} catch (e) {
			throw serverError(e);
		}
	}

	// People who asked to join a group whose admins approve new members -------------------------------------

	// WhatsApp loads this code only with its own list of requests.
	async function loadJoinRequests(chat) {
		if (!chat.groupMetadata || !chat.groupMetadata.participants.iAmAdmin()) {
			throw new Error("notAdmin");
		}
		await req("JSResourceForInteraction")("WAWebGroupMembershipApprovalRequestsFlow.react").load();
	}

	async function pendingRequests(chat) {
		const answer = await req("WAWebGroupGetMembershipApprovalRequestsJob").fetchGroupMembershipApprovalRequestsSnapshot(
			chat.id
		);
		if (!answer || answer.status !== "confirmed") {
			const status = answer && answer.error && answer.error.status;
			throw new Error(status === 401 || status === 403 ? "notAdmin" : "requestsUnavailable:" + (status || ""));
		}
		return answer.requests;
	}

	// Who waits for an answer, the longest waiting first, as WhatsApp's server says now.
	async function joinRequests(chatId) {
		const chat = getChat(chatId);
		await loadJoinRequests(chat);
		const requests = await pendingRequests(chat);
		return requests
			.map((request) => ({
				id: String(request.id),
				name: contactName(request.id),
				t: Number(request.t) || 0,
				// Someone in the group who wants them added, rather than the person themselves.
				addedBy:
					request.addedBy && !isSamePerson(String(request.addedBy), String(request.id))
						? contactName(request.addedBy)
						: "",
			}))
			.sort((a, b) => a.t - b.t);
	}

	const REQUESTS_AT_ONCE = 50;

	// Let these people in, or not. Returns how many were done, how many were no longer waiting, and the names
	// of those WhatsApp refused, with its error code.
	async function answerJoinRequests(chatId, ids, approve) {
		const chat = getChat(chatId);
		await loadJoinRequests(chat);
		const waiting = (await pendingRequests(chat)).filter((request) => ids.includes(String(request.id)));
		const result = { done: 0, gone: ids.length - waiting.length, failed: [], code: 0 };
		const Request = req("WAWebGroupMembershipApprovalRequestModel");
		const actions = req("WAWebMembershipApprovalRequestAction");
		const entry = req("WAWebWamEnumGroupJoinRequestEntrypointType").GROUP_JOIN_REQUEST_ENTRYPOINT_TYPE.GROUP_INFO;
		const answer = approve ? actions.approveMembershipApprovalRequests : actions.rejectMembershipApprovalRequests;
		for (let start = 0; start < waiting.length; start += REQUESTS_AT_ONCE) {
			const some = waiting.slice(start, start + REQUESTS_AT_ONCE).map((request) => new Request(request));
			let answers;
			try {
				answers = await answer(chat, some, () => 0, entry);
			} catch (e) {
				if (!result.done) {
					throw serverError(e);
				}
				result.code = (e && e.status) || 0;
				result.failed.push(...waiting.slice(start).map((request) => contactName(request.id)));
				break;
			}
			for (const { error, request } of answers) {
				if (!error) {
					result.done++;
				} else if (error.status === 404 || (approve && error.status === 409)) {
					// Withdrawn or answered by another admin meanwhile, or in the group already.
					result.gone++;
				} else {
					result.code = error.status || result.code;
					result.failed.push(contactName(request.id));
				}
			}
		}
		return result;
	}

	async function setGroupInfo(chatId, field, value) {
		const chat = getChat(chatId);
		if (field === "subject") {
			await req("WAWebSetSubjectGroupAction").setGroupSubject(chat, String(value));
		} else if (field === "description") {
			// WAWebSetDescAction is empty now; this is the job WhatsApp's own group info screen runs. Each
			// description has an id, and the server checks the new one replaces the one it has.
			const gm = describedBy(chat.groupMetadata);
			const desc = String(value);
			const bytes = crypto.getRandomValues(new Uint8Array(16));
			const newDescId = Array.from(bytes, (b) => b.toString(16).padStart(2, "0")).join("").toUpperCase();
			try {
				await req("WAWebGroupModifyInfoJob").setGroupDescription({
					desc: desc || null,
					groupWid: (gm && gm.id) || chat.id,
					newDescId: newDescId,
					prevDescId: (gm && gm.descId) || null,
				});
			} catch (e) {
				throw serverError(e);
			}
			if (gm) {
				gm.set({ desc: desc, descId: newDescId });
			}
		}
		return true;
	}

	// announcement, restrict, membership_approval_mode or member_add_mode, on (1) or off (0).
	async function setGroupSetting(chatId, type, on) {
		const result = await req("WAWebSetPropertyGroupAction").setGroupProperty(getChat(chatId), type, on ? 1 : 0);
		if (result && result.name && result.name !== "SetPropertyResponseSuccess") {
			throw new Error("settingFailed");
		}
		return true;
	}

	async function inviteLink(chatId, reset) {
		const gm = getChat(chatId).groupMetadata;
		// WhatsApp loads its invite code only with its own invite windows; without it, this failed.
		await loadGroupInviteCode();
		const invites = req("WAWebGroupInviteAction");
		try {
			if (reset) {
				await invites.revokeGroupInvite(gm);
			} else {
				await invites.queryGroupInviteCode(gm);
			}
		} catch (e) {
			throw serverError(e);
		}
		return gm.inviteCode ? "https://chat.whatsapp.com/" + gm.inviteCode : "";
	}

	async function exitGroup(chatId, andDelete) {
		const chat = getChat(chatId);
		const left = await req("WAWebExitGroupAction").sendExitGroup(chat);
		if (!left) {
			throw new Error("exitFailed");
		}
		if (andDelete) {
			await req("WAWebDeleteChatAction").sendDelete(chat);
		}
		return true;
	}

	async function deleteChat(chatId) {
		await req("WAWebDeleteChatAction").sendDelete(getChat(chatId));
		return true;
	}

	async function clearChat(chatId, keepStarred) {
		await req("WAWebSendClearChatAction").sendClear(getChat(chatId), !!keepStarred);
		return true;
	}

	async function setBlocked(chatId, blocked) {
		const contact = getChat(chatId).contact;
		const B = req("WAWebBlockContactAction");
		if (blocked) {
			await B.blockContact({ contact: contact, blockEntryPoint: "chat" });
		} else {
			await B.unblockContact(contact, "chat");
		}
		return true;
	}

	// Reports a chat to WhatsApp, as its Report dialog does; a group is left first, a person can be
	// blocked as well.
	async function reportChat(chatId, alsoBlockOrExit) {
		const chat = getChat(chatId);
		const S = req("WAWebSendSpamChatAction");
		if (isGroupChat(chat)) {
			const spamFlow = "group_info_report";
			if (alsoBlockOrExit) {
				const left = await req("WAWebExitGroupAction").sendExitGroup(chat);
				if (!left) {
					throw new Error("exitFailed");
				}
			}
			await S.sendReport({ chat: chat, spamFlow: spamFlow });
		} else if (alsoBlockOrExit) {
			await S.sendReportBlock({ chat: chat, spamFlow: "account_info_report" });
		} else {
			await S.sendReport({ chat: chat, spamFlow: "account_info_report" });
		}
		return true;
	}

	const EPHEMERAL_DURATIONS = [0, 86400, 604800, 7776000];

	async function setDisappearing(chatId, seconds) {
		const duration = Number(seconds) || 0;
		if (!EPHEMERAL_DURATIONS.includes(duration)) {
			throw new Error("badDuration");
		}
		await req("WAWebChangeEphemeralDurationChatAction").changeEphemeralDuration(
			getChat(chatId),
			duration,
			req("WAWebWamEnumEphemeralSettingEntryPointType").EPHEMERAL_SETTING_ENTRY_POINT_TYPE.CHAT_INFO,
			req("WAWebEphemeralityTypes").DisappearingModeTrigger.ChatSettings
		);
		return true;
	}

	async function setFavorite(chatId, favorite) {
		const chat = getChat(chatId);
		const options = { entryPoint: 3, suppressToast: true };
		if (favorite) {
			await req("WAWebAddToFavoritesAction").addToFavoritesAction([chat.id], options);
		} else {
			await req("WAWebRemoveFromFavoritesAction").removeFromFavoritesAction([chat.id], options);
		}
		return true;
	}

	// More for messages: polls, pins, private replies, contacts, stickers, search, media ---------------

	// Chat lock -------------------------------------------------------------------------------------------

	// The secret code is made on the phone, which sends it here scrambled; WhatsApp's page checks it.
	async function checkCode(code, unlock) {
		const lock = req("WAWebChatLockUtils");
		if (!lock.hasChatlockSecretCode()) {
			throw new Error("lockNoCode");
		}
		const isRight = await lock.validateSecretCode(String(code), {
			unlockAppOnSuccess: unlock,
			unlockEntryPoint: req("WAWebWamEnumUnlockEntryPoint").UNLOCK_ENTRY_POINT.CHAT_LIST,
			landingSurface: req("WAWebWamEnumLandingSurface").LANDING_SURFACE.FOLDER,
		});
		if (!isRight) {
			throw new Error("lockWrongCode");
		}
	}

	// Whether there is a code to ask for at all.
	function hasLockCode() {
		return !!req("WAWebChatLockUtils").hasChatlockSecretCode();
	}

	// Opens the locked chats until lockChats, and returns them.
	async function unlockChats(code) {
		await checkCode(code, true);
		return chats({ locked: true });
	}

	function lockChats() {
		req("WAWebChatLockUtils").lockChats({ showToast: false });
		return true;
	}

	async function setChatLocked(chatId, locked, code) {
		const chat = anyChat(chatId);
		await checkCode(code, false);
		const runtime = req("WAWebBackendRuntime");
		const actions = runtime.isWebDiBackendEnabled()
			? runtime.runtime(req("WAWebChatSettingsService").ChatSettingsService)
			: req("WAWebChatLockAction");
		await (locked ? actions.setChatAsLocked(chat.id) : actions.setChatAsUnlocked(chat.id));
		return true;
	}

	// Advanced chat privacy -------------------------------------------------------------------------------

	// Whether it is on, and in why the reason it cannot be changed here, or "".
	function chatPrivacy(chatId) {
		const chat = getChat(chatId);
		const gating = req("WAWebLimitSharingGatingUtils");
		const people = isGroupChat(chat) && chat.groupMetadata && chat.groupMetadata.participants;
		let why = "";
		if (req("WAWebLimitSharingUIUtils").getAcpSettingRow(chat, chat.limitSharing, chat.acp2Setting) !== "limitSharing") {
			why = "notHere";
		} else if (!req("WAWebABProps").getABPropConfigValue("limit_sharing_update_enabled_web")) {
			why = "phoneOnly";
		} else if (isGroupChat(chat) && !(people && people.iAmAdmin())) {
			why = "admins";
		} else if (req("WAWebLimitSharingAIGroupBlock").getLimitSharingAIGroupBlock(chat) != null) {
			why = "ai";
		} else if (isPrivacyOn(chat) && !isGroupChat(chat) && !isPrivacyMine(chat)) {
			// WhatsApp's page asks once more here, in a dialog of its own that nobody sees.
			why = "theirs";
		}
		return { on: isPrivacyOn(chat) || !!gating.isChatAcp2Restricted(chat), why: why };
	}

	function isPrivacyOn(chat) {
		return !!(chat.limitSharing && chat.limitSharing.sharingLimited);
	}

	function isPrivacyMine(chat) {
		const by = chat.limitSharing.initiatedBy;
		return !!by && myIdSet().has(`${by.user}@${by.server}`);
	}

	const PRIVACY_WAIT_MS = 15000;

	async function setChatPrivacy(chatId, on) {
		const chat = getChat(chatId);
		const state = chatPrivacy(chatId);
		if (state.why) {
			throw new Error("privacyFailed");
		}
		if (isPrivacyOn(chat) === !!on) {
			return true;
		}
		if (isGroupChat(chat)) {
			await req("WAWebSetPropertyGroupAction").setGroupProperty(
				chat,
				req("WAWebGroupConstants").GROUP_SETTING_TYPE.LIMIT_SHARING,
				on ? 1 : 0
			);
		} else {
			await req("WAWebLimitSharingUIUtils").toggleLimitSharing(chat);
		}
		// Neither says how it went, only a message on the hidden page; the chat itself does.
		for (const end = Date.now() + PRIVACY_WAIT_MS; isPrivacyOn(chat) !== !!on; ) {
			if (Date.now() > end) {
				throw new Error("privacyFailed");
			}
			await new Promise((resolve) => setTimeout(resolve, 100));
		}
		return true;
	}

	// Member tags -----------------------------------------------------------------------------------------

	const TAG_CHARS = 30;

	function unwrapped(module) {
		return (module && module.default) || module;
	}

	function canSendTags() {
		try {
			return !!req("WAWebABProps").getABPropConfigValue("member_name_tag_web_sender_enabled");
		} catch (e) {
			return false;
		}
	}

	// A function that says what tag a member of the group gave themselves, or "".
	async function memberTags(chat) {
		try {
			const tags = unwrapped(req("WAWebMemberLabelCollection"));
			await tags.initializeLabelsForChat(req("WAWebWidToJid").widToGroupJid(chat.id));
			const keys = req("WAWebMemberLabelsFrontendUtils");
			return (id) => {
				try {
					const key = keys.memberLabelKeyFrom({ from: "chat_and_member", chatId: chat.id, member: id });
					const tag = key && tags.get(key);
					return String((tag && tag.label) || "").trim();
				} catch (e) {
					return "";
				}
			};
		} catch (e) {
			return () => "";
		}
	}

	// The user's own tag in a group; an empty one takes it away. It goes out as a message nobody sees.
	async function setMyTag(chatId, text) {
		const tag = String(text || "").trim();
		const chat = getChat(chatId);
		if (!isGroupChat(chat) || !canSendTags()) {
			throw new Error("tagOff");
		}
		if (tag.length > TAG_CHARS || !req("WAWebMemberLabelCommonUtils").isMemberLabelStrValid(tag)) {
			throw new Error("tagBad");
		}
		const MsgKey = unwrapped(req("WAWebMsgKey"));
		const me = req("WAWebUserUtils").getMeLidUserOrThrow();
		const now = Math.floor(Date.now() / 1000);
		const change = { label: tag, labelTimestamp: now };
		const id = new MsgKey({ id: await MsgKey.newId(), remote: chat.id, fromMe: true, participant: me });
		await sendIn(chat, async (to) =>
			(
				await req("WAWebSendMsgChatAction").addAndSendMsgToChat(to, {
					id: id,
					from: me,
					to: to.id,
					t: now,
					type: "protocol",
					subtype: "member_label",
					kind: "protocol",
					isNewMsg: true,
					viewMode: "VISIBLE",
					memberLabelData: change,
				})
			)[1]
		);
		// What WhatsApp does with one from someone else, so it shows here as well.
		await req("WAWebHandleMemberLabelChange").handleMemberLabelChange({ baseMessage: { id: id }, memberLabel: change });
		return true;
	}

	// GIFs ------------------------------------------------------------------------------------------------

	const GIFS_LISTED = 50;
	// Those found last, by the id the add-on knows them by.
	let foundGifs = new Map();

	// GIFs from the service WhatsApp's own panel uses; the popular ones when nothing is typed.
	async function findGifs(query) {
		const text = String(query || "").trim() || "TRENDING";
		let gifs;
		if (req("WAWebGifProvider").getGifPanelProvider() === "klipy") {
			const klipy = await req("JSResourceForInteraction")("WAWebGifPanelKlipySearch")
				.__setRef("WAWebGifPanelGifSearch.react")
				.load();
			gifs = await klipy.searchKlipy(text, new AbortController().signal);
		} else {
			gifs = await req("WAWebGifPanelGifSearch.react").searchGiphy(text);
		}
		if (!gifs) {
			throw new Error("gifFailed");
		}
		foundGifs = new Map(gifs.slice(0, GIFS_LISTED).map((gif) => [String(gif.gifId), gif]));
		return [...foundGifs].map(([id, gif]) => ({ id: id, name: String(gif.accessibilityLabel || "").trim() }));
	}

	async function sendGif(chatId, gifId) {
		const gif = foundGifs.get(String(gifId));
		if (!gif) {
			throw new Error("gifFailed");
		}
		let blob;
		try {
			const answer = await fetch(gif.url, { headers: { Accept: "video/mp4" }, referrerPolicy: "no-referrer" });
			if (!answer.ok) {
				throw new Error("HTTP " + answer.status);
			}
			blob = await answer.blob();
		} catch (e) {
			throw new Error("gifFailed");
		}
		const file = new File([blob], "gif.mp4", { type: "video/mp4" });
		const data = await req("WAWebMediaOpaqueData").createFromData(file, file.type);
		const prep = req("WAWebPrepRawMedia").prepRawMedia(data, {
			asGif: true,
			gifAttribution: req("WAWebGifProvider").getGifAttribution(gif.provider),
			accessibilityLabel: gif.accessibilityLabel,
		});
		await prep.waitForPrep();
		await sendIn(getChat(chatId), (chat) => prep.sendToChat({ chat: chat, options: {} }));
		return true;
	}

	async function loadBundle(name) {
		try {
			await req("JSResourceForInteraction")(name).load();
		} catch (e) {
			// Already loaded, or loaded another way.
		}
	}

	// What WhatsApp lets a poll in this chat have, which it turns on for one account or group after another.
	function pollAbilities(chatId) {
		const id = getChat(chatId).id;
		const ask = (name) => {
			try {
				return !!req("WAWebPollsGatingUtils")[name](id);
			} catch (e) {
				return false;
			}
		};
		return { endTime: ask("isPollEndTimeSendingEnabled"), hideVoters: ask("isPollHideVotersSendingEnabled") };
	}

	// endTime is in milliseconds, 0 for none.
	async function sendPoll(chatId, question, options, single, endTime, hideVoters) {
		const can = pollAbilities(chatId);
		if ((endTime && !can.endTime) || (hideVoters && !can.hideVoters)) {
			throw new Error("pollOptionOff");
		}
		try {
			await req("JSResourceForInteraction")("WAWebPollsCreatePollModal")
				.__setRef("WAWebPollsCreatePollModalLoadable.react")
				.load();
		} catch (e) {}
		await sendIn(getChat(chatId), (chat) =>
			req("WAWebPollsSendPollCreationMsgAction").sendPollCreation({
				chat: chat,
				poll: {
					name: String(question),
					options: options.map((name) => ({ name: String(name) })),
					selectableOptionsCount: single ? 1 : 0,
					contentType: "TEXT",
					pollType: "POLL",
					endTime: endTime || undefined,
					hideVoterNames: hideVoters || undefined,
				},
			})
		);
		return true;
	}

	const PIN_DURATIONS = { day: "OneDay", week: "SevenDays", month: "ThirtyDays" };

	// Pins a message for everyone for a day, a week or a month, or unpins it. When the chat already has
	// as many pins as WhatsApp allows, the oldest is unpinned first, as WhatsApp does.
	async function pinMessage(messageId, duration) {
		const m = getMsg(messageId);
		const T = req("WAWebProtobufsE2E.pb").Message$PinInChatMessage$Type;
		const send = req("WAWebSendPinMessageAction").sendPinInChatMsg;
		if (!duration) {
			await send({ msg: m, pinType: T.UNPIN_FOR_ALL });
			return true;
		}
		if (!req("WAWebMsgActionCapability").canPinMsg(m)) {
			throw new Error("cannotPin");
		}
		const pins = pinnedOf(m.id.remote.toString());
		if (pins.length >= maxPins(m.id.remote, pins.length + 1)) {
			let oldest = pins[0].msg;
			if (!oldest) {
				try {
					const found = await collections().Msg.getMessagesById([pins[0].parentKey]);
					oldest = found && found.messages && found.messages[0];
				} catch (e) {
					// Then WhatsApp is left to refuse the new pin.
				}
			}
			if (oldest) {
				await send({ msg: oldest, pinType: T.UNPIN_FOR_ALL });
			}
		}
		await send({ msg: m, pinType: T.PIN_FOR_ALL, pinExpiryDurationOption: PIN_DURATIONS[duration] || "SevenDays" });
		return true;
	}

	// How many messages can be pinned in a chat that would have count of them with the new one.
	function maxPins(chatWid, count) {
		// WhatsApp made this depend on the chat, as a group can allow more; older builds have one number.
		const older = req("WAWebPinMsgGatingUtils");
		if (typeof older.getMaxPins === "function") {
			return older.getMaxPins();
		}
		return req("WAWebPinMsgGatingUtils").getMaxPinsForChat(chatWid, count);
	}

	function pinnedOf(chatId) {
		const P = req("WAWebPinInChatCollection");
		const C = collections();
		return P.PinInChatCollection.getModelsArray()
			.filter((p) => String(p.chatId) === chatId && P.isPinValid(p))
			.map((p) => ({ parentKey: p.parentMsgKey, msg: C.Msg.get(p.parentMsgKey) }))
			.sort((a, b) => ((a.msg && a.msg.t) || 0) - ((b.msg && b.msg.t) || 0));
	}

	// A pinned message older than the messages WhatsApp has loaded is not in memory: it is read from
	// WhatsApp's storage, or it would be left out and the list would say there are no pinned messages.
	async function pinnedMessages(chatId) {
		const pins = pinnedOf(chatId);
		const missing = pins.filter((p) => !p.msg).map((p) => p.parentKey);
		if (missing.length) {
			try {
				const found = await collections().Msg.getMessagesById(missing);
				const byId = new Map(((found && found.messages) || []).map((m) => [String(m.id), m]));
				for (const p of pins) {
					p.msg = p.msg || byId.get(String(p.parentKey));
				}
			} catch (e) {
				// Those that cannot be read are left out.
			}
		}
		return pins
			.filter((p) => p.msg)
			.sort((a, b) => (a.msg.t || 0) - (b.msg.t || 0))
			.map((p) => messageInfo(p.msg));
	}

	async function replyPrivately(messageId, text) {
		const m = getMsg(messageId);
		if (!req("WAWebMsgReply").canPrivateReply(m)) {
			throw new Error("cannotReplyPrivately");
		}
		const wid = req("WAWebGroupAgentOneToOneContact").getGroupAgentAwareOneToOneContact(
			m.author,
			req("WAWebFrontendMsgGetters").getChat(m),
			"private_reply"
		);
		const found = await req("WAWebFindChatAction").findOrCreateLatestChat(wid, "privateReplyToMsg");
		await sendIn(found.chat, (chat) =>
			req("WAWebSendTextMsgChatAction").sendTextMsgToChat(chat, String(text), { quotedMsg: m })
		);
		return chatInfo(found.chat);
	}

	// Who reacted with what, with names.
	async function reactionDetails(messageId) {
		const all = await collections().Reactions.find(getMsg(messageId).id);
		const me = myIdSet();
		const C = collections();
		return ((all && all.reactions && all.reactions.getModelsArray()) || []).map((r) => ({
			emoji: r.aggregateEmoji,
			people: r.senders.getModelsArray().map((s) => ({
				name: personName(s.senderObj) || contactName(s.senderUserJid),
				isMe: me.has(String(s.senderUserJid)),
				t: Math.floor((s.timestamp || 0) / 1000),
			})),
		}));
	}

	async function sendContacts(chatId, contactIds) {
		await req("WAWebAttachVcardsFlowLoadable").requireBundle();
		const contacts = contactsOf(contactIds);
		// As WhatsApp's own attach menu sends them: each card with its phone number and username.
		await sendIn(getChat(chatId), (chat) =>
			settled(
				req("WAWebSendContactsAction")({
					chat: chat,
					contacts: contacts,
					options: contacts.map(() => ({ includePhoneNumber: true, includeUsername: true })),
				})
			)
		);
		return true;
	}

	function stickerList() {
		const recent = req("WAWebRecentStickerCollectionMd").RecentStickerCollectionMd.map((r) => r.sticker);
		let favorite = [];
		try {
			favorite = req("WAWebFavoriteStickerCollection").FavoriteStickerCollection.map((r) => r.sticker);
		} catch (e) {}
		return { recent: recent.filter(Boolean), favorite: favorite.filter(Boolean) };
	}

	function stickers() {
		const list = stickerList();
		const describe = (s, i, kind) => ({
			index: i,
			key: stickerKey(s),
			kind: kind,
			label: (s.mediaData && s.mediaData.accessibilityLabel) || "",
			pack: s.stickerPackName || "",
			animated: !!(s.mediaData && s.mediaData.isAnimated),
		});
		return list.favorite.map((s, i) => describe(s, i, "favorite")).concat(list.recent.map((s, i) => describe(s, i, "recent")));
	}

	// What stays the same for a sticker when the lists change: a sticker sent from the phone meanwhile moves
	// the recent ones along, and the one at the same place would be a different sticker.
	function stickerKey(s) {
		return String(s.filehash || (s.mediaData && s.mediaData.filehash) || (s.id && String(s.id)) || "");
	}

	async function sendSticker(chatId, kind, index, key) {
		const list = stickerList()[kind] || [];
		let sticker = list[index];
		if (key && (!sticker || stickerKey(sticker) !== key)) {
			sticker = list.find((s) => stickerKey(s) === key);
		}
		if (!sticker) {
			throw new Error("stickerNotFound");
		}
		try {
			await sticker.downloadMedia();
		} catch (e) {}
		await sendIn(getChat(chatId), (chat) =>
			req("WAWebSendStickerAction").sendStickerToChat(chat, sticker, {
				stickerSendOrigin: kind === "favorite" ? 4 : 3,
			})
		);
		return true;
	}

	// WhatsApp's own search over every chat, from its index on this computer.
	async function searchAll(query, page) {
		const found = await req("WAWebMsgCollection").MsgCollection.search(String(query), page || 1, 40);
		return {
			done: !!found.eof,
			messages: outsideLockedChats(found.messages || []),
		};
	}

	// A chat's photos and videos, links, or documents, newest first, as its info shows them.
	async function chatMedia(chatId, kind) {
		const chat = getChat(chatId);
		let list;
		if (kind === "links") {
			list = chat.getLinkMsgs();
			await list.queryLinks(chat);
		} else if (kind === "docs") {
			list = chat.getDocMsgs();
			await list.queryDocs(chat);
		} else {
			list = chat.getMediaMsgs();
			await list.queryMedia({ chat: chat });
		}
		return list
			.getModelsArray()
			.slice()
			.sort((a, b) => (b.t || 0) - (a.t || 0))
			.map(messageInfo);
	}

	// The messages that mention the user and are not read yet, oldest first, as WhatsApp's @ button.
	async function unreadMentions(chatId) {
		const chat = getChat(chatId);
		const md = chat.unreadMentionMetadata;
		if (!md || !md.unreadMentionCollection) {
			return [];
		}
		const ids = md.unreadMentionCollection
			.getModelsArray()
			.map((x) => x.id)
			.reverse();
		if (!ids.length) {
			return [];
		}
		const found = await collections().Msg.getMessagesById(ids);
		return ((found && found.messages) || []).map(messageInfo);
	}

	// Events ----------------------------------------------------------------------------------------------

	function eventInfo(messageId) {
		const m = getMsg(messageId);
		const key = req("WAWebReferentialMsgKey").getReferentialMsgKey(m);
		const T = req("WAWebProtobufsE2E.pb")["Message$EventResponseMessage$EventResponseType"];
		const groups = { going: [], maybe: [], notGoing: [] };
		let responses = [];
		try {
			responses = req("WAWebEventResponseCollection").EventResponseCollection.byParent(key).toArray();
		} catch (e) {}
		for (const r of responses) {
			const who = contactName(r.sender);
			if (r.eventResponse === T.GOING) {
				groups.going.push(who);
			} else if (r.eventResponse === T.MAYBE) {
				groups.maybe.push(who);
			} else if (r.eventResponse === T.NOT_GOING) {
				groups.notGoing.push(who);
			}
		}
		const location = m.eventLocation || {};
		return Object.assign(
			{
				name: m.eventName || "",
				description: m.eventDescription || "",
				start: m.eventStartTime || 0,
				end: m.eventEndTime || 0,
				location: location.name || location.address || "",
				link: m.eventJoinLink || "",
				canceled: !!m.isEventCanceled,
			},
			groups
		);
	}

	async function respondToEvent(messageId, answer) {
		const T = req("WAWebProtobufsE2E.pb")["Message$EventResponseMessage$EventResponseType"];
		const value = { going: T.GOING, maybe: T.MAYBE, notGoing: T.NOT_GOING }[answer];
		await req("WAWebSendEventResponseMsgAction").sendEventResponseMsg(
			value,
			req("WAWebFrontendMsgGetters").getAsEventCreation(getMsg(messageId))
		);
		return true;
	}

	async function createEvent(chatId, options) {
		await loadBundle("WAWebEventsCreateEventModalFlow.react");
		const opts = { name: String(options.name), startTime: Math.floor(Number(options.start)) };
		if (options.description) {
			opts.description = String(options.description);
		}
		if (options.end) {
			opts.endTime = Math.floor(Number(options.end));
		}
		if (options.location) {
			opts.location = String(options.location);
		}
		if (options.callType) {
			opts.callType = options.callType;
		}
		await sendIn(getChat(chatId), (chat) =>
			req("WAWebSendEventCreationMsgAction").sendEventCreationMessage({ chat: chat, eventCreationOpts: opts })
		);
		return true;
	}

	// Your status, profile and privacy --------------------------------------------------------------------

	const STATUS_COLORS = [
		4289080433, 4287670337, 4290879551, 4286128440, 4289628020, 4293964592, 4290163495, 4291207116, 4287326608,
		4294937228, 4283744869, 4294933355, 4280730844, 4283943423, 4285818730, 4286484643, 4283864831, 4285408638,
		4286237605, 4280563264, 4286747850,
	];

	async function postTextStatus(text, colorIndex, font) {
		const color = STATUS_COLORS[Math.abs(Number(colorIndex) || 0) % STATUS_COLORS.length];
		const result = await req("WAWebSendStatusMsgAction").sendStatusTextMsgAction({
			text: String(text),
			color: color,
			font: Number(font) || 0,
		});
		checkSent(result);
		return true;
	}

	async function myStatuses() {
		const C = collections();
		const mine = C.Status.getMyStatus();
		if (!mine) {
			return [];
		}
		const result = [];
		for (const m of mine.msgs.getModelsArray().filter((x) => x.type !== "revoked" && !x.isNotification)) {
			let viewers = [];
			try {
				const info = await C.MsgInfo.find(m.id);
				const read = info && info.read && info.read.getModelsArray ? info.read.getModelsArray() : [];
				viewers = read.map((r) => ({ name: contactName(r.id), t: r.t || 0 }));
			} catch (e) {}
			const item = messageInfo(m);
			item.viewers = viewers;
			result.push(item);
		}
		return result.reverse();
	}

	async function deleteMyStatus(messageId) {
		// WhatsApp loads this with its Status screen, which the add-on never opens.
		await loadBundle("WAWebStatusDrawerFlow.react");
		await req("WAWebRevokeStatusAction").sendStatusRevokeMsgAction(collections().Status.getMyStatus(), getMsg(messageId));
		return true;
	}

	function meWid() {
		// WhatsApp moved this from WAWebUserPrefsMeUser to WAWebUserUtils; without it the call state fails and
		// the call window never learns a call connected, so its Mute and Hang up stay unavailable.
		const prefs = req("WAWebUserPrefsMeUser");
		if (typeof prefs.getMeUserOrThrow === "function") {
			return prefs.getMeUserOrThrow();
		}
		return req("WAWebUserUtils").getMeUserOrThrow();
	}

	async function profile() {
		let about = null;
		try {
			about = await contactAbout(meWid());
		} catch (e) {}
		return { name: req("WAWebConnModel").Conn.pushname || "", about: about };
	}

	async function setProfile(field, value) {
		if (field === "name") {
			await loadBundle("WAWebProfileDrawer.react");
			await req("WAWebSetPushnameConnAction").setPushname(String(value));
		} else if (field === "about") {
			return saveProfileAbout(String(value));
		}
		return true;
	}

	// A square 640-pixel JPEG made from the uploaded picture, as WhatsApp's own cropper makes.
	// The user's own photo, or a group's when chatId is given.
	async function setProfilePhoto(uploadId, chatId) {
		const wid = chatId ? getChat(chatId).id : meWid();
		const thumb = req("WAWebProfilePicThumbCollection").ProfilePicThumbCollection.gadd(wid);
		const action = req("WAWebProfilePicThumbAction");
		if (!uploadId) {
			await action.deleteProfilePic(thumb);
			return true;
		}
		const blob = new Blob(uploads.get(uploadId));
		uploads.delete(uploadId);
		bufferStarted.delete(uploadId);
		const bitmap = await createImageBitmap(blob);
		const side = Math.min(bitmap.width, bitmap.height);
		const canvas = document.createElement("canvas");
		canvas.width = 640;
		canvas.height = 640;
		canvas.getContext("2d").drawImage(bitmap, (bitmap.width - side) / 2, (bitmap.height - side) / 2, side, side, 0, 0, 640, 640);
		const full = canvas.toDataURL("image/jpeg", 0.9);
		await action.setProfilePic({ full: full, thumb: full, profilePicThumb: thumb });
		return true;
	}

	const PRIVACY_NAMES = {
		lastSeen: "last",
		online: "online",
		profilePicture: "profile",
		about: "status",
		readReceipts: "readreceipts",
		groupAdd: "groupadd",
		callAdd: "calladd",
		messages: "messages",
	};

	async function privacy() {
		let settings = null;
		try {
			settings = await req("WAWebQueryPrivacySettingsJob").getPrivacy();
		} catch (e) {
			settings = req("WAWebUserPrefsGeneral").getUserPrivacySettings();
		}
		const result = {};
		for (const key of Object.keys(PRIVACY_NAMES)) {
			result[key] = settings && settings[key] != null ? String(settings[key]) : "";
		}
		return result;
	}

	async function setPrivacy(key, value) {
		const name = PRIVACY_NAMES[key];
		if (!name) {
			throw new Error("badSetting");
		}
		let loaded = null;
		try {
			loaded = req("WAWebSetPrivacyForOneCategoryAction");
		} catch (e) {
			// Not loaded: require throws for a module whose code has not arrived.
		}
		if (!loaded) {
			// WhatsApp now loads its privacy code with its own settings screen.
			await req("WAWebSettingsFlowLoadable").requireBundle();
		}
		await req("WAWebSetPrivacyForOneCategoryAction").setPrivacyForOneCategory({ name: name, value: String(value) });
		return true;
	}

	function blockedContacts() {
		return req("WAWebBlocklistCollection")
			.BlocklistCollection.getModelsArray()
			.map((b) => {
				let name = contactName(b.id);
				if (!name || /^[0-9]+$/.test(name)) {
					// People known only by their newer id: show their phone number instead.
					try {
						name = "+" + req("WAWebApiContact").getPhoneNumber(b.id).user;
					} catch (e) {}
				}
				return { id: b.id.toString(), name: name };
			});
	}

	async function unblock(contactId) {
		const C = collections();
		const contact = C.Contact.get(contactId) || C.Contact.gadd(req("WAWebWidFactory").createWid(contactId));
		await req("WAWebBlockContactAction").unblockContact(contact, "profile");
		return true;
	}

	// Group calls -------------------------------------------------------------------------------------------

	async function startGroupCall(chatId) {
		await req("WAWebVoipStartCall").startWAWebVoipGroupCallFromChat(getChat(chatId), false, 0, 0);
		return true;
	}

	function ongoingGroupCall(chatId) {
		try {
			if (ringingGroupCall(getChat(chatId))) {
				return true;
			}
			const ongoing = req("WAWebVoipOngoingCallCollection").WAWebVoipOngoingCallCollection.getByChat(getChat(chatId));
			return !!ongoing;
		} catch (e) {
			return false;
		}
	}

	// The group's call when it is ringing for the user: being invited again rings, and then it is answered,
	// not joined; WhatsApp's join does nothing for a call that rings.
	function ringingGroupCall(chat) {
		let call = null;
		try {
			call = req("WAWebCallCollection").activeCall;
		} catch (e) {
			return null;
		}
		if (!call || !call.isGroup || String(call.groupJid) !== String(chat.id)) {
			return null;
		}
		const state = typeof call.getState === "function" ? call.getState() : call.state;
		const S = req("WAWebVoipCallStateUtils");
		return S.isCallRinging(state) || S.isCallIncoming(state) ? call : null;
	}

	// The call WhatsApp has now, ringing ones and those waiting in the lobby included; null when it is over.
	function liveCall() {
		const call = req("WAWebCallCollection").activeCall;
		if (!call) {
			return null;
		}
		const state = typeof call.getState === "function" ? call.getState() : call.state;
		return req("WAWebVoipCallStateUtils").isCallTerminal(state) ? null : call;
	}

	// Whether the call only waits in WhatsApp's lobby, where a Join button on its screen lets the user in.
	function inLobby(call) {
		const state = typeof call.getState === "function" ? call.getState() : call.state;
		return state === req("WAWebVoipWaCallEnums").CallState.Rejoining;
	}

	const JOIN_WAIT_MS = 10000;
	const LOBBY_WAIT_MS = 3000;

	// WhatsApp's join returns without a word when it does not join. Waits until the user is in the call, and
	// presses the lobby's Join for them if WhatsApp stays there all the same.
	async function untilJoined() {
		const started = Date.now();
		let accepted = false;
		for (;;) {
			const call = liveCall();
			if (call && !inLobby(call)) {
				return true;
			}
			const waited = Date.now() - started;
			if (call && !accepted && waited >= LOBBY_WAIT_MS) {
				accepted = true;
				await answerCall();
			} else if (waited >= JOIN_WAIT_MS) {
				throw new Error("callLinkFailed:" + (call ? "lobby" : "notJoined"));
			}
			await new Promise((resolve) => setTimeout(resolve, 250));
		}
	}

	// Whether the user is in that call on another of their devices: joining then moves it here.
	function onOtherDevice(ongoing) {
		try {
			return (
				req("WAWebVoipGatingUtils").isDeviceSwitchingEnabled() &&
				req("WAWebMsgGetters").getSelfOtherDeviceConnected(ongoing) === true
			);
		} catch (e) {
			return false;
		}
	}

	async function joinGroupCall(chatId, callId) {
		const chat = getChat(chatId);
		if (ringingGroupCall(chat)) {
			return answerCall();
		}
		const calls = req("WAWebVoipOngoingCallCollection").WAWebVoipOngoingCallCollection;
		const ongoing = (callId && calls.getByCallId(callId)) || calls.getByChat(chat);
		if (!ongoing) {
			throw new Error("noOngoingCall");
		}
		const current = liveCall();
		if (current) {
			if (inLobby(current) && String(current.id) === String(ongoing.id.id)) {
				await answerCall();
				return untilJoined();
			}
			throw new Error("callInProgress");
		}
		// A call started from a call link is listed under the chat with its creator, not a group; WhatsApp's
		// group-call join does nothing for it, so it is joined through its link.
		if (ongoing.isCallLink && ongoing.callLinkToken) {
			return joinCallLink(String(ongoing.callLinkToken));
		}
		// As the Join button of WhatsApp's Calls tab does. Without joinAndAccept WhatsApp only opens the call's
		// lobby and waits there for a second Join, on a screen nobody sees.
		await req("WAWebVoipStartCall").joinOngoingWAWebVoipGroupCallPN({
			callId: ongoing.id.id,
			chat: chat,
			isVideo: false,
			joinAndAccept: true,
			isDeviceSwitch: onOtherDevice(ongoing),
			lobbyEntryPoint: req("WAWebWamEnumLobbyEntryPointType").LOBBY_ENTRY_POINT_TYPE.CALL_LOG,
		});
		return untilJoined();
	}

	// Joins a call from its call link, as WhatsApp's Join button for a call link does: it opens the call's
	// lobby, then joins from there. Always with the camera off.
	async function joinCallLink(token) {
		if (req("WAWebCallCollection").activeCall) {
			throw new Error("callInProgress");
		}
		try {
			req("WAWebVoipCallAudioUnlock").prepareCallAudioElement();
		} catch (e) {
			// Older versions play call audio without this.
		}
		const entry = req("WAWebWamEnumLobbyEntryPointType").LOBBY_ENTRY_POINT_TYPE.CALL_LINK_CALL_LOG;
		const outcome = await req("WAWebVoipPreviewCallLinkAction").previewCallLinkWithVoipInit({
			callLinkCode: token,
			isVideo: false,
			lobbyEntryPoint: entry,
		});
		if (outcome !== "dispatched") {
			throw new Error("callLinkFailed:" + outcome);
		}
		const stack = await voipStack();
		await stack.joinCallLink();
		return true;
	}

	// Connection --------------------------------------------------------------------------------------------

	function connectionState() {
		const socket = req("WAWebSocketModel").Socket;
		const stream = req("WAWebStreamModel").Stream;
		let online = true;
		try {
			online = req("WAWebNetworkStatus").online !== false;
		} catch (e) {}
		return { info: String(stream.info || ""), mode: String(stream.mode || ""), socket: String(socket.state || ""), online: online };
	}

	// Whether the chat's notifications are muted, as WhatsApp itself decides it; mute.isMuted is gone.
	function isMutedChat(chat) {
		if (!chat.mute) {
			return false;
		}
		try {
			return !!req("WAWebMuteGetters").getIsMuted(chat.mute);
		} catch (e) {
			const expiration = chat.mute.expiration || 0;
			return expiration === -1 || expiration * 1000 > Date.now();
		}
	}

	async function chatAction(chatId, action, seconds) {
		const chat = getChat(chatId);
		if (action === "archive" || action === "unarchive") {
			await req("WAWebSetArchiveChatAction").setArchive(chat, action === "archive");
		} else if (action === "pin" || action === "unpin") {
			await req("WAWebSetPinChatAction").setPin(chat, action === "pin");
		} else if (action === "markUnread") {
			await setUnread(chat, true);
		} else if (action === "markRead") {
			await markRead(chat);
		} else if (action === "mute") {
			// -1 mutes until the user unmutes; otherwise seconds from now.
			const expiration = seconds === -1 ? -1 : Math.floor(Date.now() / 1000) + seconds;
			await chat.mute.mute({ expiration: expiration, sendDevice: true });
		} else if (action === "unmute") {
			await chat.mute.unmute({ sendDevice: true });
		} else {
			throw new Error("unknownAction:" + action);
		}
		return true;
	}

	// Voice notes: recording -----------------------------------------------------------------------------

	const OPUS_RATES = new Set([8000, 12000, 16000, 24000, 48000]);
	let recording = null;
	// Set while a recording is starting, before it is in recording: a second start is refused meanwhile.
	let recordingStarting = false;
	// Changes when a recording is thrown away, so a stop still finishing then keeps nothing.
	let recordingGeneration = 0;
	let recorded = null;
	// Voice notes that could not be sent, by the id the add-on gave them, until they are sent or thrown away.
	const failedRecordings = new Map();
	// A recording left running stops by itself after this long, as if the user had stopped it, so a
	// forgotten one does not keep the microphone open and fill the page's memory.
	const MAX_RECORDING_MS = 30 * 60 * 1000;
	// What stopRecording gave for a recording that reached its limit, until the add-on asks to stop it.
	let stoppedAtLimit = null;

	function makeCrcTable() {
		const table = new Uint32Array(256);
		for (let i = 0; i < 256; i++) {
			let r = i << 24;
			for (let j = 0; j < 8; j++) {
				r = r & 0x80000000 ? ((r << 1) ^ 0x04c11db7) >>> 0 : (r << 1) >>> 0;
			}
			table[i] = r >>> 0;
		}
		return table;
	}
	const CRC_TABLE = makeCrcTable();

	function oggCrc(bytes) {
		let c = 0;
		for (let i = 0; i < bytes.length; i++) {
			c = ((c << 8) ^ CRC_TABLE[((c >>> 24) ^ bytes[i]) & 255]) >>> 0;
		}
		return c;
	}

	// Wraps Opus packets in an Ogg container (RFC 7845), the format of WhatsApp voice notes.
	function oggOpus(packets, channels, inputRate, preSkip) {
		const serial = (Math.random() * 2 ** 32) >>> 0;
		const pages = [];
		let sequence = 0;
		function page(packetList, granule, flags) {
			const lacing = [];
			for (const p of packetList) {
				let n = p.length;
				while (n >= 255) {
					lacing.push(255);
					n -= 255;
				}
				lacing.push(n);
			}
			const bodySize = packetList.reduce((s, p) => s + p.length, 0);
			const out = new Uint8Array(27 + lacing.length + bodySize);
			const view = new DataView(out.buffer);
			out.set([0x4f, 0x67, 0x67, 0x53], 0);
			out[5] = flags;
			view.setBigUint64(6, BigInt(granule), true);
			view.setUint32(14, serial, true);
			view.setUint32(18, sequence++, true);
			out[26] = lacing.length;
			out.set(lacing, 27);
			let offset = 27 + lacing.length;
			for (const p of packetList) {
				out.set(p, offset);
				offset += p.length;
			}
			view.setUint32(22, oggCrc(out), true);
			pages.push(out);
		}
		const ascii = (s) => Array.from(s, (c) => c.charCodeAt(0));
		const head = new Uint8Array(19);
		const headView = new DataView(head.buffer);
		head.set(ascii("OpusHead"), 0);
		head[8] = 1;
		head[9] = channels;
		headView.setUint16(10, preSkip, true);
		headView.setUint32(12, inputRate, true);
		page([head], 0, 2);
		const vendor = new TextEncoder().encode("WhatsApp Access");
		const tags = new Uint8Array(16 + vendor.length);
		const tagsView = new DataView(tags.buffer);
		tags.set(ascii("OpusTags"), 0);
		tagsView.setUint32(8, vendor.length, true);
		tags.set(vendor, 12);
		page([tags], 0, 0);
		let granule = preSkip;
		const perPage = 50;
		for (let i = 0; i < packets.length; i += perPage) {
			const group = packets.slice(i, i + perPage);
			for (const p of group) {
				granule += p.samples;
			}
			page(
				group.map((p) => p.data),
				granule,
				i + perPage >= packets.length ? 4 : 0,
			);
		}
		return new Blob(pages, { type: "audio/ogg; codecs=opus" });
	}

	// An encoder that leaves its Opus packets in state.packets, for oggOpus. state has channels and sampleRate.
	function opusEncoder(state, bitrate) {
		const encoder = new AudioEncoder({
			output: (chunk, meta) => {
				const data = new Uint8Array(chunk.byteLength);
				chunk.copyTo(data);
				state.packets.push({
					data: data,
					samples: Math.round(((chunk.duration || 20000) * 48000) / 1e6),
				});
				const description = meta && meta.decoderConfig && meta.decoderConfig.description;
				if (description && description.byteLength >= 12) {
					state.preSkip = new DataView(
						description.buffer || description,
						description.byteOffset || 0,
					).getUint16(10, true);
				}
			},
			error: (e) => {
				state.error = e;
			},
		});
		encoder.configure({
			codec: "opus",
			sampleRate: state.sampleRate,
			numberOfChannels: state.channels,
			bitrate: bitrate,
		});
		return encoder;
	}

	async function microphones() {
		const devices = await navigator.mediaDevices.enumerateDevices();
		return devices
			.filter((d) => d.kind === "audioinput" && d.deviceId !== "default" && d.deviceId !== "communications")
			.map((d) => ({ id: d.deviceId, label: d.label }));
	}

	async function startRecording(options) {
		if (recording || recordingStarting) {
			throw new Error("alreadyRecording");
		}
		recordingStarting = true;
		try {
			return await beginRecording(options || {});
		} finally {
			recordingStarting = false;
		}
	}

	async function beginRecording(options) {
		const raw = options.raw !== false;
		const audio = {
			echoCancellation: !raw,
			noiseSuppression: !raw,
			autoGainControl: !raw,
			channelCount: options.stereo ? 2 : 1,
			sampleRate: 48000,
		};
		if (options.deviceId) {
			audio.deviceId = { exact: options.deviceId };
		}
		let stream;
		const generation = recordingGeneration;
		ownMicrophoneRequest = true;
		try {
			stream = await navigator.mediaDevices.getUserMedia({ audio: audio });
		} catch (e) {
			throw new Error("microphone:" + (e && e.name));
		} finally {
			ownMicrophoneRequest = false;
		}
		if (generation !== recordingGeneration) {
			// Cancelled while the microphone was being opened: it must not stay open.
			stream.getTracks().forEach((t) => t.stop());
			throw new Error("notRecording");
		}
		const track = stream.getAudioTracks()[0];
		if (!track) {
			stream.getTracks().forEach((t) => t.stop());
			throw new Error("microphone:NotFoundError");
		}
		const state = {
			stream: stream,
			track: track,
			packets: [],
			levels: [],
			encoder: null,
			channels: 0,
			sampleRate: 0,
			preSkip: 312,
			error: null,
			paused: false,
			started: performance.now(),
			label: track.label,
		};
		const bitrate = Math.min(256000, Math.max(16000, (options.kbps || 128) * 1000));
		let reader;
		try {
			reader = new MediaStreamTrackProcessor({ track: track }).readable.getReader();
		} catch (e) {
			stream.getTracks().forEach((t) => t.stop());
			throw new Error("recording:" + e);
		}
		state.done = (async () => {
			try {
				for (;;) {
					const { value: frame, done } = await reader.read();
					if (done) {
						break;
					}
					try {
						if (state.paused) {
							continue;
						}
						if (!state.encoder) {
							state.channels = recordChannels(!!options.stereo, frame.numberOfChannels);
							state.sampleRate = frame.sampleRate;
							if (!OPUS_RATES.has(state.sampleRate)) {
								throw new Error("sampleRate:" + state.sampleRate);
							}
							state.encoder = opusEncoder(state, bitrate);
						}
						const samples = new Float32Array(frame.numberOfFrames);
						frame.copyTo(samples, { planeIndex: 0, format: "f32-planar" });
						let sum = 0;
						for (let i = 0; i < samples.length; i++) {
							sum += samples[i] * samples[i];
						}
						state.levels.push(Math.sqrt(sum / Math.max(1, samples.length)));
						if (frame.numberOfChannels === state.channels) {
							state.encoder.encode(frame);
						} else {
							const copy = copyChannels(frame, state.channels);
							try {
								state.encoder.encode(copy);
							} finally {
								copy.close();
							}
						}
					} finally {
						frame.close();
					}
				}
			} catch (e) {
				state.error = e;
				if (recording === state) {
					emit({ type: "recordingFailed", error: String(e) });
				}
			}
		})();
		recording = state;
		recorded = null;
		stoppedAtLimit = null;
		state.limitTimer = setTimeout(() => {
			if (recording !== state) {
				return;
			}
			stoppedAtLimit = stopRecording();
			// Its failure is reported when the add-on asks for it.
			stoppedAtLimit.catch(() => {});
			emit({ type: "recordingLimit" });
		}, MAX_RECORDING_MS);
		if (track.addEventListener) {
			// Only when it ends by itself, such as a microphone unplugged: what was recorded until then stays.
			track.addEventListener("ended", () => {
				if (recording === state) {
					stoppedAtLimit = stopRecording();
					stoppedAtLimit.catch(() => {});
					emit({ type: "recordingLimit", microphoneGone: true });
				}
			});
		}
		return { microphone: state.label };
	}

	// How many channels a voice note gets: stereo only when the user wants it and the microphone gives
	// two. channelCount in getUserMedia is only a wish: a microphone with two channels, without WhatsApp's
	// sound processing, gives two anyway, so asking for one was not enough to record in mono.
	function recordChannels(stereo, microphoneChannels) {
		return stereo ? Math.min(2, Math.max(1, microphoneChannels)) : 1;
	}

	function copyChannels(frame, channels) {
		const n = frame.numberOfFrames;
		const data = new Float32Array(n * channels);
		if (channels === 1 && frame.numberOfChannels >= 2) {
			// Mono from a stereo microphone: both sides mixed, so a voice on one side is not lost.
			const left = new Float32Array(n);
			const right = new Float32Array(n);
			frame.copyTo(left, { planeIndex: 0, format: "f32-planar" });
			frame.copyTo(right, { planeIndex: 1, format: "f32-planar" });
			for (let i = 0; i < n; i++) {
				data[i] = (left[i] + right[i]) / 2;
			}
		} else {
			for (let c = 0; c < channels; c++) {
				const plane = new Float32Array(n);
				frame.copyTo(plane, { planeIndex: Math.min(c, frame.numberOfChannels - 1), format: "f32-planar" });
				data.set(plane, c * n);
			}
		}
		return new AudioData({
			format: "f32-planar",
			sampleRate: frame.sampleRate,
			numberOfFrames: n,
			numberOfChannels: channels,
			timestamp: frame.timestamp,
			data: data,
		});
	}

	// WhatsApp shows voice notes with 64 bars from 0 to 100.
	function waveform(levels) {
		const bars = new Uint8Array(64);
		if (!levels.length) {
			return bars;
		}
		const per = levels.length / 64;
		let peak = 0;
		const values = [];
		for (let i = 0; i < 64; i++) {
			const slice = levels.slice(Math.floor(i * per), Math.max(Math.floor(i * per) + 1, Math.floor((i + 1) * per)));
			const value = slice.reduce((s, x) => s + x, 0) / Math.max(1, slice.length);
			values.push(value);
			peak = Math.max(peak, value);
		}
		for (let i = 0; i < 64; i++) {
			bars[i] = peak > 0 ? Math.round((values[i] / peak) * 100) : 0;
		}
		return bars;
	}

	async function finishRecording(state) {
		state.track.stop();
		state.stream.getTracks().forEach((t) => t.stop());
		await state.done;
		if (state.encoder && state.encoder.state === "configured") {
			await state.encoder.flush();
			state.encoder.close();
		}
		if (state.error) {
			throw new Error("recording:" + state.error);
		}
	}

	async function stopRecording() {
		const state = recording;
		if (!state) {
			if (stoppedAtLimit) {
				const result = stoppedAtLimit;
				stoppedAtLimit = null;
				return result;
			}
			throw new Error("notRecording");
		}
		recording = null;
		clearTimeout(state.limitTimer);
		const generation = recordingGeneration;
		await finishRecording(state);
		if (generation !== recordingGeneration) {
			throw new Error("notRecording");
		}
		if (!state.packets.length) {
			throw new Error("emptyRecording");
		}
		const blob = oggOpus(state.packets, state.channels, state.sampleRate, state.preSkip);
		const samples = state.packets.reduce((s, p) => s + p.samples, 0);
		const duration = samples / 48000;
		recorded = {
			file: new File([blob], "voice-note.ogg", { type: "audio/ogg; codecs=opus" }),
			waveform: waveform(state.levels),
			duration: duration,
			channels: state.channels,
		};
		return {
			duration: duration,
			channels: state.channels,
			sampleRate: state.sampleRate,
			bytes: blob.size,
		};
	}

	function pauseRecording() {
		if (!recording) {
			throw new Error("notRecording");
		}
		recording.paused = !recording.paused;
		return recording.paused;
	}

	// noteId: one that could not be sent before, to forget too.
	async function cancelRecording(noteId) {
		failedRecordings.delete(noteId);
		const state = recording;
		recordingGeneration++;
		recording = null;
		recorded = null;
		stoppedAtLimit = null;
		if (state) {
			clearTimeout(state.limitTimer);
			try {
				await finishRecording(state);
			} catch (e) {
				// Nothing is kept, so a failure here does not matter.
			}
		}
		return true;
	}

	function hasFailedRecording(noteId) {
		return failedRecordings.has(noteId);
	}

	// When it fails it is kept under noteId, also when the user records another one meanwhile.
	async function sendRecording(chatId, quotedId, noteId) {
		const note = failedRecordings.get(noteId) || recorded;
		if (!note) {
			throw new Error("noRecording");
		}
		try {
			const asked = chatOrStatus(chatId);
			const options = quotedId ? { quotedMsg: getMsg(quotedId) } : {};
			const data = await req("WAWebMediaOpaqueData").createFromData(note.file, note.file.type);
			const prep = req("WAWebPrepRawMedia").prepRawMedia(data, { isPtt: true });
			const mediaData = await prep.waitForPrep();
			try {
				if (typeof mediaData.set === "function") {
					mediaData.set({ waveform: note.waveform });
				} else {
					mediaData.waveform = note.waveform;
				}
			} catch (e) {
				// WhatsApp still sends the voice note without its bars.
			}
			await sendIn(asked, (chat) => prep.sendToChat({ chat: chat, options: options }));
		} catch (e) {
			if (noteId) {
				failedRecordings.set(noteId, note);
			}
			throw e;
		}
		failedRecordings.delete(noteId);
		if (recorded === note) {
			// Not one the user recorded while this one was going out.
			recorded = null;
		}
		return true;
	}

	// Files ----------------------------------------------------------------------------------------------

	// The add-on sends a file in base64 pieces, then asks for it to be sent.
	const uploads = new Map();
	// When each upload or download began. One the add-on never finished, because the connection dropped
	// or it gave up waiting, would otherwise keep up to 200 MB in the page until it reloads.
	const bufferStarted = new Map();
	const BUFFER_KEEP_MS = 10 * 60 * 1000;
	const MAX_FILE_BYTES = 200 * 1024 * 1024;

	function sweepBuffers() {
		const now = Date.now();
		for (const [id, started] of bufferStarted) {
			if (now - started > BUFFER_KEEP_MS) {
				uploads.delete(id);
				downloads.delete(id);
				bufferStarted.delete(id);
			}
		}
	}

	function uploadStart(uploadId) {
		sweepBuffers();
		uploads.set(uploadId, []);
		bufferStarted.set(uploadId, Date.now());
		return true;
	}

	function uploadChunk(uploadId, base64) {
		const parts = uploads.get(uploadId);
		if (!parts) {
			throw new Error("noUpload");
		}
		parts.push(Uint8Array.from(atob(base64), (c) => c.charCodeAt(0)));
		return parts.length;
	}

	function uploadCancel(uploadId) {
		uploads.delete(uploadId);
		bufferStarted.delete(uploadId);
		return true;
	}

	// How far files are, for the add-on to ask with transferProgress while downloadStart or sendFile runs:
	// {done, total} in bytes, by message id for downloads and upload id for files being sent.
	const transfers = new Map();
	const sendingFiles = new Set();

	function transferProgress(id) {
		return transfers.get(id) || null;
	}

	function noteUploaded(bytes) {
		// WhatsApp does not say which file the bytes are of, so with several at once none is guessed.
		if (sendingFiles.size !== 1 || !(bytes > 0)) {
			return;
		}
		const [id] = sendingFiles;
		const transfer = transfers.get(id);
		if (transfer) {
			transfer.done = Math.max(transfer.done, Math.min(bytes, transfer.total));
		}
	}

	// WhatsApp counts the bytes it uploads but shows them nowhere. These two functions are where it is told of
	// them, uploading from the page or from its worker. They are only listened to: WhatsApp's own calls go on
	// unchanged, and if it changes them, files are sent as before, only without their progress.
	function watchUploads() {
		if (window.__waAccessUploads) {
			window.__waAccessUploads = noteUploaded;
			return;
		}
		window.__waAccessUploads = noteUploaded;
		const listen = (callback, bytesOf) =>
			function (...args) {
				try {
					window.__waAccessUploads(bytesOf(args[0]));
				} catch (e) {}
				return callback.apply(this, args);
			};
		try {
			const http = req("WAWebHttpExtendedFetch");
			const extendedFetch = http.extendedFetch;
			http.extendedFetch = function (url, options, ...rest) {
				let given = options;
				if (options && typeof options.onProgress === "function" && /^post$/i.test(options.method || "")) {
					given = { ...options, onProgress: listen(options.onProgress, (event) => event.loaded) };
				}
				return extendedFetch.call(this, url, given, ...rest);
			};
		} catch (e) {}
		try {
			const worker = req("WAWebMainThreadUploadManagerHandler");
			const register = worker.registerUploadCallbacks;
			worker.registerUploadCallbacks = function (id, callbacks, ...rest) {
				let given = callbacks;
				if (callbacks && typeof callbacks.handleUploadProgress === "function") {
					given = { ...callbacks, handleUploadProgress: listen(callbacks.handleUploadProgress, (bytes) => bytes) };
				}
				return register.call(this, id, given, ...rest);
			};
		} catch (e) {}
	}

	// kind is photo, video, audio or document, as the add-on decided from the file's name. With at, a time in
	// seconds, a photo or video is scheduled for then.
	async function sendFile(chatId, uploadId, name, mime, kind, caption, quotedId, mentions, at) {
		const parts = uploads.get(uploadId);
		uploads.delete(uploadId);
		bufferStarted.delete(uploadId);
		if (!parts) {
			throw new Error("noUpload");
		}
		const asked = chatOrStatus(chatId);
		const options = quotedId ? { quotedMsg: getMsg(quotedId) } : {};
		const file = new File(parts, name, { type: mime || "application/octet-stream" });
		const { prep, size, media } = await (kind === "audio" ? prepareSound(file) : prepareFile(file, kind));
		if (at) {
			if (!["image", "video"].includes(media && media.type)) {
				throw new Error("notAccepted:schedule " + (media && media.type));
			}
			options.type = media.type;
			Object.assign(options, scheduleOptions(at));
		}
		watchUploads();
		transfers.set(uploadId, { done: 0, total: size });
		sendingFiles.add(uploadId);
		try {
			await sendIn(asked, async (chat) => {
				if (at) {
					await checkSchedule(chat, at, true);
				}
				if (caption && kind !== "audio") {
					options.caption = mentionInto(options, chat, caption, mentions);
				}
				return prep.sendToChat({ chat: chat, options: options });
			});
		} finally {
			sendingFiles.delete(uploadId);
			transfers.delete(uploadId);
		}
		return true;
	}

	async function prepareFile(file, kind) {
		const data = await req("WAWebMediaOpaqueData").createFromData(file, file.type);
		const prep = req("WAWebPrepRawMedia").prepRawMedia(data, kind === "document" ? { asDocument: true } : {});
		try {
			return { prep: prep, media: await prep.waitForPrep(), size: file.size };
		} catch (e) {
			if (kind === "document") {
				throw e;
			}
			// Damaged, or a kind WhatsApp has no way to show or play. As a document it can still go.
			throw new Error("notAccepted:" + String((e && (e.name === "Error" ? e.message : e.name)) || e).slice(0, 120));
		}
	}

	// The kinds of sound WhatsApp's apps play in a message.
	const PLAYED_SOUNDS = /^audio\/(ogg; ?codecs=opus|mp4|mpeg|aac|amr)$/;
	// A longer one would need more memory, unpacked, than the page can have.
	const MAX_CONVERTED_SECONDS = 30 * 60;
	const CONVERTED_BITRATE = 128000;
	// From this length the sound is unpacked at half the rate, which takes half the memory: at the full rate
	// half an hour in stereo takes almost 700 MB.
	const HALF_RATE_SECONDS = 15 * 60;

	// A sound to send as WhatsApp's Audio does. WhatsApp refuses some that Windows has plenty of, such as WAV,
	// FLAC and Ogg Vorbis; those are made into Opus, what its voice messages are, and sent as that.
	async function prepareSound(file) {
		let refused;
		try {
			const sound = await prepareFile(file, "audio");
			const { type, mimetype } = sound.media || {};
			if ((!type || type === "audio") && (!mimetype || PLAYED_SOUNDS.test(mimetype))) {
				return sound;
			}
			refused = new Error("notAccepted:" + (mimetype || type));
		} catch (e) {
			refused = e;
		}
		let opus;
		try {
			opus = await asOpus(file);
		} catch (e) {
			throw refused;
		}
		return prepareFile(opus, "audio");
	}

	function soundLength(file) {
		const url = URL.createObjectURL(file);
		return new Promise((resolve, reject) => {
			const audio = new Audio();
			audio.preload = "metadata";
			audio.onloadedmetadata = () => resolve(audio.duration);
			audio.onerror = () => reject(new Error("unknownSound"));
			audio.src = url;
		}).finally(() => URL.revokeObjectURL(url));
	}

	async function asOpus(file) {
		const seconds = await soundLength(file);
		if (seconds > MAX_CONVERTED_SECONDS) {
			throw new Error("tooLong");
		}
		const rate = seconds > HALF_RATE_SECONDS ? 24000 : 48000;
		const sound = await new OfflineAudioContext(2, 1, rate).decodeAudioData(await file.arrayBuffer());
		const state = { packets: [], preSkip: 312, error: null, channels: Math.min(2, sound.numberOfChannels), sampleRate: rate };
		const encoder = opusEncoder(state, CONVERTED_BITRATE);
		// A second at a time, waiting for the encoder, so the page does not hold the whole sound twice.
		for (let start = 0; start < sound.length && !state.error; start += rate) {
			const frames = Math.min(rate, sound.length - start);
			const data = new Float32Array(frames * state.channels);
			for (let c = 0; c < state.channels; c++) {
				data.set(sound.getChannelData(c).subarray(start, start + frames), c * frames);
			}
			const piece = new AudioData({
				format: "f32-planar",
				sampleRate: rate,
				numberOfFrames: frames,
				numberOfChannels: state.channels,
				timestamp: Math.round((start * 1e6) / rate),
				data: data,
			});
			encoder.encode(piece);
			piece.close();
			while (encoder.encodeQueueSize > 4 && !state.error) {
				await new Promise((resolve) => setTimeout(resolve, 5));
			}
		}
		if (state.error) {
			throw state.error;
		}
		await encoder.flush();
		encoder.close();
		const blob = oggOpus(state.packets, state.channels, rate, state.preSkip);
		return new File([blob], file.name.replace(/\.[^.]*$/, "") + ".ogg", { type: blob.type });
	}

	// Listening ------------------------------------------------------------------------------------------

	let player = null;
	let playerUrl = null;
	// Stops the download of the sound asked for last, until it plays; null when none is on its way.
	let loadingSound = null;
	let playbackRate = 1;

	// 1, 1.5 or 2 times, as in WhatsApp. The pitch stays the same.
	function setPlaybackRate(rate) {
		playbackRate = Math.min(3, Math.max(0.5, Number(rate) || 1));
		if (player) {
			player.playbackRate = playbackRate;
		}
		return playbackRate;
	}

	// From 0 to 1, from the add-on's settings: one for chats, one for statuses.
	let playbackVolume = 1;

	function setPlaybackVolume(volume) {
		playbackVolume = Math.min(1, Math.max(0, Number(volume)));
		if (player) {
			player.volume = playbackVolume;
		}
		return playbackVolume;
	}

	// Also stops a sound still being downloaded, so it neither plays later nor takes the connection from
	// the next one.
	function stopAudio() {
		const wasPlaying = !!loadingSound || !!(player && !player.paused);
		if (loadingSound) {
			loadingSound.abort();
			loadingSound = null;
		}
		if (player) {
			player.pause();
			player = null;
		}
		if (playerUrl) {
			URL.revokeObjectURL(playerUrl);
			playerUrl = null;
		}
		return wasPlaying;
	}

	// Plays a voice message or other sound. Returns false when it was stopped, or replaced by another,
	// before it started: the user pressed Enter or Escape again while it was being got ready, which is
	// no error.
	async function play(blob, messageId, startAt) {
		stopAudio();
		const url = URL.createObjectURL(blob);
		const audio = new Audio(url);
		player = audio;
		playerUrl = url;
		audio.preservesPitch = true;
		audio.playbackRate = playbackRate;
		audio.volume = playbackVolume;
		// Voice notes and statuses play on the speaker chosen for calls too.
		const sink = callAudio.speaker ? await deviceIdFor("audiooutput", callAudio.speaker) : null;
		if (player !== audio) {
			return false;
		}
		if (sink && audio.setSinkId) {
			await audio.setSinkId(sink).catch(() => {});
			if (player !== audio) {
				return false;
			}
		}
		audio.onended = () => {
			if (player === audio) {
				// Done with: the sound itself would otherwise stay in the page's memory.
				stopAudio();
			}
			emit({ type: "playbackEnded", messageId: messageId || null });
		};
		if (startAt > 0) {
			// From where the user moved the position slider to before playing it.
			audio.currentTime = Number(startAt);
		}
		try {
			await audio.play();
		} catch (e) {
			if (player !== audio || (e && e.name === "AbortError")) {
				return false;
			}
			throw e;
		}
		return true;
	}

	// Where the sound playing is, in seconds, for the position slider.
	function audioPosition() {
		const audio = player;
		if (!audio) {
			return { loaded: false };
		}
		const duration = Number.isFinite(audio.duration) ? audio.duration : 0;
		return { loaded: true, time: audio.currentTime || 0, duration: duration, paused: audio.paused };
	}

	// Moves the sound playing, or paused, to a point in seconds. false when none is loaded.
	function seekAudio(seconds) {
		const audio = player;
		if (!audio) {
			return false;
		}
		const end = Number.isFinite(audio.duration) ? audio.duration : Infinity;
		audio.currentTime = Math.max(0, Math.min(Number(seconds) || 0, end));
		return true;
	}

	// Enter on the voice message playing: pause it, or go on from where it was. "stopped" when nothing
	// is loaded, as after it ended, so the add-on plays it again from the start.
	function togglePause() {
		const audio = player;
		if (!audio) {
			return "stopped";
		}
		if (audio.paused) {
			audio.play().catch(() => {});
			return "playing";
		}
		audio.pause();
		return "paused";
	}

	// The HKDF "info" WhatsApp uses to derive each kind of media's keys.
	const MEDIA_KEY_INFO = {
		ptt: "WhatsApp Audio Keys",
		audio: "WhatsApp Audio Keys",
		image: "WhatsApp Image Keys",
		sticker: "WhatsApp Image Keys",
		video: "WhatsApp Video Keys",
		ptv: "WhatsApp Video Keys",
		gif: "WhatsApp Video Keys",
		document: "WhatsApp Document Keys",
	};

	const MEDIA_HOST = "https://mmg.whatsapp.net";

	// Reads a response's body, giving up once it is longer than limit bytes. The size a message gives is
	// whatever its sender wrote, so it is not trusted: the bytes are counted as they arrive, and a file
	// too large never fills the page's memory.
	async function readLimited(response, limit, onRead) {
		const length = Number(response.headers && response.headers.get("content-length"));
		if (length > limit) {
			throw new Error("mediaGone:tooLarge");
		}
		if (!response.body) {
			return new Uint8Array(0);
		}
		const reader = response.body.getReader();
		const parts = [];
		let total = 0;
		for (;;) {
			const { value, done } = await reader.read();
			if (done) {
				break;
			}
			total += value.length;
			if (total > limit) {
				reader.cancel().catch(() => {});
				throw new Error("mediaGone:tooLarge");
			}
			parts.push(value);
			if (onRead) {
				onRead(total, length);
			}
		}
		const bytes = new Uint8Array(total);
		let at = 0;
		for (const part of parts) {
			bytes.set(part, at);
			at += part.length;
		}
		return bytes;
	}

	// maxBytes is the most the file may have once decrypted. signal, if given, stops the download. onRead, if
	// given, is told how many bytes came and how many there are.
	async function downloadMedia(m, maxBytes, signal, onRead) {
		const info = MEDIA_KEY_INFO[m.type];
		if (!info || !m.directPath || !m.mediaKey) {
			throw new Error("noMedia");
		}
		// The path comes with the message, so it is resolved, not glued on: ".evil.example/x" glued to the
		// host would change the host.
		const url = new URL(m.directPath, MEDIA_HOST);
		if (url.origin !== MEDIA_HOST) {
			throw new Error("noMedia");
		}
		const response = await fetch(url.href, { signal: signal });
		if (!response.ok) {
			throw new Error("mediaGone:" + response.status);
		}
		// Encryption adds up to 16 bytes of padding, and the MAC 10 more.
		const encrypted = await readLimited(response, maxBytes + 26, onRead);
		if (encrypted.length < 26) {
			throw new Error("mediaGone:short");
		}
		const keyBytes = Uint8Array.from(atob(m.mediaKey), (c) => c.charCodeAt(0));
		const base = await crypto.subtle.importKey("raw", keyBytes, "HKDF", false, ["deriveBits"]);
		const expanded = new Uint8Array(
			await crypto.subtle.deriveBits(
				{ name: "HKDF", hash: "SHA-256", salt: new Uint8Array(32), info: new TextEncoder().encode(info) },
				base,
				112 * 8,
			),
		);
		// The last 10 bytes are an HMAC-SHA256 of the IV and the encrypted file, under the media's MAC key.
		// Checked before decrypting, so a damaged or altered file is refused rather than played or saved.
		const iv = expanded.slice(0, 16);
		const macKey = await crypto.subtle.importKey("raw", expanded.slice(48, 80), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
		const signed = new Uint8Array(encrypted.length - 10 + 16);
		signed.set(iv, 0);
		signed.set(encrypted.subarray(0, -10), 16);
		const mac = new Uint8Array(await crypto.subtle.sign("HMAC", macKey, signed)).subarray(0, 10);
		const given = encrypted.subarray(encrypted.length - 10);
		let difference = 0;
		for (let i = 0; i < 10; i++) {
			difference |= mac[i] ^ given[i];
		}
		if (difference !== 0) {
			throw new Error("mediaGone:damaged");
		}
		const key = await crypto.subtle.importKey("raw", expanded.slice(16, 48), "AES-CBC", false, ["decrypt"]);
		const plain = await crypto.subtle.decrypt(
			{ name: "AES-CBC", iv: iv },
			key,
			encrypted.slice(0, -10),
		);
		return new Blob([plain], { type: (m.mimetype || "audio/ogg").split(";")[0] });
	}

	// Describing photos with Meta AI ---------------------------------------------------------------------
	// Alt+P sends the photo to the user's chat with Meta AI with a question, as the user could in WhatsApp,
	// waits for the finished answer and gives it to the add-on to read out.

	const DESCRIBE_MAX_BYTES = 20 * 1024 * 1024;
	const DESCRIBE_WAIT_MS = 120 * 1000;
	// While a description is awaited, Meta AI's answer is not announced as a new message as well.
	let describingIn = null;

	function aiChat() {
		const chat = collections()
			.Chat.getModelsArray()
			.find((c) => isAiChat(c));
		if (!chat) {
			throw new Error("noMetaAi");
		}
		return chat;
	}

	async function describePhoto(messageId, question) {
		const m = getMsg(messageId);
		if (!m || (m.type !== "image" && m.type !== "sticker")) {
			throw new Error("noMedia");
		}
		const chat = aiChat();
		const blob = await downloadMedia(m, DESCRIBE_MAX_BYTES);
		const type = blob.type || "image/jpeg";
		const file = new File([blob], "photo" + (EXTENSIONS[type] || ".jpg"), { type: type });
		const since = Math.floor(Date.now() / 1000) - 2;
		const chatId = chat.id.toString();
		describingIn = chatId;
		try {
			const data = await req("WAWebMediaOpaqueData").createFromData(file, file.type);
			const prep = req("WAWebPrepRawMedia").prepRawMedia(data, {});
			await prep.waitForPrep();
			await sendIn(chat, (to) => prep.sendToChat({ chat: to, options: { caption: String(question || "") } }));
			const answer = await aiAnswerAfter(chat, since);
			try {
				await markSeen(chatId);
			} catch (e) {}
			return answer;
		} finally {
			// A little later: the finished answer's own event may still be on its way.
			setTimeout(() => {
				if (describingIn === chatId) {
					describingIn = null;
				}
			}, 3000);
		}
	}

	// The first finished answer from Meta AI in its chat since a time, or aiTimeout.
	function aiAnswerAfter(chat, since) {
		return new Promise((resolve, reject) => {
			const started = Date.now();
			const timer = setInterval(() => {
				const answer = chat.msgs
					.getModelsArray()
					.filter((m) => !m.id.fromMe && (m.t || 0) >= since && isAiAnswer(m) && !isAiWriting(m))
					.pop();
				const text = answer ? messageInfo(answer).text : "";
				if (text && text.trim()) {
					clearInterval(timer);
					resolve(text);
				} else if (Date.now() - started > DESCRIBE_WAIT_MS) {
					clearInterval(timer);
					reject(new Error("aiTimeout"));
				}
			}, 700);
		});
	}

	// Downloads a message's file for the add-on to save, which then reads it in base64 pieces.
	const downloads = new Map();

	const EXTENSIONS = {
		"image/jpeg": ".jpg",
		"image/png": ".png",
		"image/webp": ".webp",
		"image/gif": ".gif",
		"video/mp4": ".mp4",
		"video/3gpp": ".3gp",
		"audio/ogg": ".ogg",
		"audio/mpeg": ".mp3",
		"audio/mp4": ".m4a",
		"audio/aac": ".aac",
		"application/pdf": ".pdf",
	};

	function suggestedName(m, mime) {
		if (m.filename) {
			return m.filename;
		}
		const when = new Date((m.t || 0) * 1000);
		const pad = (n) => String(n).padStart(2, "0");
		const stamp =
			when.getFullYear() + "-" + pad(when.getMonth() + 1) + "-" + pad(when.getDate()) +
			" at " + pad(when.getHours()) + "." + pad(when.getMinutes()) + "." + pad(when.getSeconds());
		const kinds = { image: "Image", sticker: "Sticker", video: "Video", ptv: "Video", ptt: "Audio", audio: "Audio" };
		return "WhatsApp " + (kinds[m.type] || "File") + " " + stamp + (EXTENSIONS[mime] || "");
	}

	function suggestedFileName(messageId) {
		const m = getMsg(messageId);
		return suggestedName(m, (m.mimetype || "").split(";")[0]);
	}

	async function downloadStart(messageId) {
		sweepBuffers();
		const m = getMsg(messageId);
		if (m.size && m.size > MAX_FILE_BYTES) {
			throw new Error("fileTooLarge:" + MAX_FILE_BYTES / 1024 / 1024);
		}
		let blob;
		try {
			// The length the server gives, or else the size the message claims.
			blob = await downloadMedia(m, MAX_FILE_BYTES, undefined, (done, length) => {
				transfers.set(messageId, { done: done, total: length || m.size || 0 });
			});
		} catch (e) {
			if (e.message === "mediaGone:tooLarge") {
				throw new Error("fileTooLarge:" + MAX_FILE_BYTES / 1024 / 1024);
			}
			throw e;
		} finally {
			transfers.delete(messageId);
		}
		if (blob.size > MAX_FILE_BYTES) {
			throw new Error("fileTooLarge:" + MAX_FILE_BYTES / 1024 / 1024);
		}
		const bytes = new Uint8Array(await blob.arrayBuffer());
		const id = messageId + ":" + Date.now();
		downloads.set(id, bytes);
		bufferStarted.set(id, Date.now());
		return { id: id, size: bytes.length, name: suggestedName(m, blob.type), mime: blob.type };
	}

	function downloadChunk(id, offset, length) {
		const bytes = downloads.get(id);
		if (!bytes) {
			throw new Error("noDownload");
		}
		const part = bytes.subarray(offset, offset + length);
		let text = "";
		for (let i = 0; i < part.length; i += 32768) {
			text += String.fromCharCode.apply(null, part.subarray(i, i + 32768));
		}
		return btoa(text);
	}

	function downloadEnd(id) {
		downloads.delete(id);
		bufferStarted.delete(id);
		return true;
	}

	// A voice note or audio file longer than this is not a real one: 64 MB is hours of speech.
	const MAX_AUDIO_PLAY_BYTES = 64 * 1024 * 1024;

	// The sound asked for last is the one that plays: whatever played, or was still being downloaded, stops.
	// Returns false when that happens to this one before it starts.
	async function playMessage(messageId, startAt) {
		stopAudio();
		return playDownload(downloadSound(messageId), messageId, startAt);
	}

	// Begins downloading a message's sound: which message, what stops the download, and its file to wait for.
	function downloadSound(messageId, maxBytes) {
		// getMsg also finds statuses, which are not in the chats' messages.
		const m = getMsg(messageId);
		const limit = m.type === "ptt" || m.type === "audio" ? MAX_AUDIO_PLAY_BYTES : MAX_FILE_BYTES;
		const controller = new AbortController();
		const file = downloadMedia(m, Math.min(limit, maxBytes || limit), controller.signal);
		return { id: messageId, controller: controller, file: file };
	}

	async function playDownload(download, messageId, startAt, arrived) {
		const loading = download.controller;
		loadingSound = loading;
		let blob;
		try {
			blob = await download.file;
		} catch (e) {
			if (loadingSound !== loading) {
				return false;
			}
			loadingSound = null;
			throw e;
		}
		if (loadingSound !== loading) {
			return false;
		}
		loadingSound = null;
		if (arrived) {
			arrived(blob);
		}
		return play(blob, messageId, startAt);
	}

	// Statuses play at once when gone through, as videos in TikTok do: while one plays, the next one is
	// downloaded. Only one ahead, and only once the one shown has arrived, so that it never waits for
	// another. The last few are kept, to go back to one or play it again without downloading it twice.
	const KEPT_STATUSES = 3;
	const KEPT_STATUS_BYTES = 32 * 1024 * 1024;
	const AHEAD_STATUS_BYTES = 16 * 1024 * 1024;
	const keptStatuses = new Map();
	let aheadStatus = null;

	function keepStatus(messageId, blob) {
		keptStatuses.delete(messageId);
		keptStatuses.set(messageId, blob);
		let bytes = 0;
		for (const kept of keptStatuses.values()) {
			bytes += kept.size;
		}
		// The one used longest ago goes first.
		for (const [id, kept] of keptStatuses) {
			if (keptStatuses.size <= KEPT_STATUSES && bytes <= KEPT_STATUS_BYTES) {
				break;
			}
			keptStatuses.delete(id);
			bytes -= kept.size;
		}
	}

	function stopAhead() {
		if (aheadStatus) {
			aheadStatus.controller.abort();
			aheadStatus = null;
		}
	}

	// Downloads the status that comes next. Marks nothing as seen: only showing a status does that.
	function prepareStatus(messageId) {
		if (loadingSound) {
			return false;
		}
		if (keptStatuses.has(messageId) || (aheadStatus && aheadStatus.id === messageId)) {
			return true;
		}
		stopAhead();
		const ahead = downloadSound(messageId, AHEAD_STATUS_BYTES);
		aheadStatus = ahead;
		ahead.file.then(
			(blob) => {
				if (aheadStatus === ahead) {
					aheadStatus = null;
					keepStatus(messageId, blob);
				}
			},
			() => {
				// Too large, or no connection: it is downloaded when it is shown.
				if (aheadStatus === ahead) {
					aheadStatus = null;
				}
			},
		);
		return true;
	}

	function forgetStatuses() {
		stopAhead();
		keptStatuses.clear();
		return true;
	}

	async function playStatus(messageId) {
		stopAudio();
		const arrived = (blob) => keepStatus(messageId, blob);
		const kept = keptStatuses.get(messageId);
		if (kept) {
			arrived(kept);
			return play(kept, messageId);
		}
		if (aheadStatus && aheadStatus.id === messageId) {
			// Already on its way: what has arrived of it is not downloaded again. It had a smaller limit than
			// a status shown has, so one too large for that is downloaded anew.
			const ahead = aheadStatus;
			aheadStatus = null;
			try {
				return await playDownload(ahead, messageId, 0, arrived);
			} catch (e) {
				if (e.message !== "mediaGone:tooLarge") {
					throw e;
				}
			}
			if (loadingSound || player) {
				return false;
			}
		}
		stopAhead();
		return playDownload(downloadSound(messageId), messageId, 0, arrived);
	}

	// Playing a status without waiting for its download: the add-on asks for them one after another, and
	// the next one, or a stop, must not wait until this one has arrived. statusStarted then waits.
	let starting = null;

	function startStatus(messageId) {
		const started = playStatus(messageId);
		// A failure is told by statusStarted, if it is still asked for.
		started.catch(() => {});
		starting = { messageId: messageId, started: started };
		return true;
	}

	// Whether the status startStatus was asked for plays: false when it was stopped or replaced first.
	async function statusStarted(messageId) {
		return starting && starting.messageId === messageId ? starting.started : false;
	}

	async function playRecording(noteId) {
		const note = failedRecordings.get(noteId) || recorded;
		if (!note) {
			throw new Error("noRecording");
		}
		return play(note.file, null);
	}

	// Contact and group info, as WhatsApp shows it ---------------------------------------------------

	function aboutModule(name, member) {
		try {
			const module = req(name);
			return module?.[member] ? module : module?.default;
		} catch (e) {
			return null;
		}
	}

	let loadingAboutBundle = null;
	const memberAboutCache = new Map();
	const MEMBER_ABOUT_CACHE_MS = 30000;
	const MEMBER_ABOUT_CACHE_LIMIT = 128;

	function cachedMemberAbout(id, now) {
		const item = memberAboutCache.get(id);
		if (!item) {
			return null;
		}
		if (item.expiresAt > now) {
			return item.text;
		}
		memberAboutCache.delete(id);
		return null;
	}

	function rememberMemberAbout(id, text, expiresAt = Infinity) {
		const expiry = Math.min(Date.now() + MEMBER_ABOUT_CACHE_MS, expiresAt);
		if (memberAboutCache.size >= MEMBER_ABOUT_CACHE_LIMIT) {
			memberAboutCache.delete(memberAboutCache.keys().next().value);
		}
		memberAboutCache.set(id, { text: text, expiresAt: expiry });
	}

	function textStatusExpiry(result) {
		const { lastUpdateTime, ephemeralDurationSeconds } = result;
		return Number.isFinite(lastUpdateTime) && lastUpdateTime > 0 &&
			Number.isFinite(ephemeralDurationSeconds) && ephemeralDurationSeconds > 0
			? (lastUpdateTime + ephemeralDurationSeconds) * 1000
			: Infinity;
	}

	async function textStatusBridge(member) {
		let bridge = aboutModule("WAWebContactTextStatusBridge", member);
		if (typeof bridge?.[member] !== "function") {
			// The modern About bridge may only be registered by the profile bundle.
			loadingAboutBundle ??= loadBundle("WAWebProfileDrawer.react").finally(() => {
				loadingAboutBundle = null;
			});
			await loadingAboutBundle;
			bridge = aboutModule("WAWebContactTextStatusBridge", member);
		}
		return typeof bridge?.[member] === "function" ? bridge : null;
	}

	async function contactAbout(personId, forMember = false) {
		try {
			const wid = typeof personId === "string" ? req("WAWebWidFactory").createWid(personId) : personId;
			const id = String(wid);
			const cached = forMember ? cachedMemberAbout(id, Date.now()) : null;
			if (cached !== null) {
				return cached;
			}
			const bridge = await textStatusBridge("getTextStatus");
			if (bridge) {
				const result = await bridge.getTextStatus(wid);
				if (!result) {
					return null;
				}
				if (result.error) {
					return result.error.statusCode === 401 ? "" : null;
				}
				const expiresAt = textStatusExpiry(result);
				const text = typeof result.text === "string" && expiresAt > Date.now() ? result.text.trim() : "";
				if (forMember && text) {
					rememberMemberAbout(id, text, expiresAt);
				}
				return text;
			}

			// Older builds keep About in the text status collection or contact-status action.
			const store = aboutModule("WAWebTextStatusCollection", "TextStatusCollection")?.TextStatusCollection;
			const legacy = aboutModule("WAWebContactStatusBridge", "getStatus");
			let status;
			if (typeof store?.find === "function") {
				status = await store.find(wid);
			} else if (typeof legacy?.getStatus === "function") {
				status = await legacy.getStatus({ token: "", wid: wid });
			} else {
				status = await aboutModule("WAWebStatusContactAction", "getStatus").getStatus(wid);
			}
			const raw = status && (status.status ?? status.attributes?.status);
			const text = typeof raw === "string" ? raw.trim() : "";
			if (forMember && text) {
				rememberMemberAbout(id, text);
			}
			return text;
		} catch (e) {
			return e?.statusCode === 401 ? "" : null;
		}
	}

	async function saveProfileAbout(text) {
		try {
			const bridge = await textStatusBridge("setTextStatus");
			if (bridge) {
				const me = meWid();
				let emoji = null;
				let duration = null;
				if (text) {
					const reader = await textStatusBridge("getTextStatus");
					const previous = await reader?.getTextStatus(me);
					if (!previous || previous.error) {
						throw new Error("aboutReadFailed");
					}
					emoji = typeof previous.emoji === "string" ? previous.emoji : null;
					// -1 is WhatsApp's infinite duration when there is no existing duration to keep.
					duration = Number.isInteger(previous.ephemeralDurationSeconds) && previous.ephemeralDurationSeconds > 0
						? previous.ephemeralDurationSeconds
						: -1;
				}
				const result = await bridge.setTextStatus(text || null, emoji, duration);
				if (result?.result !== "SUCCESS") {
					throw new Error("aboutSaveFailed");
				}
				memberAboutCache.delete(String(me));
				return true;
			}
			if (!text) {
				// The older profile action only accepts a non-empty About.
				return false;
			}
			const legacy = aboutModule("WAWebStatusContactAction", "setMyStatus")
				|| aboutModule("WAWebContactStatusBridge", "setMyStatus");
			const result = await legacy.setMyStatus(text);
			if (result === false || result?.result === "FAILURE") {
				throw new Error("aboutSaveFailed");
			}
			try {
				memberAboutCache.delete(String(meWid()));
			} catch (e) {
				// The older save can succeed even if this build cannot resolve the owner's id locally.
			}
			return true;
		} catch (e) {
			throw new Error("aboutSaveFailed");
		}
	}

	async function contactInfo(chatId) {
		const chat = getChat(chatId);
		const C = collections();
		if (isGroupChat(chat)) {
			const abilities = await groupAbilities(chatId);
			const gm = chat.groupMetadata || {};
			const people = gm.participants ? gm.participants.getModelsArray() : [];
			const myIds = myIdSet();
			const owner = gm.owner ? contactName(gm.owner) : "";
			const now = Date.now();
			const tagOf = await memberTags(chat);
			return {
				kind: "group",
				title: chatTitle(chat),
				description: abilities.description || "",
				created: gm.creation || 0,
				creator: owner,
				abilities: abilities,
				canSetTag: !!abilities.member && canSendTags(),
				participants: people
					.map((p) => {
						const id = String(p.id);
						const about = cachedMemberAbout(id, now);
						const phone = memberPhone(p.id);
						const username = contactUsername(C.Contact.get(p.id));
						const tag = tagOf(p.id);
						return {
							id: id,
							name: contactName(p.id),
							admin: !!(p.isAdmin || p.isSuperAdmin),
							isMe: myIds.has(id),
							...(tag ? { tag } : {}),
							...(about ? { about } : {}),
							...(phone ? { phone } : {}),
							...(username ? { username } : {}),
						};
					})
					.sort((a, b) => b.isMe - a.isMe || b.admin - a.admin || a.name.localeCompare(b.name)),
			};
		}
		const contact = C.Contact.get(chat.id);
		const phone = contact?.phoneNumber || (chat.id.server === "c.us" ? chat.id : null);
		return userContactInfo(chat.id, chatTitle(chat), contact, phone?.user ? "+" + phone.user : "");
	}

	async function groupMemberInfo(groupId, memberId) {
		const wid = groupMemberWid(groupId, memberId);
		const contact = collections().Contact.get(wid);
		return userContactInfo(wid, contactName(wid), contact, memberPhone(wid), true);
	}

	// The chat WhatsApp has with a person, under their number or their newer id; null when there is none.
	function knownPersonChat(wid) {
		const C = collections();
		const other = alternateStatusId(wid);
		const chat = C.Chat.get(wid) || (other && C.Chat.get(other));
		return chat && !isGroupChat(chat) ? chat : null;
	}

	// A chat as it is now with what the user may do in it, for a menu about to open.
	function chatState(chatId) {
		return { chat: chatInfo(getChat(chatId)), abilities: chatAbilities(chatId) };
	}

	async function userContactInfo(wid, title, contact, phone, forMember = false) {
		const about = await contactAbout(wid, forMember);
		let common = [];
		try {
			if (contact) {
				const C = collections();
				common = (await req("WAWebFindCommonGroupsContactAction").findCommonGroups(contact))
					.filter((g) => !isShut(C.Chat.get(g.id) || {}))
					.map((g) => {
						const groupChat = C.Chat.get(g.id);
						// id is empty for a group whose chat is not here to open.
						return { id: groupChat ? String(g.id) : "", title: groupChat ? chatTitle(groupChat) : String(g.id) };
					});
			}
		} catch (e) {
			// Leave the list empty.
		}
		const username = contactUsername(contact);
		const chat = knownPersonChat(wid);
		return {
			kind: "user",
			title: title,
			isMe: myIdSet().has(String(wid)),
			// The chat with them, or null when there is none yet.
			chat: chat ? chatInfo(chat) : null,
			name: contact?.name || "",
			pushname: contact?.pushname || "",
			phone: phone,
			...(username ? { username } : {}),
			about: about ?? (forMember ? "" : contact?.textStatusString ?? ""),
			business: !!contact?.isBusiness,
			blocked: !!contact?.isContactBlocked,
			commonGroups: common,
		};
	}

	// Status updates ---------------------------------------------------------------------------------------

	const STATUS_LIFETIME = 24 * 60 * 60;

	function statusAuthors(C, personId = "") {
		const people = C.Status?.getModelsArray() || [];
		if (!people.length) {
			return [];
		}
		const myIds = myIdSet();
		return people.filter((s) => {
			const id = String(s.id);
			return s.msgs?.length && !myIds.has(id) && (!personId || id === personId);
		});
	}

	function activeStatusMessages(status, now) {
		return status.msgs.getModelsArray().filter((m) => {
			const t = messageTime(m);
			return !m.isNotification && m.type !== "revoked" && (!t || t + STATUS_LIFETIME > now);
		});
	}

	function statusMessageViewed(status, message) {
		return status.unreadCount === 0
			|| (typeof message.ack === "number" && message.ack >= 3)
			|| !!message.isViewed
			|| !!status.readKeys?.[String(message.id)];
	}

	// Which of a person's active statuses, oldest first, the user has not seen. WhatsApp counts them itself
	// (unreadCount): a new status after three seen ones is 1, while the seen ones do not always carry a mark of
	// their own, which made all 4 count as unseen. The newest ones are the unseen ones.
	function unseenStatuses(status, items) {
		const marked = items.map((m) => !statusMessageViewed(status, m));
		const count = typeof status.unreadCount === "number" && status.unreadCount >= 0
			? Math.min(status.unreadCount, items.length)
			: marked.filter(Boolean).length;
		return items.map((m, i) => i >= items.length - count);
	}

	function alternateStatusId(id) {
		try {
			const wid = typeof id === "string" ? req("WAWebWidFactory").createWid(id) : id;
			const alternate = wid.server === "lid"
				? phoneWidOf(wid)
				: wid.server === "c.us" && req("WAWebApiContact").getCurrentLid(wid);
			return alternate ? String(alternate) : "";
		} catch (e) {
			return "";
		}
	}

	function chatStatuses(C) {
		const byId = new Map();
		const now = Date.now() / 1000;
		let nextExpiry = Infinity;
		for (const author of statusAuthors(C)) {
			const items = activeStatusMessages(author, now).sort((a, b) => messageTime(a) - messageTime(b));
			if (!items.length) {
				continue;
			}
			const id = String(author.id);
			const unseen = unseenStatuses(author, items).filter(Boolean).length;
			const status = { id, count: items.length, unseen: unseen, seen: unseen === 0 };
			byId.set(id, status);
			// Status and chat can use different WhatsApp identifiers for the same contact.
			const alias = alternateStatusId(author.id);
			if (alias && !byId.has(alias)) {
				byId.set(alias, status);
			}
			for (const item of items) {
				const t = messageTime(item);
				if (t) {
					nextExpiry = Math.min(nextExpiry, t + STATUS_LIFETIME);
				}
			}
		}
		scheduleStatusExpiry(nextExpiry);
		return byId;
	}

	// The people who posted statuses, unseen first, each with their status items oldest first.
	function statuses(personId = "") {
		const now = Date.now() / 1000;
		return statusAuthors(collections(), personId)
			.map((s) => {
				const active = activeStatusMessages(s, now).sort((a, b) => messageTime(a) - messageTime(b));
				const unseen = unseenStatuses(s, active);
				const items = active.map((m, i) => ({ ...messageInfo(m), viewed: !unseen[i] }));
				const last = items.length ? items[items.length - 1] : null;
				return {
					id: String(s.id),
					name: contactName(s.id),
					unread: items.filter((item) => !item.viewed).length,
					t: last ? last.t : s.t || 0,
					items: items,
				};
			})
			.filter((s) => s.items.length)
			.sort((a, b) => (b.unread > 0) - (a.unread > 0) || b.t - a.t);
	}

	// Seen, as viewing it in WhatsApp does: the poster sees the user among the viewers, unless the user
	// turned read receipts off in WhatsApp.
	async function statusSeen(messageId) {
		const m = getMsg(messageId);
		// WhatsApp's own record of what was seen comes first: the receipt below goes through WhatsApp's job
		// queue, whose promise did not settle, and the person stayed at "4 new" however often their
		// statuses were watched.
		try {
			const C = collections();
			const status = C.Status && C.Status.getModelsArray().find((x) => x.msgs && x.msgs.get(messageId));
			if (status && typeof status.handleReadStatus === "function") {
				status.handleReadStatus(m.id);
				chatsChanged();
			}
		} catch (e) {
			// Then only the count stays as it was.
		}
		// With the time it was seen, in seconds: without it the receipt went out with t="undefined", and the
		// poster never saw the user among the viewers.
		const seenAt = Math.floor(Date.now() / 1000);
		const sending = Promise.resolve(req("WAWebContactStatusBridge").sendReadStatus(m, seenAt, undefined));
		sending.catch(() => {});
		// The receipt is queued; waiting for it longer would only hold the call.
		const outcome = await Promise.race([
			sending.then(() => "sent"),
			new Promise((resolve) => setTimeout(() => resolve("queued"), 10000)),
		]);
		return outcome;
	}

	// WhatsApp Web cannot react to a status: sendReactionToMsg looks up the message's chat, and a status,
	// on status@broadcast, has none ("Getter was called with undefined data" in getIsNewsletter). So a like
	// is sent as phones send a status quick reaction: the emoji as a reply quoting the status, in the
	// poster's own chat.
	async function likeStatus(messageId, emoji) {
		return replyStatus(messageId, emoji || "\u2764\ufe0f");
	}

	// A reply to a status goes to the poster's chat, quoting the status, as in WhatsApp.
	async function replyStatus(messageId, text) {
		if (typeof text !== "string" || !text.trim()) {
			throw new Error("emptyMessage");
		}
		const m = getMsg(messageId);
		const author = m.author || (m.id && m.id.participant);
		// Never m.from: for a status that is status@broadcast, and the reply would go to everyone.
		if (!author || String(author) === "status@broadcast") {
			throw new Error("failed:status without an author");
		}
		const result = await req("WAWebFindChatAction").findOrCreateLatestChat(author);
		const chat = (result && result.chat) || result;
		await req("WAWebSendTextMsgChatAction").sendTextMsgToChat(chat, text, { quotedMsg: m });
		return true;
	}

	// Recent calls, newest first, from the call entries WhatsApp keeps in chats.
	// The group calls going on now that the user could join, as WhatsApp's Join buttons show them.
	function ongoingCalls() {
		const C = collections();
		let list = [];
		try {
			list = req("WAWebVoipOngoingCallCollection").WAWebVoipOngoingCallCollection.getModelsArray();
		} catch (e) {
			return [];
		}
		let active = null;
		try {
			active = req("WAWebCallCollection").activeCall;
		} catch (e) {}
		const result = [];
		for (const m of list) {
			const chat = m.id && m.id.remote && C.Chat.get(m.id.remote);
			if (!chat) {
				continue;
			}
			const joined = !!(
				active &&
				!inLobby(active) &&
				((active.isGroup && String(active.groupJid) === String(chat.id) && !ringingGroupCall(chat)) ||
					(m.isCallLink && active.isCallLink && String(active.callLinkToken) === String(m.callLinkToken)))
			);
			result.push({
				id: "ongoing_" + msgId(m),
				callId: String((m.id && m.id.id) || ""),
				chatId: String(chat.id),
				name: chatTitle(chat),
				group: true,
				ongoing: true,
				joined: joined,
				video: !!m.isVideoCall,
				t: m.t || 0,
			});
		}
		return result;
	}

	function recentCalls(limit) {
		const C = collections();
		return ongoingCalls().concat(recentCallLog(C, limit));
	}

	function recentCallLog(C, limit) {
		return C.Msg.getModelsArray()
			.filter((m) => m.type === "call_log")
			.sort((a, b) => (b.t || 0) - (a.t || 0))
			.slice(0, limit || 100)
			.map((m) => {
				const chat = m.id.remote && C.Chat.get(m.id.remote);
				const duration = Number(m.callDuration) || 0;
				return {
					id: msgId(m),
					chatId: chat ? chat.id._serialized : String(m.id.remote),
					name: chat ? chatTitle(chat) : String((m.id.remote && m.id.remote.user) || ""),
					outgoing: !!m.id.fromMe,
					missed: !m.id.fromMe && !duration,
					video: !!m.isVideoCall,
					group: !!(chat && isGroupChat(chat)),
					duration: duration,
					t: m.t || 0,
				};
			});
	}

	// Calls ----------------------------------------------------------------------------------------------

	// The microphone and sound processing WhatsApp gets when it asks for the microphone for a call.
	// The add-on's own voice note recording asks separately and is left alone.
	let callAudio = { microphone: "", processing: "whatsapp", speaker: "" };
	let ownMicrophoneRequest = false;
	let originalGetUserMedia = null;
	// The speaker WhatsApp was last told to use; null until it is told once.
	let appliedSpeaker = null;

	// A device's id from its name; "default" (the browser's, which follows Windows) for an empty name.
	async function deviceIdFor(kind, label) {
		if (!label) {
			return "default";
		}
		const devices = await navigator.mediaDevices.enumerateDevices();
		const device = devices.find((d) => d.kind === kind && d.label === label);
		return device ? device.deviceId : null;
	}

	// The microphones and speakers, by name, without the browser's "Default" and "Communications" copies.
	async function audioDevices() {
		const devices = await navigator.mediaDevices.enumerateDevices();
		const named = (kind) =>
			devices
				.filter((d) => d.kind === kind && d.deviceId !== "default" && d.deviceId !== "communications")
				.map((d) => d.label);
		return { microphones: named("audioinput"), speakers: named("audiooutput") };
	}

	function callInProgress() {
		try {
			return !!req("WAWebCallCollection").activeCall;
		} catch (e) {
			return false;
		}
	}

	// Changes take effect at once: during a call through WhatsApp's own device switching, as when the
	// user picks another device in WhatsApp's call screen; otherwise for the next call.
	async function setCallAudio(options) {
		options = options || {};
		const before = callAudio;
		callAudio = {
			microphone: options.microphone || "",
			processing: options.processing || "whatsapp",
			speaker: options.speaker || "",
		};
		if (options.volume !== undefined) {
			setCallVolume(options.volume);
		}
		const result = { speaker: false, microphone: false };
		let devices;
		try {
			devices = req("WAWebVoipAudioCaptureAndPlayback");
		} catch (e) {
			// WhatsApp changed: calls keep its own devices, and everything else goes on.
			return result;
		}
		if (callAudio.speaker !== appliedSpeaker) {
			const id = await deviceIdFor("audiooutput", callAudio.speaker);
			if (id) {
				try {
					// With no call, WhatsApp keeps it as its choice for the next one.
					await devices.switchAudioOutputDevice(id);
					appliedSpeaker = callAudio.speaker;
					result.speaker = true;
				} catch (e) {
					// The browser's speaker stays.
				}
				if (player && player.setSinkId) {
					player.setSinkId(id).catch(() => {});
				}
			}
		}
		if (callAudio.microphone !== before.microphone && callInProgress()) {
			const id = await deviceIdFor("audioinput", callAudio.microphone);
			if (id) {
				try {
					result.microphone = !!(await devices.switchAudioInputDevice(id));
				} catch (e) {
					// The call keeps its microphone.
				}
			}
		}
		return result;
	}

	// How loud the other person is in a call, from 0 to 1. WhatsApp plays call audio either through an
	// AudioContext or a media element showing a stream; both are caught as they are made, so a change
	// applies at once, during the call too.
	// The prototypes are patched once per page, so their state belongs to the page, not to this copy of
	// the bridge: a newer copy installed into the same page must reach the gains the first one made.
	const callLoudness =
		window.__waAccessCallAudio || (window.__waAccessCallAudio = { volume: 1, gains: new Set(), media: new Set() });

	function installCallVolume() {
		if (window.__waAccessCallVolume) {
			return;
		}
		window.__waAccessCallVolume = true;
		const connect = AudioNode.prototype.connect;
		AudioNode.prototype.connect = function (target, ...rest) {
			if (target instanceof AudioDestinationNode && !this.__waAccessGain) {
				const context = target.context;
				if (!context.__waAccessGain) {
					const gain = context.createGain();
					gain.__waAccessGain = true;
					gain.gain.value = callLoudness.volume;
					connect.call(gain, target);
					context.__waAccessGain = gain;
					callLoudness.gains.add(gain);
				}
				connect.call(this, context.__waAccessGain, ...rest);
				return target;
			}
			return connect.call(this, target, ...rest);
		};
		const source = Object.getOwnPropertyDescriptor(HTMLMediaElement.prototype, "srcObject");
		Object.defineProperty(HTMLMediaElement.prototype, "srcObject", {
			configurable: true,
			enumerable: source.enumerable,
			get() {
				return source.get.call(this);
			},
			set(value) {
				source.set.call(this, value);
				if (value instanceof MediaStream) {
					callLoudness.media.add(this);
					this.volume = callLoudness.volume;
				} else {
					callLoudness.media.delete(this);
				}
			},
		});
	}

	// Calls that ended leave their audio behind; the page-wide sets would otherwise grow with every call.
	function forgetClosedCallAudio() {
		for (const gain of callLoudness.gains) {
			if (gain.context.state === "closed") {
				callLoudness.gains.delete(gain);
			}
		}
		for (const media of callLoudness.media) {
			const stream = media.srcObject;
			if (!(stream instanceof MediaStream) || !stream.active) {
				callLoudness.media.delete(media);
			}
		}
	}

	function setCallVolume(volume) {
		installCallVolume();
		forgetClosedCallAudio();
		callLoudness.volume = Math.min(1, Math.max(0, Number(volume)));
		for (const gain of callLoudness.gains) {
			gain.gain.value = callLoudness.volume;
		}
		for (const media of callLoudness.media) {
			media.volume = callLoudness.volume;
		}
		return callLoudness.volume;
	}

	async function callAudioConstraints(audio) {
		const result = typeof audio === "object" && audio ? Object.assign({}, audio) : {};
		if (callAudio.microphone) {
			try {
				const devices = await navigator.mediaDevices.enumerateDevices();
				const device = devices.find((d) => d.kind === "audioinput" && d.label === callAudio.microphone);
				if (device) {
					result.deviceId = { exact: device.deviceId };
				}
			} catch (e) {
				// The browser's default microphone, then.
			}
		}
		if (callAudio.processing === "echoOnly") {
			result.echoCancellation = true;
			result.noiseSuppression = false;
			result.autoGainControl = false;
		} else if (callAudio.processing === "none") {
			result.echoCancellation = false;
			result.noiseSuppression = false;
			result.autoGainControl = false;
		}
		return result;
	}

	function hookMicrophone() {
		if (originalGetUserMedia || !navigator.mediaDevices) {
			return;
		}
		originalGetUserMedia = navigator.mediaDevices.getUserMedia.bind(navigator.mediaDevices);
		navigator.mediaDevices.getUserMedia = async function (constraints) {
			if (!ownMicrophoneRequest && constraints && constraints.audio) {
				constraints = Object.assign({}, constraints, { audio: await callAudioConstraints(constraints.audio) });
			}
			return originalGetUserMedia(constraints);
		};
	}

	function unhookMicrophone() {
		if (originalGetUserMedia) {
			navigator.mediaDevices.getUserMedia = originalGetUserMedia;
			originalGetUserMedia = null;
		}
	}

	function voipStack() {
		return req("WAWebVoipStackInterface").getVoipStackInterface();
	}

	// The call in progress, ringing, or just ended; null when there is none.
	function callState() {
		let call;
		try {
			call = req("WAWebCallCollection").activeCall;
		} catch (e) {
			return null;
		}
		if (!call) {
			return null;
		}
		const S = req("WAWebVoipCallStateUtils");
		const state = typeof call.getState === "function" ? call.getState() : call.state;
		const peer = call.peerJid;
		const C = collections();
		let name = null;
		try {
			// A group call is named after its group, as WhatsApp shows it.
			const group = call.isGroup && call.groupJid ? C.Chat.get(call.groupJid) : null;
			name = group ? chatTitle(group) : peer ? personName(contactOf(peer)) : null;
			if (!name) {
				const chat = C.Chat.get(peer);
				name = chat ? chatTitle(chat) : null;
			}
		} catch (e) {
			// The number below.
		}
		const check = (f) => {
			try {
				return !!S[f](state);
			} catch (e) {
				return false;
			}
		};
		return {
			id: String(call.id),
			state: String(state),
			incoming: !call.outgoing,
			ringing: check("isCallRinging") || check("isCallIncoming"),
			connecting: check("isCallConnecting"),
			connected: check("isCallConnected"),
			ended: check("isCallTerminal"),
			video: !!call.isVideo,
			group: !!call.isGroup,
			name: name || (peer && peer.user ? "+" + peer.user : ""),
			chatId: peer ? String(peer) : "",
			// Where to write during the call: a call with several people outside a group has no such chat.
			textChatId: call.isGroup ? String(call.groupJid || "") : peer ? String(peer) : "",
			since: call.offerTime || 0,
			muted: !!call.selfMicMuted,
			participants: call.isGroup ? callParticipants(call) : [],
			myHand: call.isGroup ? callFlag(call, "isHandRaisedForParticipant", meWid()) : false,
		};
	}

	// Who spoke when, in the group call: WhatsApp tells the call each time someone's voice is heard.
	const lastSpoke = new Map();
	let speakerCall = null;

	function noteSpeaker(data) {
		if (data && data.participantJid) {
			lastSpoke.set(String(data.participantJid), Date.now());
		}
	}

	function watchSpeakers(call) {
		if (speakerCall === call) {
			return;
		}
		if (speakerCall && speakerCall.off) {
			speakerCall.off("participantAudioLevelChange", noteSpeaker);
		}
		speakerCall = call;
		lastSpoke.clear();
		if (call && call.on) {
			call.on("participantAudioLevelChange", noteSpeaker);
		}
	}

	const SPEAKING_MS = 2500;

	// The people heard in the last moments, the most recent first.
	function speakers() {
		let call;
		try {
			call = req("WAWebCallCollection").activeCall;
		} catch (e) {
			return [];
		}
		if (!call) {
			return [];
		}
		if (!call.isGroup) {
			return call.peerAudioLevel > 0 ? [callState().name] : [];
		}
		const now = Date.now();
		const mine = myIdSet();
		return [...lastSpoke]
			.filter(([jid, at]) => now - at < SPEAKING_MS && !mine.has(jid))
			.sort((a, b) => b[1] - a[1])
			.map(([jid]) => contactName(jid));
	}

	function callFlag(call, method, jid) {
		try {
			return !!call[method](jid);
		} catch (e) {
			return false;
		}
	}

	// Everyone invited to a group call: whether they are in it, muted, or have a hand raised.
	function callParticipants(call) {
		watchSpeakers(call);
		const connected = new Set((call.groupCallParticipantsConnected || []).map(String));
		const mine = myIdSet();
		const people = [];
		for (const jid of call.groupCallParticipants || []) {
			const id = String(jid);
			if (mine.has(id)) {
				continue;
			}
			people.push({
				id: id,
				name: contactName(jid),
				connected: connected.has(id),
				muted: callFlag(call, "isParticipantMicMuted", jid),
				hand: callFlag(call, "isHandRaisedForParticipant", jid),
				reaction: callReactionOf(call, jid),
			});
		}
		return people;
	}

	// The emoji someone just sent in the call; WhatsApp shows it for a few seconds, then clears it.
	function callReactionOf(call, jid) {
		try {
			const value = call.getReactionForParticipant(jid);
			if (!value) {
				return "";
			}
			return String(typeof value === "string" ? value : value.reaction || value.emoji || value.reactionText || "");
		} catch (e) {
			return "";
		}
	}

	async function raiseHand(raised) {
		const stack = await voipStack();
		await stack.raiseHand(!!raised);
		return !!raised;
	}

	async function callReaction(emoji) {
		const stack = await voipStack();
		await stack.sendReaction(String(emoji || ""));
		return true;
	}

	// Asks someone in the group call to mute their microphone, as WhatsApp's participant menu does.
	async function askToMute(jid) {
		const stack = await voipStack();
		await stack.requestPeerMute(req("WAWebWidFactory").createWid(jid));
		return true;
	}

	// Answers with the microphone on and the camera off, as a voice call even when it is a video call.
	async function answerCall() {
		const stack = await voipStack();
		try {
			req("WAWebCallRingtone").stopCallRingtone();
		} catch (e) {
			// No ringtone playing.
		}
		try {
			req("WAWebVoipCallAudioUnlock").prepareCallAudioElement();
		} catch (e) {
			// Older versions play call audio without this.
		}
		await stack.acceptCall(true, false, 0);
		return true;
	}

	async function declineCall() {
		const stack = await voipStack();
		await stack.rejectCallWithEndReason(req("WAWebVoipWaCallEnums").RejectEndReason.Self);
		return true;
	}

	async function endCall() {
		const stack = await voipStack();
		await stack.endCall(req("WAWebVoipSignalingEnums").EndCallReason.Self, true);
		return true;
	}

	async function muteCall(muted) {
		const stack = await voipStack();
		await stack.setCallMute(!!muted);
		return !!muted;
	}

	// Calls a person, as WhatsApp's call button does.
	async function startCall(chatId, video) {
		const chat = getChat(chatId);
		if (isGroupChat(chat)) {
			throw new Error("groupCall");
		}
		const started = await req("WAWebVoipStartCall").startWAWebVoipCall(chat.id, !!video, 0, 0, null, {
			entryTrust: "user_gesture",
		});
		if (started === false) {
			throw new Error("callNotStarted");
		}
		return true;
	}

	// Who is online, typing or recording --------------------------------------------------------------

	// A person's name, as WhatsApp shows it (see personName). People known only by their newer id (lid)
	// are found by their phone number.
	function contactName(wid) {
		try {
			const contact = contactOf(wid);
			return personName(contact) || String(contact.id.user || contact.id);
		} catch (e) {
			return String(wid);
		}
	}

	function presenceOf(chat) {
		const pres = chat.presence;
		if (!pres) {
			return { kind: isGroupChat(chat) ? "group" : "user", state: "unknown" };
		}
		if (isGroupChat(chat)) {
			return {
				kind: "group",
				typing: (pres.typingUserIds || []).map(contactName),
				recording: (pres.recordingUserIds || []).map(contactName),
			};
		}
		const cs = pres.chatstate || {};
		const states = { available: "online", typing: "typing", recording_audio: "recording", unavailable: "offline" };
		return {
			kind: "user",
			state: pres.hasData ? states[cs.type] || "offline" : "unknown",
			lastSeen: typeof cs.t === "number" && cs.t > 0 ? cs.t : null,
		};
	}

	let watched = null;

	// Others' online state and last seen reach only someone who is online. WhatsApp Web is online while it
	// is in front; the add-on is online while its window is open.
	// Whether the user is at the WhatsApp window, as the add-on says. WhatsApp Web sends read receipts, and
	// gets others' online state, only while its stream is "available": sendPresenceAvailable no longer makes
	// it so, and in a hidden browser nobody moves the mouse, so WhatsApp counted itself away for good. Messages
	// read in the open chat then stayed unread on the phone, and Alt+T found no online state.
	let wantAvailable = false;
	let availableStream = null;

	function keepAvailable() {
		const stream = availableStream;
		if (stream && wantAvailable && !stream.available && typeof stream.markAvailable === "function") {
			stream.markAvailable();
		}
	}

	function setStreamAvailable(available) {
		let stream;
		try {
			stream = req("WAWebStreamModel").Stream;
		} catch (e) {
			return;
		}
		wantAvailable = available;
		if (availableStream !== stream) {
			availableStream = stream;
			// WhatsApp marks itself away again after a while without input; while the user is there, not.
			on(stream, "change:available", keepAvailable);
		}
		if (available) {
			keepAvailable();
		} else if (stream.available && typeof stream.markUnavailable === "function") {
			// Away: read receipts wait until the user is back, as the add-on promises.
			stream.markUnavailable();
		}
	}

	function setOnline(on) {
		const action = req("WAWebPresenceChatAction");
		setStreamAvailable(!!on);
		if (on) {
			action.sendPresenceAvailable();
			// Back in front: ask again for the open chat's state, which was not sent while offline.
			if (watched) {
				try {
					const chat = getChat(watched.chatId);
					const bridge = req("WAWebContactPresenceBridge");
					if (isGroupChat(chat)) {
						bridge.subscribeGroupPresence(chat.id);
					} else {
						bridge.subscribeUserPresence(chat.id);
					}
				} catch (e) {}
			}
		} else {
			action.sendPresenceUnavailable();
		}
		return true;
	}

	async function presence(chatId) {
		const chat = getChat(chatId);
		if (chat.presence && !chat.presence.isSubscribed) {
			try {
				setOnline(true);
				const bridge = req("WAWebContactPresenceBridge");
				if (isGroupChat(chat)) {
					bridge.subscribeGroupPresence(chat.id);
				} else {
					await bridge.subscribeUserPresence(chat.id);
				}
				// The answer comes a moment later; the watcher below reports it when it does.
			} catch (e) {
				// Without a subscription WhatsApp may still know something.
			}
		}
		return presenceOf(chat);
	}

	// Watches one chat's presence while it is open in the add-on, and reports changes.
	let watchGeneration = 0;
	async function watchPresence(chatId) {
		const generation = ++watchGeneration;
		if (watched) {
			clearInterval(watched.timer);
			watched = null;
		}
		if (!chatId) {
			return null;
		}
		const first = await presence(chatId);
		if (generation !== watchGeneration) {
			// Another chat was opened meanwhile; that watch is the one kept.
			return first;
		}
		const state = { chatId: chatId, last: JSON.stringify(first) };
		state.timer = setInterval(() => {
			let now;
			try {
				now = presenceOf(getChat(chatId));
			} catch (e) {
				return;
			}
			const text = JSON.stringify(now);
			if (text !== state.last) {
				state.last = text;
				emit({ type: "presence", chatId: chatId, presence: now });
			}
		}, 400);
		watched = state;
		return first;
	}

	// WhatsApp's own notifications ----------------------------------------------------------------------

	// While the add-on reads new messages out, WhatsApp's banner and sound for them are held back.
	// Calls and reactions still notify as usual. If the add-on stops checking in, they come back.
	const HEARTBEAT_LIMIT_MS = 60000;
	let quiet = null;
	let lastHeartbeat = 0;

	function quietNotifications(on) {
		if (on && !quiet) {
			const proto = req("WAWebMsgNotification").WAMsgNotification.prototype;
			quiet = {
				proto: proto,
				shouldShowBanner: proto.shouldShowBanner,
				shouldPlaySound: proto.shouldPlaySound,
			};
			proto.shouldShowBanner = function () {
				return lastHeartbeat && Date.now() - lastHeartbeat < HEARTBEAT_LIMIT_MS
					? false
					: quiet.shouldShowBanner.apply(this, arguments);
			};
			proto.shouldPlaySound = function () {
				return lastHeartbeat && Date.now() - lastHeartbeat < HEARTBEAT_LIMIT_MS
					? false
					: quiet.shouldPlaySound.apply(this, arguments);
			};
			lastHeartbeat = Date.now();
		} else if (!on && quiet) {
			quiet.proto.shouldShowBanner = quiet.shouldShowBanner;
			quiet.proto.shouldPlaySound = quiet.shouldPlaySound;
			quiet = null;
		}
		return !!quiet;
	}

	function heartbeat() {
		lastHeartbeat = Date.now();
		return !!quiet;
	}

	// Events ---------------------------------------------------------------------------------------------

	const handlers = [];
	let callTimer = null;
	let chatsTimer = null;
	let statusExpiryTimer = null;
	let statusExpiry = Infinity;

	function chatsChanged() {
		if (chatsTimer) {
			return;
		}
		chatsTimer = setTimeout(() => {
			chatsTimer = null;
			emit({ type: "chatsChanged" });
		}, 700);
	}

	function scheduleStatusExpiry(expiresAt) {
		if (!hooked || statusExpiry === expiresAt) {
			return;
		}
		clearTimeout(statusExpiryTimer);
		statusExpiry = expiresAt;
		statusExpiryTimer = Number.isFinite(expiresAt)
			? setTimeout(() => {
				statusExpiry = Infinity;
				statusExpiryTimer = null;
				chatsChanged();
			}, Math.max(0, expiresAt * 1000 - Date.now()))
			: null;
	}

	function on(collection, event, handler) {
		collection.on(event, handler);
		handlers.push([collection, event, handler]);
	}

	// Checks, for the user's "Check what works" in Settings, that the WhatsApp modules and functions the
	// bridge uses are still there. It only looks: it calls nothing but the loading of WhatsApp's own code.
	// bundles: the code bundles the bridge loads before some features, loaded first so their modules exist.
	// refs: [feature, module, [member, ...]], as the add-on reads them from this file.
	const SOMETIMES_THERE = new Set(["activeCall", "pendingCallLink", "pendingOutgoingCall"]);

	async function checkFeatures(bundles, refs) {
		for (const name of bundles) {
			if (name.endsWith("Loadable")) {
				// A flow the bridge loads with requireBundle() before using its modules, such as Forward's.
				try {
					await req(name).requireBundle();
				} catch (e) {
					// Reported below, by the modules it should have brought.
				}
			} else {
				await loadBundle(name);
			}
		}
		let map = {};
		try {
			map = req("__debug").modulesMap || {};
		} catch (e) {}
		const results = [];
		for (const [feature, module, members] of refs) {
			let m = null;
			try {
				m = req(module);
			} catch (e) {}
			if (m == null) {
				results.push([feature, module, "", module in map ? "notLoaded" : "notFound"]);
				continue;
			}
			for (const chain of members) {
				let v = m;
				let broken = "";
				for (const part of chain.split(".")) {
					if (SOMETIMES_THERE.has(part)) {
						// Only there while it is so, such as a call while one goes on: not a sign of a change.
						break;
					}
					if (v == null || !(part in Object(v))) {
						broken = part;
						break;
					}
					try {
						v = v[part];
					} catch (e) {
						break;
					}
				}
				results.push([feature, module + "." + chain, broken, broken ? "missing" : "ok"]);
			}
			if (!members.length) {
				results.push([feature, module, "", "ok"]);
			}
		}
		let version = "";
		try {
			const B = req("WAWebBuildConstants");
			version = String(B.VERSION_STR || B.VERSION_BASE || "");
		} catch (e) {}
		if (!version) {
			try {
				version = String(window.Debug.VERSION || "");
			} catch (e) {}
		}
		return { version: version, results: results };
	}

	// What hook() could not set up because WhatsApp changed it, for the add-on to report once.
	let missingFeatures = [];

	function optional(feature, attach) {
		try {
			attach();
		} catch (e) {
			missingFeatures.push(feature + ": " + String((e && e.message) || e).slice(0, 120));
		}
	}

	// New messages are the add-on's reason to be, so without them nothing is hooked and install() fails.
	// Everything else is optional: one WhatsApp module renamed in an update turns off only its feature,
	// instead of leaving half the handlers registered and the rest registered again on the next try.
	function hook() {
		const C = collections();
		missingFeatures = [];
		try {
			hookMessages(C);
		} catch (e) {
			unhook();
			throw e;
		}
		optional("edits", () => hookEdits(C));
		optional("receipts", () => hookReceipts(C));
		optional("reactions", () => hookReactions(C));
		optional("microphone", hookMicrophone);
		optional("calls", hookCalls);
		optional("connection", hookConnection);
		optional("chatList", () => hookChatList(C));
	}

	// WhatsApp may add a notice of what the user just changed without calling it new. The window leaves out one it
	// already shows.
	const NEW_NOTICE_SECONDS = 60;

	function hookMessages(C) {
		on(C.Msg, "add", (m) => {
			if (m.type === "revoked") {
				// Deleted for everyone, by the user or by its sender: a new model in the old one's place.
				emitRevoked(m);
				return;
			}
			const isNotice = isGroupNotice(m) || isGroupDeparture(m) || isScheduleNotice(m);
			if (!m.isNewMsg && !(isNotice && Date.now() / 1000 - messageTime(m) < NEW_NOTICE_SECONDS)) {
				return;
			}
			const chat = m.id && m.id.remote && C.Chat.get(m.id.remote);
			if (!chat || !isListedChat(chat) || !isVisibleMessage(m, chat)) {
				return;
			}
			if (isAiAnswer(m) && !isAiWriting(m)) {
				aiAnswersSaid.add(msgId(m));
			}
			emitMessage(m, chat);
		});
		// One the user scheduled was among the messages already, and shows once its time has come.
		on(C.Msg, "change:viewMode", (m) => {
			const chat = m.isScheduledMsg && m.id && m.id.remote && C.Chat.get(m.id.remote);
			if (chat && isListedChat(chat) && isVisibleMessage(m, chat)) {
				emitMessage(m, chat);
			}
		});
	}

	function emitMessage(m, chat) {
		if (isShut(chat)) {
			// Neither who wrote nor what, as in WhatsApp's own notification.
			emit({
				type: "message",
				message: { id: msgId(m), type: "chat", t: messageTime(m), fromMe: !!m.id.fromMe, byMe: !isRegularMessage(m) },
				chat: { id: chat.id._serialized, title: "", isGroup: isGroupChat(chat), muted: isMutedChat(chat), locked: true },
			});
			return;
		}
		const info = messageInfo(m);
		if (describingIn && describingIn === (chat.id._serialized || chat.id.toString())) {
			// Meta AI describing a photo for Alt+P: the description is read out by itself.
			info.describing = true;
		}
		emit({
			type: "message",
			message: info,
			chat: {
				id: chat.id._serialized,
				title: chatTitle(chat),
				isGroup: isGroupChat(chat),
				muted: isMutedChat(chat),
				// Archived chats stay quiet, as in WhatsApp, where they stay archived when a message comes.
				archived: !!chat.archive,
			},
		});
	}

	// Meta AI's answers already said once finished, so later changes to them are not said again.
	const aiAnswersSaid = new Set();

	function hookEdits(C) {
		// A message edited after it was sent, by its sender: on this computer, the phone, or someone else's.
		const edited = (m) => {
			if (!m.id || !m.id.remote) {
				return;
			}
			if (isAiAnswer(m)) {
				// Meta AI writing its answer: the line follows it, and the answer is said once, finished.
				emit({ type: "edited", chatId: m.id.remote._serialized, message: messageInfo(m) });
				const id = msgId(m);
				if (!isAiWriting(m) && m.isNewMsg && !aiAnswersSaid.has(id)) {
					aiAnswersSaid.add(id);
					const chat = C.Chat.get(m.id.remote);
					if (chat) {
						emitMessage(m, chat);
					}
				}
				return;
			}
			if (m.latestEditMsgKey) {
				emit({ type: "edited", chatId: m.id.remote._serialized, message: messageInfo(m) });
			}
		};
		on(C.Msg, "change:latestEditMsgKey", edited);
		on(C.Msg, "change:body", edited);
		on(C.Msg, "change:botEditType", edited);
		on(C.Msg, "change:richResponse", edited);
		// Deleted for everyone, by the user or by its sender: the message stays, as "This message was
		// deleted", so its line must change at once rather than when the chat is opened again.
		// The revoked model is added as a plain message first, then its type changes.
		on(C.Msg, "change:type", emitRevoked);
	}

	function hookReceipts(C) {
		on(C.Msg, "change:ack", (m) => {
			if (m.id.fromMe) {
				emit({ type: "ack", messageId: msgId(m), chatId: m.id.remote._serialized, ack: m.ack });
			}
		});
	}

	function hookReactions(C) {
		const reactionsChanged = (model) => {
			try {
				const messageId = String(model.id);
				emit({ type: "reactions", messageId: messageId, reactions: reactionSummary(model) });
			} catch (e) {
				// A reaction WhatsApp keeps in another shape is left out.
			}
		};
		if (!C.Reactions) {
			throw new Error("WAWebCollections.Reactions is missing");
		}
		on(C.Reactions, "add", reactionsChanged);
		on(C.Reactions, "change", reactionsChanged);
	}

	// What WhatsApp's call tells when something the add-on reports about it changes. How loud people are is left
	// out: that comes many times a second.
	const CALL_CHANGES = [
		"change:state",
		"change:selfMicMuted",
		"change:isVideo",
		"change:isGroup",
		"change:groupJid",
		"change:peerJid",
		"change:groupCallParticipantStates",
		"change:groupCallParticipantsConnected",
		"change:reactionStates",
		"change:raisedHandStates",
	];
	// Several changes come together, as when someone joins: they are reported once.
	const CALL_CHANGE_MS = 40;
	// For what WhatsApp does not tell, such as someone else's microphone, and should it rename its events.
	const CALL_CHECK_MS = 1000;
	let followedCall = null;
	let callSoonTimer = null;
	let lastCall = "null";

	function reportCall() {
		let now;
		try {
			now = callState();
		} catch (e) {
			return;
		}
		setPageDrawn(!now || now.ended);
		const text = JSON.stringify(now);
		if (text !== lastCall) {
			lastCall = text;
			emit({ type: "call", call: now });
		}
	}

	function callChanged() {
		if (callSoonTimer === null) {
			callSoonTimer = setTimeout(() => {
				callSoonTimer = null;
				checkCall();
			}, CALL_CHANGE_MS);
		}
	}

	function followCall(call) {
		if (followedCall === call) {
			return;
		}
		for (const event of CALL_CHANGES) {
			try {
				if (followedCall && followedCall.off) {
					followedCall.off(event, callChanged);
				}
				if (call && call.on) {
					call.on(event, callChanged);
				}
			} catch (e) {
				// The check each second still sees it.
			}
		}
		if (call && !followedCall && callAudio.speaker && appliedSpeaker !== callAudio.speaker) {
			// The chosen speaker was not plugged in when it was asked for; it may be now.
			setCallAudio(callAudio).catch(() => {});
		}
		followedCall = call;
	}

	function checkCall() {
		let call = null;
		try {
			call = req("WAWebCallCollection").activeCall || null;
		} catch (e) {
			// Not loaded yet.
		}
		followCall(call);
		// With no call, nor one just over to report, looking for one is all there is to do.
		if (call || lastCall !== "null") {
			reportCall();
		}
	}

	function hookCalls() {
		// Calls: report every change of the call's state, from ringing to ended.
		lastCall = "null";
		callTimer = setInterval(checkCall, CALL_CHECK_MS);
		try {
			on(req("WAWebCallCollection"), "change:activeCall", callChanged);
		} catch (e) {
			// The check each second still finds the call.
		}
	}

	function hookConnection() {
		const connectionChanged = () => emit({ type: "connection", state: connectionState() });
		const stream = req("WAWebStreamModel").Stream;
		on(stream, "change:info", connectionChanged);
		on(stream, "change:mode", connectionChanged);
	}

	function hookChatList(C) {
		on(C.Chat, "change:unreadCount", chatsChanged);
		on(C.Chat, "change:t", chatsChanged);
		// Also when the user locks one on the phone.
		on(C.Chat, "change:isLocked", chatsChanged);
		on(C.Chat, "add", chatsChanged);
		on(C.Chat, "remove", chatsChanged);
		if (C.Status?.on) {
			for (const event of ["add", "remove", "change:t", "change:msgsLength", "change:unreadCount", "change:readKeys"]) {
				on(C.Status, event, chatsChanged);
			}
		}
	}

	function unhook() {
		for (const [collection, event, handler] of handlers.splice(0)) {
			try {
				collection.off(event, handler);
			} catch (e) {
				// Already gone.
			}
		}
		stopAudio();
		// A microphone left open would go on recording with nobody to stop it.
		cancelRecording();
		unwatchSending();
		watchingUploads = false;
		forgetStatuses();
		quietNotifications(false);
		setLowData(false);
		unhookMicrophone();
		watchSpeakers(null);
		forgetClosedCallAudio();
		if (callTimer) {
			clearInterval(callTimer);
			callTimer = null;
		}
		clearTimeout(callSoonTimer);
		callSoonTimer = null;
		followCall(null);
		if (chatsTimer) {
			clearTimeout(chatsTimer);
			chatsTimer = null;
		}
		clearTimeout(statusExpiryTimer);
		statusExpiryTimer = null;
		statusExpiry = Infinity;
		if (watched) {
			clearInterval(watched.timer);
			watched = null;
		}
		// Its listener went with the handlers above.
		availableStream = null;
		wantAvailable = false;
	}

	let hooked = false;

	window.__waAccess = {
		version: VERSION,
		ready: ready,
		isHooked: () => hooked,
		missingFeatures: () => missingFeatures.slice(),
		install: () => {
			if (!hooked && ready()) {
				hook();
				hooked = true;
			}
			return hooked;
		},
		// Called when a newer copy replaces this one, which the add-on talks to instead.
		unhook: () => {
			unhook();
			hooked = false;
			// A recording this copy started could never be stopped: close the microphone.
			cancelRecording().catch(() => {});
		},
		authState: authState,
		requestLinkCode: requestLinkCode,
		logout: logout,
		keepStorage: keepStorage,
		storageState: storageState,
		chats: chats,
		messages: messages,
		loadEarlier: loadEarlier,
		sendText: sendText,
		markSeen: markSeen,
		microphones: microphones,
		startRecording: startRecording,
		stopRecording: stopRecording,
		cancelRecording: cancelRecording,
		hasFailedRecording: hasFailedRecording,
		pauseRecording: pauseRecording,
		participants: participants,
		mentionChoices: mentionChoices,
		quietNotifications: quietNotifications,
		setShowNumbers: setShowNumbers,
		heartbeat: heartbeat,
		presence: presence,
		callState: callState,
		statuses: statuses,
		statusSeen: statusSeen,
		likeStatus: likeStatus,
		replyStatus: replyStatus,
		recentCalls: recentCalls,
		setCallAudio: setCallAudio,
		answerCall: answerCall,
		declineCall: declineCall,
		endCall: endCall,
		muteCall: muteCall,
		startCall: startCall,
		contactAbout: contactAbout,
		contactInfo: contactInfo,
		groupMemberInfo: groupMemberInfo,
		pollInfo: pollInfo,
		vote: vote,
		openInWhatsApp: openInWhatsApp,
		closeInWhatsApp: closeInWhatsApp,
		setLowData: setLowData,
		releaseCaches: releaseCaches,
		watchPresence: watchPresence,
		isRecording: () => !!recording,
		sendRecording: sendRecording,
		suggestedFileName: suggestedFileName,
		downloadStart: downloadStart,
		downloadChunk: downloadChunk,
		downloadEnd: downloadEnd,
		uploadStart: uploadStart,
		uploadChunk: uploadChunk,
		uploadCancel: uploadCancel,
		sendFile: sendFile,
		transferProgress: transferProgress,
		playRecording: playRecording,
		audioDevices: audioDevices,
		emojiSuggestions: emojiSuggestions,
		playMessage: playMessage,
		startStatus: startStatus,
		statusStarted: statusStarted,
		prepareStatus: prepareStatus,
		forgetStatuses: forgetStatuses,
		messageActions: messageActions,
		setTyping: setTyping,
		forward: forward,
		messageReceipts: messageReceipts,
		chatWithNumber: chatWithNumber,
		chatWithGroupMember: chatWithGroupMember,
		chatWithContact: chatWithContact,
		saveContact: saveContact,
		linkInfo: linkInfo,
		describePhoto: describePhoto,
		togglePause: togglePause,
		audioPosition: audioPosition,
		seekAudio: seekAudio,
		replies: replies,
		sendReply: sendReply,
		joinGroupLink: joinGroupLink,
		markAllRead: markAllRead,
		searchMessages: searchMessages,
		allMessages: allMessages,
		messagesUntil: messagesUntil,
		reactions: reactions,
		react: react,
		star: star,
		editText: editText,
		deleteMessage: deleteMessage,
		chatAction: chatAction,
		messagesActions: messagesActions,
		deleteMessages: deleteMessages,
		starMessages: starMessages,
		chatsAction: chatsAction,
		starredMessages: starredMessages,
		channels: channels,
		searchChannels: searchChannels,
		followChannel: followChannel,
		communities: communities,
		joinCommunityGroup: joinCommunityGroup,
		chatAbilities: chatAbilities,
		groupAbilities: groupAbilities,
		chatState: chatState,
		contactChoices: contactChoices,
		createGroup: createGroup,
		changeParticipants: changeParticipants,
		joinRequests: joinRequests,
		answerJoinRequests: answerJoinRequests,
		setGroupInfo: setGroupInfo,
		setGroupSetting: setGroupSetting,
		inviteLink: inviteLink,
		exitGroup: exitGroup,
		deleteChat: deleteChat,
		clearChat: clearChat,
		setBlocked: setBlocked,
		reportChat: reportChat,
		setDisappearing: setDisappearing,
		setFavorite: setFavorite,
		sendPoll: sendPoll,
		pinMessage: pinMessage,
		pinnedMessages: pinnedMessages,
		replyPrivately: replyPrivately,
		reactionDetails: reactionDetails,
		sendContacts: sendContacts,
		stickers: stickers,
		sendSticker: sendSticker,
		searchAll: searchAll,
		chatMedia: chatMedia,
		unreadMentions: unreadMentions,
		eventInfo: eventInfo,
		respondToEvent: respondToEvent,
		createEvent: createEvent,
		pollAbilities: pollAbilities,
		hasLockCode: hasLockCode,
		unlockChats: unlockChats,
		lockChats: lockChats,
		setChatLocked: setChatLocked,
		chatPrivacy: chatPrivacy,
		setChatPrivacy: setChatPrivacy,
		setMyTag: setMyTag,
		findGifs: findGifs,
		sendGif: sendGif,
		scheduleState: scheduleState,
		scheduleText: scheduleText,
		scheduledMessages: scheduledMessages,
		cancelScheduled: cancelScheduled,
		postTextStatus: postTextStatus,
		myStatuses: myStatuses,
		deleteMyStatus: deleteMyStatus,
		profile: profile,
		setProfile: setProfile,
		setProfilePhoto: setProfilePhoto,
		privacy: privacy,
		setPrivacy: setPrivacy,
		blockedContacts: blockedContacts,
		unblock: unblock,
		startGroupCall: startGroupCall,
		ongoingGroupCall: ongoingGroupCall,
		joinGroupCall: joinGroupCall,
		joinCallLink: joinCallLink,
		checkFeatures: checkFeatures,
		connectionState: connectionState,
		setOnline: setOnline,
		raiseHand: raiseHand,
		callReaction: callReaction,
		askToMute: askToMute,
		speakers: speakers,
		stopAudio: stopAudio,
		setPlaybackRate: setPlaybackRate,
		setPlaybackVolume: setPlaybackVolume,
		setCallVolume: setCallVolume,
	};
})();
