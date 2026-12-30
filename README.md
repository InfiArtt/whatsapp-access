# WhatsApp Access

WhatsApp Access brings your WhatsApp into a simple window made for the NVDA screen reader: chats,
voice notes, status, calls, channels, communities and settings, all with the keyboard and with
clear speech and small sounds. WhatsApp Web runs hidden in the background, so you never have to
find your way around its web page.

It is a different way to see and use your own WhatsApp, not a bot. It sends only what you write,
record or choose, when you choose to send it. It never answers or sends anything on its own.

## What you need

- Windows 10 or 11, and NVDA 2025.1 or later. Both work: NVDA 2025 is 32-bit, and NVDA is 64-bit from 2026.1 on.
- One of these browsers installed, version 120 or newer: Brave, Google Chrome, Chromium, Vivaldi,
  Opera or Microsoft Edge. You don't have to use it yourself; the add-on only borrows it.
- WhatsApp on your phone, to link this computer once, as for WhatsApp Web.

## Installing

1. Go to the [Releases page](https://github.com/InfiArtt/whatsapp-access/releases/latest) and
   download the file that ends in `.nvda-addon`.
2. Open the file, for example by pressing Enter on it in File Explorer. NVDA asks whether to install
   the add-on: choose Yes.
3. Restart NVDA when it asks.

New versions come the same way, by themselves: see [Updates](#updates).

## Interface language

From the NVDA menu, choose **Preferences > Settings > WhatsApp Access**. Choose **Language / Dil**
at the top of the panel, save your settings, then restart NVDA. The add-on can follow the NVDA language
or use English, Turkish or Indonesian. This setting applies to the add-on's interface and announcements.

## The first time

Press **NVDA+Shift+W**. The add-on asks how to reach WhatsApp:

- **A hidden browser of the add-on's own** (recommended). WhatsApp Web runs with no window, in its
  own profile, so your own browser and its tabs are never touched. It can start with NVDA, so new
  messages and calls reach you at any time. It uses about 1 GB of memory, as much as WhatsApp Web in a browser tab.
- **WhatsApp Web in your own browser**, if you already keep it open there. See
  [Using your own browser](#using-your-own-browser).

Then link it to your phone, once:

1. Type your phone number with its country code, such as +62 812 3456 7890, and press Enter.
2. The add-on reads out an 8-character code letter by letter, and shows it with a Copy button.
3. On your phone, open WhatsApp, then Settings, Linked devices, Link a device, and choose
   **Link with phone number instead**. Type the code. Your phone may also show a notification asking
   for it.
4. When your phone accepts it, the add-on says "Linked" and opens your chats.

The link stays. Closing the window, restarting NVDA or restarting Windows doesn't log you out. You
link again only if you unlink this computer, remove it on your phone, or don't use WhatsApp on your
phone for about 14 days, as for every linked device.

## The keys you need most

| Key | Where | What it does |
|---|---|---|
| NVDA+Shift+W | Anywhere | Open the WhatsApp window. |
| Enter | Chat list | Open the chat. |
| Alt+E | In a chat | Go to **Type a message**; Enter sends. |
| Alt+1 | Anywhere in the window | The open chat's messages. |
| Alt+2 | Anywhere in the window | The open chat's first unread message. |
| Alt+3 | Anywhere in the window | The chat list; the open chat stays open. |
| Alt+4 | Anywhere in the window | The open chat's pinned message. |
| Ctrl+R | In a chat | Record a voice note; Ctrl+Shift+R sends it. |
| Applications | On a message or chat | Its menu: reply, react, forward, delete and more. |
| Alt+T | In a chat | Hear whether the person is online or when they were last seen. |
| Ctrl+Tab | In a chat | The next chat in the list; Ctrl+Shift+Tab the previous one. |
| Up arrow | Empty message box | Edit your last message, as in WhatsApp: Enter saves, Escape cancels. |
| Ctrl+1 to Ctrl+8 | Window | Chats, Status, Calls, Archived, Starred, Channels, Communities, Settings. |
| NVDA+Alt+A | Anywhere | Answer a call, or go back to the call window. |
| NVDA+Alt+H | Anywhere | Decline a call, or end it. |
| NVDA+Alt+M | Anywhere | Microphone off or on during a call. |
| NVDA+Ctrl+Tab | Window | Go to Telegram Access's window, and back. Elsewhere the key does what it always does. |
| NVDA+Alt+Backspace | Anywhere | Close WhatsApp fully, after saying what that means: no messages or calls until you open it again. |
| Escape | Window | Close the open chat, or close the window. WhatsApp keeps running. |
| Ctrl+W | Window | Close the open chat. The chat list stays beside it. |
| Ctrl+/ | Window | Every keyboard shortcut, by section. |

With Telegram Access installed too, NVDA+Alt+A, H and M work on whichever add-on has the call.

The five keys that work anywhere (NVDA+Shift+W, NVDA+Alt+A, NVDA+Alt+H, NVDA+Alt+M and
NVDA+Alt+Backspace) can be changed in NVDA's Input Gestures dialog, category WhatsApp Access. The keys inside the WhatsApp window can't be changed.

## The window

The window has sections, like WhatsApp's sidebar: **Chats** (Ctrl+1), **Status** (Ctrl+2),
**Calls** (Ctrl+3), **Archived** (Ctrl+4), **Starred** (Ctrl+5), **Channels** (Ctrl+6),
**Communities** (Ctrl+7) and **Settings** (Ctrl+8). Ctrl+Tab and Ctrl+Shift+Tab move to the next and
previous one; in a chat they move to the next and previous chat instead. They are not tabs: press Tab past a section's controls to reach the **Sections** list,
which says which one is current; choose another with the arrows and press Enter.

As in WhatsApp on a computer, an open chat sits beside the chat list, which stays. Tab goes through the
chat, from its name and buttons to the messages, the message box and the voice note button, then on
to the chat list. **Escape** or **Ctrl+W** closes the chat. While a chat is open, the window's title is
its name, such as "Budi - WhatsApp".

While the window is in front, you are online for your contacts, as with WhatsApp Web. When you switch
to another program or close the window, you are offline again; WhatsApp keeps running in the
background for new messages and calls.

### Chats

- Type in **Search chats** (Alt+S) to find a chat by name. Alt+Shift+1 to Alt+Shift+4 show all
  chats, unread chats, groups or favorites.
- Each chat in the list (Alt+C) says its name, how many messages you have not read, whether it is
  pinned or muted, whether its messages disappear, whether a group call is going on, and the last
  message. A message you started writing is kept as a draft, and the list says so.
- **Enter** opens a chat. **Alt+U** selects the next chat with unread messages.
- The Applications key opens the chat's menu: notifications for this chat, archive, mute, pin, mark
  as read or unread. **Delete** deletes the chat after asking.
- **Ctrl+N** starts a chat: type a contact's name, or any phone number with its country code. A
  number that is no contact's is listed first as "not in contacts", to message them without saving
  them, as in WhatsApp. **Ctrl+Shift+N** makes a new group. **Ctrl+Shift+F** searches the messages of
  every chat.
- **New contact**, in the menu of the **New** button (Alt+N) and in the New chat dialog, saves someone
  with WhatsApp as a contact: first and last name and phone number, and on your phone too unless you
  uncheck it. Their chat opens after.
- The **Options** button under the chat list (Alt+O) has **Open a WhatsApp link**, for a group's
  invite link, a channel or a wa.me link (one you copied is filled in), and **Mark all as read**.

### A chat

- At the top is the chat's name, with what WhatsApp shows under it: online, last seen, or
  disappearing messages. When someone starts typing or recording, NVDA says so; in groups it says
  who. Press the name for the contact's or group's info.
- **Contact info** also has buttons to message, call, and save someone as a contact or change their name.
  **More options** there copies their name, number or username, lists media, mutes, blocks and more, and Enter on
  a group in common opens it. It is also in the menu of a chat in the chat list.
- Beside the name are **Voice call** (Ctrl+Shift+C) and **More options**. From the messages,
  Shift+Tab reaches More options, then Voice call, then the name.
- The **Messages** list (Alt+M) starts where you stopped reading, at the first unread message, or at
  the newest one. Every message says who sent it ("You" for yours), what it says or holds, what it
  answers, its reactions, its time and, for yours, whether it was delivered and read. Up Arrow on the
  first message loads older ones. Opening a chat marks it as read.
- **Search in chat** (Ctrl+F, or Shift+Tab from the messages) finds messages as you type, in what
  they say, their captions and their files' names. **Show** beside it keeps only photos, videos, voice
  messages and audio, documents, links or polls, older ones included. What is found is listed below
  it, newest first: Enter goes to that message in the chat. Enter in the search box looks for the text
  in older messages too. Escape ends the search.
- What happens in a group is in its messages too, such as "Anas added Qisti" or "Budi joined the group". In the open
  group it is also read out; the settings can turn that off, or on for every group. Photos and videos that can be
  viewed once say to open them on your phone, since WhatsApp Web cannot.

**More options** holds what WhatsApp's chat menu and chat info hold:

- contact or group info, search in chat (Ctrl+F), select messages;
- pinned messages, scheduled messages, media, links and documents, and in groups unread mentions (Ctrl+Shift+M);
- in a group, start a group voice call or join the one going on;
- notifications for this chat, archive, mute, pin, mark as read or unread, favorites (when your
  account has them), and disappearing messages (off, 24 hours, 7 days, 90 days);
- in a group, **Manage group**, also a button in the group's info: its name, description and photo, for
  every member unless the admins keep that to themselves; and for admins who may send or edit, approving
  new members, the requests to join, the invite link (copy or reset), adding members, and each member's
  menu to make them an admin or remove them;
- in **Join requests** there, Space checks people, and **Approve** or **Decline** answers for all that are
  checked. A new request is read out as a message is, and Enter on it in the chat opens the same list;
- **Lock chat**: it leaves the chat list, and only your secret code opens it, from **Locked chats** in Settings. Leaving
  the chat locks it again. You make the code in WhatsApp on your phone. A new message in a locked chat is read out
  without its name;
- **Advanced chat privacy**, which keeps people from exporting the chat: whether it is on, and where WhatsApp allows it
  on a computer, turning it on or off;
- block or unblock, report, clear chat, exit group or delete chat, each asked before it is done.

A group's info also says the **tag** each member gave themselves, such as their job, and **My member tag** changes yours.

### Writing and sending

- Write in **Type a message** (Alt+E) and press **Enter** to send. Type @ in a group to mention
  someone: Up and Down Arrow choose, Enter picks. **@all**, first in that list, mentions everyone in the
  group at once; in larger groups WhatsApp keeps it for the admins. Type : and part of an emoji's English name, such as
  :grin or :fire, for emoji: Left and Right Arrow choose, Enter picks.
- **Shift+Enter** starts a new line. **Ctrl+B**, **Ctrl+I** and **Ctrl+Shift+X** make the selected text
  bold, italic or struck through, as in WhatsApp; pressed again, they take it off. Messages are read
  without the formatting marks; Alt+C shows them as written.
- To answer one message, select it and press **Alt+R**, then write or record a voice note; Escape cancels
  the reply.
- **Attach** (Alt+A) opens WhatsApp's attach menu: **Document**, **Photos and videos**, **Audio**,
  **Contact**, **Poll**, in a group **Event**, **Sticker**, **GIF**, and **Schedule message**. Files chosen with Document go as
  documents, even photos; with the others they go as photos, videos or audio. You can also copy files
  in File Explorer, or take a picture with Print Screen, and press **Ctrl+V** in the message box; a picture goes
  as a photo.
- The files you choose or paste are shown before they are sent, as in WhatsApp: a list with each file's
  name, kind, size, and its length, picture size or number of pages, and a box for the **caption** of the
  one selected. What you had already typed in the message box is the first caption. **Enter** sends,
  Shift+Enter starts a new line, and **Ctrl+Tab** goes to the next file. In the list, Enter opens the file to
  check it and Delete removes it. **Send as a document** keeps a photo's or video's full quality, **Add
  files** or Ctrl+V adds more, and **Discard** (Escape) sends nothing: it asks first if you wrote a caption
  or chose several files. When sending fails, Enter in the message box shows the files not sent again.
- **Schedule message**, in the Attach menu, sends later: what you typed, or one photo or video with it as the
  caption, on the date and at the time you choose, from 10 minutes to 14 days ahead. WhatsApp sends it, so this
  computer may be off. **Scheduled messages**, in the chat's More options, lists those waiting; **Delete** cancels
  one. WhatsApp turns this on for one account after another, and the add-on says when yours does not have it yet.
- **GIF**, in the Attach menu, opens with popular GIFs. Type a word and press Enter to find others, choose one by its
  description, and press **Send**. The words go to GIPHY or Klipy, the services WhatsApp itself uses for this.
- **Poll** also offers an end date and hiding who voted, where WhatsApp allows these.
- While you write, the other person sees "typing…", as in WhatsApp.
- **Translating**, only when you ask: **Ctrl+T** on a message reads it in your language (press it twice
  to show the translation to read line by line). **Ctrl+T** in the message box puts what you wrote
  into the language you chose, such as English, to check before you press Enter; Ctrl+T again gives
  back your own words. Choose both languages in the add-on's settings. Translation uses Google
  Translate and needs the internet.

### Voice notes

| Key | What it does |
|---|---|
| Ctrl+R | Start recording. While recording: stop and play it back. Afterwards: play it again. |
| Ctrl+Shift+R | Send it, stopping the recording first if needed. |
| Ctrl+Shift+D | Pause or resume recording. |
| Ctrl+D | Throw it away. |

Voice notes are recorded from your microphone's own sound, without the browser's echo
cancellation, noise suppression and automatic volume, and at 128 kilobits per second, much clearer
than WhatsApp's own recorder. You can change all of this in the add-on's settings. They are in mono:
stereo can be turned on there for a microphone with two channels, but WhatsApp on the iPhone does not
play stereo voice notes.

### Keys on a message

| Key | What it does |
|---|---|
| Enter | Play a voice message or a video's sound (Enter again pauses, and again goes on; Escape stops); open a photo or document; vote in a poll; an event's details. On a text message, show its whole text in a read-only box, to read by character, word or line, with buttons to **Reply** and **Copy all**; Escape closes it. On a link to a video, such as on YouTube or TikTok, the video's sound plays here, as WhatsApp plays these in a chat: Enter again pauses and goes on, Left and Right go back and on 5 seconds, Escape stops. Enter on another video plays that one instead. On a message with several video links, Enter asks which to play. While anything plays, a player comes after the message box's buttons (Tab from **Record voice note**): **Pause or play**, **Back 10 seconds**, **Forward 10 seconds**, **Stop** and **Volume**, the voice notes volume of the settings. Voice messages right after each other play one after another, and the cursor follows. On a voice message, Tab reaches its position slider: Left and Right go back and on 5 seconds, Page Up and Page Down 30. Tab again reaches the **Speed** button. Shift+Tab from the message box goes straight to the messages. |
| Ctrl+S | Voice messages at 1x, 1.5x, 2x or 2.5x, as the **Speed** button beside the slider does. |
| Alt+C | The same box for any message with text, such as a photo's caption or a message with a link to a video. |
| Ctrl+C | Copy the message's text. |
| Alt+Y | React with an emoji. |
| Alt+R | Reply to it. |
| Alt+F | Forward it to one or more chats, and so does **Forward** in its menu (the Applications key). Your messages and others' alike, whatever WhatsApp lets be forwarded: not calls, notices or deleted messages. |
| Alt+D | Save its file to a folder you choose. A file that takes a while says how far it is at 25, 50 and 75 percent, and so does one you send; **Ctrl+J** anywhere in the window says it at once. |
| Alt+L | Open a link in it, in your usual browser. On a message with links, Tab from the messages also reaches a button for each. WhatsApp links open here: a group's invite link asks whether to join, a channel's whether to follow, and a wa.me link opens that chat. |
| Alt+I | For your own message: who received, read and played it, and when. |
| Alt+P | Meta AI describes the photo, and the description is read out. The photo is sent to your chat with Meta AI with a question, as you could in WhatsApp, and stays there with the answer. The question is in the add-on's settings, where you can write your own. |
| Delete | Delete it, for you or for everyone. |
| Applications | Its menu: also star, edit, pin for 24 hours, 7 days or 30 days, reply privately in a group, see who reacted, answer an event, and **People mentioned** in a group: each one's private chat, profile and name to copy. |

### Selecting several messages or chats

As in WhatsApp's Select mode, in the chat lists and in a chat's messages:

- **Shift+Down** and **Shift+Up** select as you move; **Space** selects or unselects one;
  **Ctrl+A** selects all. A soft tick plays when you reach a selected item. **Escape** clears it.
- With messages selected, **Ctrl+C** copies them as WhatsApp does (`[10:15, 8/11/2026] Name: text`),
  **Alt+F** forwards them, **Delete** deletes them, and the Applications key can also star them.
- With chats selected, the Applications key archives, mutes, pins, marks as read or unread, or
  deletes them all. Groups you are still in are kept: exit them first.

## Status

**Status** (Ctrl+2) lists the people who posted, unseen first. Enter shows their statuses:

- Arrows go to the next and previous status, Ctrl+arrows to the next and previous person.
- Voice and video statuses play by themselves, inside the add-on. Enter stops or plays them again,
  and describes a photo.
- Alt+Y likes, Alt+R replies in their chat, Alt+D saves the photo, video or voice as a file.
- Viewing a status shows you among its viewers, as in WhatsApp.

Below the list: **Write a status** (text, with a background colour and font), **Post a photo or
video**, and **My status**, which says who saw each of your statuses and can delete one.

## Calls

When someone calls, the add-on rings until you answer or decline and says who it is, wherever you are. **NVDA+Alt+A**
answers and **NVDA+Alt+H** declines. The call window shows the call without taking your focus.

During a call:

- **NVDA+Alt+M** turns your microphone off or on from any program, with a small sound for each.
  In the call window or the WhatsApp window, Ctrl+M does the same.
- **Escape** hides the call window and the call goes on, so you can keep chatting. The WhatsApp
  window then shows a bar at the top with **Return to call** and **Mute microphone**.
- **Chat** (Ctrl+T) in the call window opens the chat with that person or group; NVDA+Alt+A goes back to the call.
- NVDA+Alt+H ends the call. If someone else mutes you, NVDA says so.

To call: **Ctrl+Shift+C** in a chat, or More options, **Start a group voice call**, in a group.
Groups with a call going on say "call in progress" in the chat list and at the top of **Calls**
(Ctrl+3), where Enter joins it. When you are invited again, joining answers the call.

In a group call, the call window also has:

- the **Participants** list, those in the call first: who is muted, who raised a hand, who has not
  joined; the Applications key on someone asks them to mute;
- **Raise hand** (Ctrl+H) and **React**, which sends an emoji to everyone;
- **Ctrl+Shift+G**, in the call window or the WhatsApp window: who is speaking now.

NVDA says who joins, who leaves, who raises a hand and who reacts, each with its own small sound.

Calls are answered with your microphone and without your camera. In the add-on's settings you choose
the microphone, the speaker and how much sound processing calls use. To switch during a call, for
example from your headset to the laptop's speaker, press **Microphone and speaker** in the call
window: the call moves over at once. Voice notes and statuses play on the same speaker.

A call in the hidden browser goes on while NVDA restarts or reloads its add-ons (NVDA+Ctrl+F3). When
NVDA is back, the add-on connects again by itself, says "Call with … still connected" and shows the
call window. If NVDA does not come back within two minutes and no call is going on, WhatsApp closes;
it also closes with Windows, and when you close it fully.

## With Telegram Access

WhatsApp Access and [Telegram Access](https://github.com/InfiArtt/telegram-access) work as one when both are installed:

- **One set of call keys.** NVDA+Alt+A answers or brings back the call, NVDA+Alt+H declines or ends it and NVDA+Alt+M turns your microphone off or on, whichever of the two the call is in. If both ever had a call, the key works on the one that got it from NVDA first.
- **NVDA+Ctrl+Tab moves between the two windows.** In the WhatsApp window it opens Telegram Access's, and in Telegram Access's it comes back here, opening the other first if it was not open yet.
- **One window at a time.** The window you leave is hidden once the other is in front, so Escape closes only the one you are in. A hidden window is not closed: NVDA+Ctrl+Tab, or its own key, brings it back as you left it. A window with one of its dialogs open stays.
- **Elsewhere nothing changes.** Outside these two windows, NVDA+Ctrl+Tab goes to NVDA and the program as before.
- Without Telegram Access, NVDA+Ctrl+Tab says it is not installed, or that it is installed but not running.

## Starred, Channels and Communities

- **Starred** (Ctrl+5) lists your starred messages from every chat. Enter opens the chat at the
  message; the Applications key copies or unstars.
- **Channels** (Ctrl+6) lists the channels you follow. Enter opens one: posts read like messages,
  Alt+Y reacts, and only a channel's admins can post. **Find channels** searches WhatsApp's
  directory; a channel's menu unfollows it.
- **Communities** (Ctrl+7) lists your communities. Enter shows a community's groups, announcements
  first. Enter opens a group you are in, or asks to join one you are not in. In the announcements,
  each announcement says how many replies it has; Alt+R lists them and lets you reply.

## Your WhatsApp settings

**Settings** (Ctrl+8) holds WhatsApp's own settings:

- **Profile**: your name, About and photo.
- **Privacy**: last seen, online, profile photo, About, who can add you to groups, read receipts,
  and silencing unknown callers.
- **Blocked contacts**: Enter unblocks one.
- **Locked chats**: asks for your secret code, then lists them.
- **Add-on settings**: opens the settings below.

## Notifications, sounds and volumes

New messages are read out with a sound, in place of WhatsApp's own notifications. In a chat's menu,
**Notifications for this chat** sets that chat's own rule: always read out (even when muted) or
never, its own sound (one of the add-on's or a WAV file of yours), and how much is said.

There are five volumes: new message sounds and the ring; the add-on's other sounds; voice notes and
videos in chats; statuses; and the other person in calls. In the WhatsApp window, the status window
or the call window, **F6** chooses which volume, **F7** lowers it and **F8** raises it by 5 percent.
The change applies at once and is kept.

## The add-on's settings

NVDA menu, Preferences, Settings, **WhatsApp Access**. The panel is short: the language, which new
messages are read out, and checking for new versions are in it, and a button opens each group of the
other settings in a dialog of its own. **OK** in that dialog keeps what you changed and **Cancel** puts it
back; NVDA's **OK** or **Apply** saves it all, as with NVDA's own settings.

- **Connection and browser**: how WhatsApp is reached (the hidden browser or your own), which browser,
  and starting with NVDA. **Unlink this computer** logs out of WhatsApp here and removes what the
  hidden browser kept, and **Close WhatsApp fully** stops it;
- **Reading out and hints**: reading out new messages instead of WhatsApp's notifications, whether to
  hear what they say, phone numbers of people who are not in your contacts, hints (which keys to press
  next), and reading out the next voice message;
- **Sounds and volumes**: the add-on's sounds; the sounds for personal chats and for groups (different
  at first, so you can tell them apart) and the ringtone: the add-on's own, one of Windows' ringtones,
  none, or a WAV file of yours. Moving through a list plays each sound, and **Play** plays the chosen
  one again or stops it. **Open the folder for your own sounds**: a WAV file you put there named as
  one of the add-on's sounds, such as sent.wav or openChatMessage.wav (a message in the chat you have
  open), plays instead of it. The folder lists the names. The five volumes are sliders: the arrows
  move by 1 percent, Page Up and Page Down by 10;
- **Microphone, speaker and voice notes**: the microphone and the speaker, the sound processing in
  calls, and voice notes: stereo, the microphone's own sound, quality;
- **Translation and Meta AI**: the languages Ctrl+T translates into, and the question Meta AI is asked
  about a photo (Alt+P).

## Updates

WhatsApp Access is published on its
[GitHub page](https://github.com/InfiArtt/whatsapp-access/releases), not in the NVDA Add-on Store.
Once a day, a little after NVDA starts, the add-on looks there for a new version. When there is one,
it shows what is new and offers **Download and install**; NVDA installs it and asks to restart.
**Not now** asks again the next day. You can also look now: add-on settings, **Check for updates
now**. The file is checked against GitHub's checksum before it is installed, and the add-on sends
nothing about you.

Sometimes WhatsApp Web changes so that older versions of the add-on stop working. The new version
is then a **required update**: at every start, even with daily checks turned off, the add-on looks
for one, and when there is one, WhatsApp closes (except during a call, which goes on) and stays
closed until it is installed. NVDA+Shift+W offers the update again. This look asks GitHub only for
the list of releases; as with any web page, GitHub sees your computer's internet address.

## Using your own browser

If you choose WhatsApp Web in your own browser instead of the hidden one:

1. Open web.whatsapp.com and log in, in Brave, Google Chrome or Microsoft Edge.
2. Turn on remote debugging there, once: open a new tab with Ctrl+T, type
   `brave://inspect/#remote-debugging` (in Chrome `chrome://inspect/#remote-debugging`, in Edge
   `edge://inspect/#remote-debugging`), and check "Allow remote debugging for this browser instance".
3. Each time the browser starts, the first NVDA+Shift+W brings it to the front with the question
   "Allow remote debugging?". The focus is on Cancel: press Shift+Tab, then Enter, to allow it.

While the add-on is connected, the browser shows a bar saying it is being controlled by software:
that is this add-on.

## If something goes wrong

- **"Still connecting to WhatsApp Web"**: WhatsApp is starting, which takes up to half a minute after
  NVDA starts. Try again in a moment.
- **WhatsApp lost its connection**: NVDA says so after a few seconds and again when it is back.
  Messages you send meanwhile go when it is back.
- **A question is open but you can't reach it**: go back to the WhatsApp window; the add-on takes you
  to the open question.
- **You were asked to link again**: WhatsApp removed this computer from your linked devices. Link it
  again as the first time.

## Privacy

The add-on talks only to the browser on your own computer, and checks that the program it talks to
really is that browser. It does not send your messages anywhere else, with one exception you choose
each time: Ctrl+T sends the text it translates to Google Translate. Nothing is translated by itself.

WhatsApp does not offer this kind of access officially. The add-on uses WhatsApp Web the way you do,
from your own account, but WhatsApp's terms do not allow changing how its apps work. Use it at your
own judgement.

## Support WhatsApp Access

WhatsApp Access is free, and made in spare time. If it helps you, you can support its development with a
donation through [PayPal](https://paypal.me/rafli23115). There is also a **Donate** button in NVDA's
Settings, WhatsApp Access category.

In Indonesia you can also donate with QRIS, from any bank or e-wallet app: save the
[picture of the QRIS code](docs/qris.jpg) and choose it from your gallery in the app's QRIS scanner. QRIS
donations for WhatsApp Access are received under the name **QISTI AJA** (NMID ID1026662077126); check that
your app shows this name before you pay.

## License

GNU General Public License, version 2 or later. See COPYING.txt.
