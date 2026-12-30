# Changelog

All notable changes to WhatsApp Access are listed here. Each release on GitHub uses its section as the
notes the add-on shows before it installs an update.

## [0.16.1]

- After you scheduled a message, or canceled one, the chat said "Message of type notification", as if the other person
  had sent it. It now says "You scheduled a message", and Enter on it lists the scheduled messages.
- Other messages no longer say "Message of type" either. They are named, such as an invitation to a group, a product,
  several contacts or a message from a business. What WhatsApp only keeps for itself is left out, and lines such as
  that someone pinned a message no longer start with a sender's name.

This update also brings everything from 0.16.0 and 0.15.0, for those who come from an older version.

New in 0.16.0:

- **Schedule message**, in the Attach menu (Alt+A), has WhatsApp send a message, or one photo or video with a
  caption, at a date and time from 10 minutes to 14 days ahead, also when this computer is off by then.
  **Scheduled messages**, in a chat's More options, lists those waiting; Delete cancels one. WhatsApp turns this on
  for one account after another; until it reaches yours, the add-on says so.
- **GIF**, in the Attach menu, finds a GIF by a word and sends it.
- **Locked chats**: a chat's menu locks it with the secret code you made on your phone, and **Locked chats**, in
  Settings, opens them with that code. Chats you locked on your phone are no longer in the chat list, nor in the
  archive, starred messages and search, and a new message in one is read out without saying from whom.
- **Member tags**: the group info says the tag each member gave themselves, and **My member tag** there changes yours.
- A poll says when it ends or that it has ended, and whether it hides who voted. You can make such polls where
  WhatsApp allows it.
- **Advanced chat privacy**, in a chat's More options, says whether it is on, and turns it on or off where WhatsApp
  allows that on a computer.
- **Chat** (Ctrl+T) in the call window opens the call's chat, to write while you talk.

New in 0.15.0:

- Downloads and files you send say how far they are: at 25, 50 and 75 percent when they take more than a few
  seconds, and whenever you press Ctrl+J in the WhatsApp window.
- A **Donate** button in the add-on's settings, for those who want to support WhatsApp Access through PayPal.
  The guide also has a QRIS code, for donations from Indonesia.

Fixed in sending:

- Messages, files and voice notes to a person could fail with "Something went wrong" (in NVDA's log: "Lid is
  missing in chat table") after WhatsApp moved the chat from their phone number to its newer hidden id. They now go
  to the chat WhatsApp keeps for that person, and the window goes on in it.
- When WhatsApp does not send something, the add-on says why where it knows: you blocked the person, no connection,
  the limit of new people you can write to, or a chat you may not write in. WhatsApp itself only said ERROR_UNKNOWN;
  what really went wrong inside is now said, and written to NVDA's log without anyone's number.
- Audio sent with Attach, Audio works for more files. WAV, FLAC and other sounds WhatsApp does not take as audio are
  turned into its own format first, up to 30 minutes long; those over 15 minutes in a lower
  quality, to take less memory. For those that cannot be, such as AMR, the add-on says to
  attach them as a document; choosing the same file again as a document now sends it as one.
- Files are off the list as soon as they are being sent, so Enter meanwhile does not show or send them again. Those
  that fail come back, also when you went to another chat or closed the window: they wait in the chat they are for.
- A message that fails comes back with the message it replies to and the people it mentions.
- Something that is still on its way after a long wait, as without a connection, is no longer reported as failed. It
  was offered to be sent again, and then could arrive twice. Large files have longer to be sent.
- Leaving a chat, or closing the window, no longer throws away a voice note that is being sent. One that could not be
  sent waits in its chat, where it can be sent again.
- Unplugging the microphone while recording keeps what was recorded. Recording stops a voice message that is playing,
  and closing the chat while the microphone opens no longer leaves it on.
- Bold, italic, emoji and mentions go where the caret is, also after an emoji in the same message.
- Two people with the same name can both be mentioned, and people can be mentioned while editing a message.

Lighter on slow computers and slow connections:

- A chat opens as soon as its messages are read from this computer. It used to wait for WhatsApp to draw the
  chat and for its server to confirm the messages were read, which on a slow connection took many seconds.
  Pinned messages, group members, votes and reactions now follow a moment later, without moving you.
- Less to download: the hidden browser no longer fetches profile photos, nor the photos and voice messages of
  a chat you only read. The add-on still downloads what you open, play or save. Your own setting for
  automatic downloads in WhatsApp is not changed.
- Less memory: parts of Chrome and Edge a hidden browser never uses are off, about 100 MB on the computer it
  was measured on. A chat you close is closed in the hidden WhatsApp too, and while the window is closed,
  memory is given back sooner.
- The first start on a slow connection waits as long as parts of WhatsApp keep arriving, up to 200 seconds,
  instead of giving up after one minute and starting again.
- The chat list is read once at a time, so many changes at once no longer pile up.
- NVDA stays quick when you open a busy group with many unread messages, and while its messages keep coming. The
  lists of messages and chats were drawn again after every single line that changed; now only the lines that
  changed are touched, and the list is drawn once.

Fixed in calls:

- Joining a group's call from Calls or the group's menu really joins it. "Joining…" was said, but WhatsApp only opened
  the call's lobby, where it waits for a second Join on a screen nobody sees. When joining does not work, that is said.
- Calling back a group whose call you missed joins that call when it still goes on, instead of starting another.
- A call you join no longer rings and is no longer announced as an incoming one.

Lighter during calls:

- The call window goes away as soon as you hang up or decline, instead of staying a few seconds more. "Call ended" is
  said when WhatsApp has really ended the call, and the window comes back if it could not.
- The hidden browser no longer draws WhatsApp's moving call screen, which nobody sees and which kept the processor
  busy for the whole call. That time now goes to the call's sound and to NVDA.
- The add-on hears from WhatsApp when something in the call changes, instead of reading the whole call, with
  everyone in it, three times a second. It still looks once a second, for what WhatsApp does not tell.
- In a group call, only the lines that change in the list of participants are updated, and nothing is while the call
  window is hidden, so NVDA stays quick while people join, leave and mute.
- WhatsApp's page is no longer stopped every few minutes of a call to give memory back, unless it grew a lot.
- Pressing Ctrl+M twice quickly leaves the microphone as it was. It used to mute twice.
- The selection in the list of participants stays on the same person when someone joins or leaves. It could move
  to someone else, whom "Ask to mute" then asked. Reading the call's time is no longer interrupted each second.

Also new:

- **Join requests** in Manage group, for a group's admins: the people who asked to join, since when, and who wants them
  added. Check one or more with Space, then approve or decline them. Enter on "Budi asked to join the group" in the
  chat opens the list too. New requests are read out as new messages are.
- People who join and leave, and other changes to the group that is open, are read out as they happen. In the
  settings, under Reading out and hints, you can have this for all groups that are not muted, or for none.
- A voice note sent while you are replying to a message is now a reply to it, as text and files already were.
- Files you attach or paste are shown before they are sent, as in WhatsApp: each one's name, kind, size, and its
  length, picture size or number of pages, with a caption of its own. Open a file to check it, remove it, add
  more, send a photo as a document, or discard them all.
- Enter on a text message shows all of it in a read-only box, to read by character, word or line, with buttons to
  reply and to copy it. Alt+C still does this for any message with text.
- In a group message's menu, **People mentioned** opens the private chat or profile of each person mentioned.
- **@all** mentions everyone in a group: type @ and choose it, first in the list. In larger groups WhatsApp keeps
  it for the admins, and then it is not offered to others. It works in messages, not in the captions of files.
- **Manage group** is also a button in the group's info, and no longer only for admins: every member can change the
  name and description where the group lets them, as in WhatsApp. The info shows what was changed at once.
- A group's photo can be changed or removed in Manage group.
- **Contact info** is no longer only to read. It has buttons to send a message, call, and save the person as a
  contact or change their name, and **More options** with copying the name, number or username, media, links and
  documents, notifications, mute, favorites, disappearing messages, block, report, and clearing or deleting the
  chat. Enter on a group in common opens it. The same goes for the profile of a group's member.
- Contact info and group info are also in the menu of a chat in the chat list.
- Manage group opens with the description already in it.

Fixed in groups:

- In a community's announcement group, group info and Manage group show and change the community's description, as
  WhatsApp does. They used the announcement group's own, which stays as it was when the community was made.
- Group info and Manage group show the group as it is now: they ask WhatsApp for its description, name and settings
  when they open. They could show a very old description, kept on this computer. If WhatsApp does not answer
  within 10 seconds, they open anyway and say the description may be out of date.
- What changes in a group is now in its messages, as in WhatsApp: who was added, removed, joined or became an admin, a
  new name, description or photo, the group's settings, and disappearing messages. They are lines to read, and they do
  not count as unread.
- Nor are any of them left out now: people who joined through a community, requests to join, requests taken back or
  declined, and settings WhatsApp has no words for. Some that WhatsApp shows were hidden before.
- A line about you and others, such as "Budi added you, Sari", names the others too.
- The open group's name, and whether you may write in it, follow changes made while it is open.

Fixed in mentions:

- A mention shows the person's name where a long number such as @120192817391212 could be left: people known only
  by WhatsApp's newer hidden ids, groups, and mentions in the message a reply quotes. Someone WhatsApp has no name
  or number for is "unknown person".
- Copying a message copies the names it shows. Editing one shows them too, and no longer drops the mentions.
- Someone you mention in the message box before attaching a file is now really mentioned in its caption.

Fixed in statuses:

- Going quickly through statuses no longer leaves a video silent. Each video passed was still downloaded to its
  end before the next one could play; now leaving a status stops its download, so the one you are on plays as
  soon as its own video has arrived.
- Statuses play at once as you go through them, like videos in TikTok: while one plays, the next one with sound
  is downloaded. Only one ahead, up to 16 MB, and only after the one you are on has arrived. It is not marked
  as seen until you get to it. Going back to the last one, or playing it again, does not download it twice.
  All of it is let go when you close the statuses.
- When a status's sound takes long to arrive, "Loading…" is said, and when it cannot be played, that is said
  too. It used to stay silent.
- In chats too, a voice message you left while it was loading no longer starts playing later.

Fixed in the window and the connection:

- The hidden browser now promises to keep WhatsApp's data, the login among it. WhatsApp asked for this, but a hidden
  browser refuses it unless it is allowed, and may then remove that data by itself when the disk is nearly full.
- WhatsApp is given more time to write everything down when it is closed fully, before its browser is ended.
- When WhatsApp opens on its login page but still knows the account, the add-on first waits whether it goes on to the
  chats. If it does ask to be linked again, NVDA's log says what is left of its data.
- The menu of a line such as "Budi joined the group" opens, with Copy, and Join requests where someone asks to join.
  Alt+R and Alt+Y on such a line say why they do nothing.
- NVDA no longer waits, silent, for the hidden browser when you exit it while WhatsApp is still starting.
- Pressing NVDA+Shift+W again while the first setup or the linking is open goes back to that dialog, not a second one.
- Enter on a starred, pinned or found message goes to it however old it is, and archived chats opened from there or from
  groups in common have their full menu.
- Deleting a message no longer moves you when you went on to another one meanwhile, and the count of selected messages
  and chats is right after some of them are gone.
- Archiving, muting or deleting several chats, and removing a group's member, say so when WhatsApp did not do it.
- A mistake in a poll or event no longer closes the dialog with all you typed. An event may end after midnight.
- A privacy setting WhatsApp did not tell is "Not known" and stays as it is. It could become "Everyone" on Save.
- Closing WhatsApp fully or changing how it is reached no longer keeps NVDA silent while the browser closes, and WhatsApp
  does not start again by itself after it. When starting again after it stopped fails, that is said.
- Unlinking closes the window of the account that is gone.
- The add-on also starts where an antivirus program keeps its helper program from running.
- A chat's own notification rule stays when WhatsApp moves the chat to another id.
- A quoted voice message says how long it is, and a quoted poll or event what it is about.

Fixed after a change in WhatsApp:

- Pinning a message works again; WhatsApp now has a limit for each chat instead of one for all.
- Deleting your own status loads the part of WhatsApp that does it, which is no longer there from the start.
- "Check what works with WhatsApp now" no longer lists the contact's About, which works another way now.

## [0.16.0]

- **Schedule message**, in the Attach menu (Alt+A), has WhatsApp send a message, or one photo or video with a
  caption, at a date and time from 10 minutes to 14 days ahead, also when this computer is off by then.
  **Scheduled messages**, in a chat's More options, lists those waiting; Delete cancels one. WhatsApp turns this on
  for one account after another; until it reaches yours, the add-on says so.
- **GIF**, in the Attach menu, finds a GIF by a word and sends it.
- **Locked chats**: a chat's menu locks it with the secret code you made on your phone, and **Locked chats**, in
  Settings, opens them with that code. Chats you locked on your phone are no longer in the chat list, nor in the
  archive, starred messages and search, and a new message in one is read out without saying from whom.
- **Member tags**: the group info says the tag each member gave themselves, and **My member tag** there changes yours.
- A poll says when it ends or that it has ended, and whether it hides who voted. You can make such polls where
  WhatsApp allows it.
- **Advanced chat privacy**, in a chat's More options, says whether it is on, and turns it on or off where WhatsApp
  allows that on a computer.
- **Chat** (Ctrl+T) in the call window opens the call's chat, to write while you talk.

## [0.15.0]

- Downloads and files you send say how far they are: at 25, 50 and 75 percent when they take more than a few
  seconds, and whenever you press Ctrl+J in the WhatsApp window.
- A **Donate** button in the add-on's settings, for those who want to support WhatsApp Access through PayPal.
  The guide also has a QRIS code, for donations from Indonesia.

Fixed in sending:

- Messages, files and voice notes to a person could fail with "Something went wrong" (in NVDA's log: "Lid is
  missing in chat table") after WhatsApp moved the chat from their phone number to its newer hidden id. They now go
  to the chat WhatsApp keeps for that person, and the window goes on in it.
- When WhatsApp does not send something, the add-on says why where it knows: you blocked the person, no connection,
  the limit of new people you can write to, or a chat you may not write in. WhatsApp itself only said ERROR_UNKNOWN;
  what really went wrong inside is now said, and written to NVDA's log without anyone's number.
- Audio sent with Attach, Audio works for more files. WAV, FLAC and other sounds WhatsApp does not take as audio are
  turned into its own format first, up to 30 minutes long; those over 15 minutes in a lower
  quality, to take less memory. For those that cannot be, such as AMR, the add-on says to
  attach them as a document; choosing the same file again as a document now sends it as one.
- Files are off the list as soon as they are being sent, so Enter meanwhile does not show or send them again. Those
  that fail come back, also when you went to another chat or closed the window: they wait in the chat they are for.
- A message that fails comes back with the message it replies to and the people it mentions.
- Something that is still on its way after a long wait, as without a connection, is no longer reported as failed. It
  was offered to be sent again, and then could arrive twice. Large files have longer to be sent.
- Leaving a chat, or closing the window, no longer throws away a voice note that is being sent. One that could not be
  sent waits in its chat, where it can be sent again.
- Unplugging the microphone while recording keeps what was recorded. Recording stops a voice message that is playing,
  and closing the chat while the microphone opens no longer leaves it on.
- Bold, italic, emoji and mentions go where the caret is, also after an emoji in the same message.
- Two people with the same name can both be mentioned, and people can be mentioned while editing a message.

Lighter on slow computers and slow connections:

- A chat opens as soon as its messages are read from this computer. It used to wait for WhatsApp to draw the
  chat and for its server to confirm the messages were read, which on a slow connection took many seconds.
  Pinned messages, group members, votes and reactions now follow a moment later, without moving you.
- Less to download: the hidden browser no longer fetches profile photos, nor the photos and voice messages of
  a chat you only read. The add-on still downloads what you open, play or save. Your own setting for
  automatic downloads in WhatsApp is not changed.
- Less memory: parts of Chrome and Edge a hidden browser never uses are off, about 100 MB on the computer it
  was measured on. A chat you close is closed in the hidden WhatsApp too, and while the window is closed,
  memory is given back sooner.
- The first start on a slow connection waits as long as parts of WhatsApp keep arriving, up to 200 seconds,
  instead of giving up after one minute and starting again.
- The chat list is read once at a time, so many changes at once no longer pile up.
- NVDA stays quick when you open a busy group with many unread messages, and while its messages keep coming. The
  lists of messages and chats were drawn again after every single line that changed; now only the lines that
  changed are touched, and the list is drawn once.

Fixed in calls:

- Joining a group's call from Calls or the group's menu really joins it. "Joining…" was said, but WhatsApp only opened
  the call's lobby, where it waits for a second Join on a screen nobody sees. When joining does not work, that is said.
- Calling back a group whose call you missed joins that call when it still goes on, instead of starting another.
- A call you join no longer rings and is no longer announced as an incoming one.

Lighter during calls:

- The call window goes away as soon as you hang up or decline, instead of staying a few seconds more. "Call ended" is
  said when WhatsApp has really ended the call, and the window comes back if it could not.
- The hidden browser no longer draws WhatsApp's moving call screen, which nobody sees and which kept the processor
  busy for the whole call. That time now goes to the call's sound and to NVDA.
- The add-on hears from WhatsApp when something in the call changes, instead of reading the whole call, with
  everyone in it, three times a second. It still looks once a second, for what WhatsApp does not tell.
- In a group call, only the lines that change in the list of participants are updated, and nothing is while the call
  window is hidden, so NVDA stays quick while people join, leave and mute.
- WhatsApp's page is no longer stopped every few minutes of a call to give memory back, unless it grew a lot.
- Pressing Ctrl+M twice quickly leaves the microphone as it was. It used to mute twice.
- The selection in the list of participants stays on the same person when someone joins or leaves. It could move
  to someone else, whom "Ask to mute" then asked. Reading the call's time is no longer interrupted each second.

Also new:

- **Join requests** in Manage group, for a group's admins: the people who asked to join, since when, and who wants them
  added. Check one or more with Space, then approve or decline them. Enter on "Budi asked to join the group" in the
  chat opens the list too. New requests are read out as new messages are.
- People who join and leave, and other changes to the group that is open, are read out as they happen. In the
  settings, under Reading out and hints, you can have this for all groups that are not muted, or for none.
- A voice note sent while you are replying to a message is now a reply to it, as text and files already were.
- Files you attach or paste are shown before they are sent, as in WhatsApp: each one's name, kind, size, and its
  length, picture size or number of pages, with a caption of its own. Open a file to check it, remove it, add
  more, send a photo as a document, or discard them all.
- Enter on a text message shows all of it in a read-only box, to read by character, word or line, with buttons to
  reply and to copy it. Alt+C still does this for any message with text.
- In a group message's menu, **People mentioned** opens the private chat or profile of each person mentioned.
- **@all** mentions everyone in a group: type @ and choose it, first in the list. In larger groups WhatsApp keeps
  it for the admins, and then it is not offered to others. It works in messages, not in the captions of files.
- **Manage group** is also a button in the group's info, and no longer only for admins: every member can change the
  name and description where the group lets them, as in WhatsApp. The info shows what was changed at once.
- A group's photo can be changed or removed in Manage group.
- **Contact info** is no longer only to read. It has buttons to send a message, call, and save the person as a
  contact or change their name, and **More options** with copying the name, number or username, media, links and
  documents, notifications, mute, favorites, disappearing messages, block, report, and clearing or deleting the
  chat. Enter on a group in common opens it. The same goes for the profile of a group's member.
- Contact info and group info are also in the menu of a chat in the chat list.
- Manage group opens with the description already in it.

Fixed in groups:

- In a community's announcement group, group info and Manage group show and change the community's description, as
  WhatsApp does. They used the announcement group's own, which stays as it was when the community was made.
- Group info and Manage group show the group as it is now: they ask WhatsApp for its description, name and settings
  when they open. They could show a very old description, kept on this computer. If WhatsApp does not answer
  within 10 seconds, they open anyway and say the description may be out of date.
- What changes in a group is now in its messages, as in WhatsApp: who was added, removed, joined or became an admin, a
  new name, description or photo, the group's settings, and disappearing messages. They are lines to read, and they do
  not count as unread.
- Nor are any of them left out now: people who joined through a community, requests to join, requests taken back or
  declined, and settings WhatsApp has no words for. Some that WhatsApp shows were hidden before.
- A line about you and others, such as "Budi added you, Sari", names the others too.
- The open group's name, and whether you may write in it, follow changes made while it is open.

Fixed in mentions:

- A mention shows the person's name where a long number such as @120192817391212 could be left: people known only
  by WhatsApp's newer hidden ids, groups, and mentions in the message a reply quotes. Someone WhatsApp has no name
  or number for is "unknown person".
- Copying a message copies the names it shows. Editing one shows them too, and no longer drops the mentions.
- Someone you mention in the message box before attaching a file is now really mentioned in its caption.

Fixed in statuses:

- Going quickly through statuses no longer leaves a video silent. Each video passed was still downloaded to its
  end before the next one could play; now leaving a status stops its download, so the one you are on plays as
  soon as its own video has arrived.
- Statuses play at once as you go through them, like videos in TikTok: while one plays, the next one with sound
  is downloaded. Only one ahead, up to 16 MB, and only after the one you are on has arrived. It is not marked
  as seen until you get to it. Going back to the last one, or playing it again, does not download it twice.
  All of it is let go when you close the statuses.
- When a status's sound takes long to arrive, "Loading…" is said, and when it cannot be played, that is said
  too. It used to stay silent.
- In chats too, a voice message you left while it was loading no longer starts playing later.

Fixed in the window and the connection:

- The hidden browser now promises to keep WhatsApp's data, the login among it. WhatsApp asked for this, but a hidden
  browser refuses it unless it is allowed, and may then remove that data by itself when the disk is nearly full.
- WhatsApp is given more time to write everything down when it is closed fully, before its browser is ended.
- When WhatsApp opens on its login page but still knows the account, the add-on first waits whether it goes on to the
  chats. If it does ask to be linked again, NVDA's log says what is left of its data.
- The menu of a line such as "Budi joined the group" opens, with Copy, and Join requests where someone asks to join.
  Alt+R and Alt+Y on such a line say why they do nothing.
- NVDA no longer waits, silent, for the hidden browser when you exit it while WhatsApp is still starting.
- Pressing NVDA+Shift+W again while the first setup or the linking is open goes back to that dialog, not a second one.
- Enter on a starred, pinned or found message goes to it however old it is, and archived chats opened from there or from
  groups in common have their full menu.
- Deleting a message no longer moves you when you went on to another one meanwhile, and the count of selected messages
  and chats is right after some of them are gone.
- Archiving, muting or deleting several chats, and removing a group's member, say so when WhatsApp did not do it.
- A mistake in a poll or event no longer closes the dialog with all you typed. An event may end after midnight.
- A privacy setting WhatsApp did not tell is "Not known" and stays as it is. It could become "Everyone" on Save.
- Closing WhatsApp fully or changing how it is reached no longer keeps NVDA silent while the browser closes, and WhatsApp
  does not start again by itself after it. When starting again after it stopped fails, that is said.
- Unlinking closes the window of the account that is gone.
- The add-on also starts where an antivirus program keeps its helper program from running.
- A chat's own notification rule stays when WhatsApp moves the chat to another id.
- A quoted voice message says how long it is, and a quoted poll or event what it is about.

Fixed after a change in WhatsApp:

- Pinning a message works again; WhatsApp now has a limit for each chat instead of one for all.
- Deleting your own status loads the part of WhatsApp that does it, which is no longer there from the start.
- "Check what works with WhatsApp now" no longer lists the contact's About, which works another way now.

## [0.14.2]

- The add-on loads again in NVDA 2025: there it did not start at all, and NVDA's log said
  "No module named 'secrets'", a part of Python that only NVDA 2026 brings along.

## [0.14.1]

- No more "failed: TypeError: window.require is not a function" right after WhatsApp Web updates or reloads
  itself: a request made before WhatsApp has loaded again now waits for it and is then done.

## [0.14.0]

- A picture on the clipboard, such as one taken with Print Screen, can be pasted with Ctrl+V in the message
  box: it is attached as a photo, without saving it first. Copied text still pastes as text.

## [0.13.1]

WhatsApp Access and Telegram Access now feel like one add-on (see "With Telegram Access" in the help):

- NVDA+Ctrl+Tab in the WhatsApp window goes to Telegram Access's window, and back. It works only in these two
  windows; everywhere else the key does what it always did. It did nothing in 0.13.0, as the add-on asked for
  the window in front from NVDA's keyboard thread, where wx knows no window.
- Going back to the WhatsApp window when it was already open brings it to the front; before, it stayed behind
  Telegram's.
- One window at a time: the window you leave is hidden once the other is in front, so Escape closes only the one
  you are in. NVDA+Ctrl+Tab or NVDA+Shift+W brings the hidden one back as you left it. A window with a dialog
  open is not hidden.
- Needs Telegram Access 0.1.2 or later for all of this; with an older one the call keys still work together.

## [0.13.0]

- Works together with Telegram Access: NVDA+Alt+A, H and M answer, end or mute a call in whichever add-on has
  it, and NVDA+Ctrl+Tab in either window opens the other. Elsewhere NVDA+Ctrl+Tab does what it always did.

## [0.12.1]

- The box saying how a call goes, in the call window, and the box with the code to type on the phone, when
  linking, are reached with Tab: as boxes that cannot be edited, they were left out of the Tab order.

## [0.12.0]

- A call in the hidden browser goes on while NVDA restarts or reloads its add-ons (NVDA+Ctrl+F3). When
  NVDA is back, the add-on connects again by itself, says the call is still connected and shows its
  window. A small helper of the add-on's own now holds the browser's connection in NVDA's place,
  through a pipe only you can open, with a secret made each time; no port is opened. If NVDA does not
  come back within two minutes and no call is going on, it closes WhatsApp, as it does when Windows
  shuts down or you close WhatsApp fully. It is built the first time with the C# compiler that comes
  with Windows; where that is missing, WhatsApp stops with NVDA as before.
- Messages you read in the open chat are marked read again, so your phone no longer rings for them and
  the chat no longer shows them as unread when you close it. Alt+T says again whether someone is online
  or when they were last seen. WhatsApp Web had started counting itself away for good; while the
  WhatsApp window is in front, the add-on now keeps it present, and away again when you leave.

## [0.11.0]

- New messages in archived chats are no longer read out, as WhatsApp keeps them quiet; the open chat and
  chats set to "always" still are.
- A new setting, "Escape in the chat list closes the WhatsApp window": unchecked, Escape there does
  nothing and the window stays open.
- After choosing an emoji offered for ":name", Enter adds it again as often as you like, and the arrows
  choose another. Typing on ends it, and Enter sends again.
- The chat list counts only the statuses you have not seen: a new one after three seen is "1 status
  update, unseen", not 4.
- Check what works with WhatsApp no longer says Forward and New group are not found: it loads them as
  the add-on does before using them.

## [0.10.0]

- New contact, in the New button's menu (Alt+N) and in the New chat dialog, saves someone with WhatsApp
  as a contact: first name, last name and phone number, and on your phone too unless you uncheck it.
  Their chat opens after. Thanks to tylah (tsal312), who made everything in this release but Forward.
- New chat, New voice call, Send contacts, New group, Add members and Forward list all your contacts.
  They used to stop at the first 300 or 200, and contacts WhatsApp keeps only under its newer ids were
  missing. A phone number you type that is no contact's is listed first as "not in contacts", to
  message without saving it.
- Search in chat (Ctrl+F, or Shift+Tab from the messages) finds messages as you type, in what they say,
  their captions and their files' names. Show, beside it, keeps only photos, videos, voice messages and
  audio, documents, links or polls, older ones included. Enter on a message found goes to it in the
  chat, and Escape ends the search.
- Enter on a link to a video on YouTube, TikTok, Instagram, Facebook, Vimeo, Dailymotion, Streamable or
  X plays its sound here, as WhatsApp plays them in a chat, and says its name. Enter pauses and goes on,
  Left and Right go back and on 5 seconds, and Escape stops. With several video links, Enter asks
  which.
- While a voice message, a sound or a video plays, a player comes after the message box's buttons:
  Pause or play, Back 10 seconds, Forward 10 seconds, Stop and Volume.
- On a message with links, Tab from the messages reaches a button to open each one.
- Forward is in every message's menu (Applications), for your messages and others' alike, whenever
  WhatsApp lets it be forwarded. When it doesn't, as for calls, notices and deleted messages, Alt+F says
  so instead of asking where to.
- Statuses play at normal speed again, not at the speed chosen for voice messages.

## [0.9.0]

- New sounds for everything the add-on plays, from sending and receiving messages to calls and the
  ring. Thanks to tylah (tsal312), who designed them for the add-on. Your own sounds in the add-on's
  sounds folder still play instead of them.
- The add-on's settings in NVDA are short now. The language, which new messages are read out and the
  update check stay on the panel; the rest is in five dialogs opened by buttons: Connection and browser,
  Reading out and hints, Sounds and volumes, Microphone, speaker and voice notes, and Translation and
  Meta AI. OK keeps a dialog's changes and Cancel drops them. Unlink and Close WhatsApp fully still act
  at once. Your settings stay as they were. Thanks to tylah (tsal312).
- The five volumes are sliders, as in NVDA's own settings: the arrows move by 1 percent, Page Up and
  Page Down by 10. After Apply, a volume changed with F7 or F8 is no longer put back by a later OK.
- Group members show their About on the same line as their name. You can search the members by name
  or show only the admins, and a member's menu (Applications) opens a private chat, shows their profile
  while the group stays open, or copies their name, phone number or username. Thanks to katil2008.
- A contact with a status you have not seen says how many status updates they have, after their name in
  the chat list, and View status is in the chat's Applications menu while any is active.
- Settings, Profile reads and saves your About again. Name, About and photo are saved one by one: if one
  fails you hear which, and the rest is still saved.
- The list of keyboard shortcuts can be opened from Settings.

## [0.8.0]

- WhatsApp Access speaks Turkish. The add-on's settings in NVDA start with a Language choice: the same
  as NVDA, English, Turkish or Indonesian, so the add-on can use a language other than NVDA's. Save and
  restart NVDA to use it. Thanks to katil2008, who translated it.
- Searching chats, contacts, chats to forward to and people to mention finds Turkish names with İ and ı
  whichever way they are typed.
- Messages are always in the order they were sent. Calls WhatsApp synced late no longer show at the end
  of a chat, and the first unread message is never a call record or a notice.
- Group admins see in the chat when someone leaves the group, as WhatsApp shows them.
- Saving the add-on's settings without changing how it connects no longer skips the first-time setup.
- Alt+O opens Options under the chat list in every language.
- Shift+Tab into the chat list, the archived list or the messages no longer selects what the arrows move
  to while Shift is still held.
- On a voice message, Shift+Tab from the message box goes straight back to the messages, and Tab from
  the slider reaches a new Speed button: 1x, 1.5x, 2x and now 2.5x, as Ctrl+S. The speed is no longer
  in the add-on's settings in NVDA. Thanks to Ty, who made both.

## [0.7.0]

Today was a hectic one. A meeting I had to be in was a WhatsApp call started from a call link, and
WhatsApp Access could not join it: Join in the Calls tab did nothing. Once I finally got in, I could
not mute my microphone, and there was no Return to call either. I spent the first half hour of that meeting writing code instead of listening, just to get in and be
heard properly. This update is what came out of that day. Everything that went wrong is fixed, and the
things I found missing along the way are here as well.

- Join in the Calls tab joins calls started from a call link, the way WhatsApp's own Join does, with the
  camera off. Opening a call link from Options > Open a WhatsApp link joins its call too, after asking.
- Mute (Ctrl+M), Hang up and Return to call work again, in every call. WhatsApp had moved something the
  add-on used to follow a call, so the add-on thought no call was going on.
- A New button beside Options, like WhatsApp's, with New chat, New group and New voice call. New chat
  (Ctrl+N) and New voice call find your saved contacts by name or number, and still take any phone
  number.
- Settings (Ctrl+8) has "Check what works with WhatsApp now". WhatsApp changes its own code often, and
  until now the add-on only found out when you used the feature, as I did in that meeting. The check
  looks at everything the add-on uses in WhatsApp, without sending anything, and tells you which
  features WhatsApp broke. Run it before an important call. "Report issue on GitHub" opens a new issue
  filled in with the versions and what is broken, for you to read, add what you were doing, and send.

## [0.6.9]

- WhatsApp starts in Microsoft Edge when nvda.exe is set to "Run this program as an administrator" or
  another mode on its Compatibility tab. Windows passed that setting on to Edge, which started itself
  again without it and lost its connection to the add-on; the log said "Microsoft Edge closed while
  starting (exit code 0)".

## [0.6.8]

- WhatsApp starts in Microsoft Edge when NVDA runs as administrator, for example with UAC turned off.
  Edge started itself again without administrator rights and lost its connection to the add-on, so the
  log said "Microsoft Edge did not answer on its pipe". When a browser closes while starting, the log
  now gives its exit code.

## [0.6.7]

**Required update.** One long message could freeze NVDA, read receipts went out for messages you never
heard, and much of the add-on spoke English to Indonesian users. WhatsApp stays closed until this version
is installed.

- New keys, from anywhere in the window: Alt+1 goes to the open chat's messages, Alt+2 to its first
  unread message, Alt+3 to the chat list (the chat stays open) and Alt+4 to its pinned message. The chat
  list's filters (all, unread, groups, favorites) moved to Alt+Shift+1 to Alt+Shift+4.
- Watching someone's status updates now counts as seeing them. The list kept saying "4 new", and the
  person never saw you among the viewers: the receipt went out without the time it was seen. The box
  that shows a status has a label.
- The window title says how many chats are unread, as WhatsApp Web's tab does: "(5) WhatsApp". The open
  chat is not counted.
- When Windows shut down or restarted, NVDA said "WhatsApp stopped. Starting it again…" and started it
  again: Windows closes the hidden browser first. Nothing is said or started then now.
- With NVDA in Indonesian, much of the add-on spoke English: the chat window, call window, first-time
  setup and the lines read for chats and messages did not load the add-on's translations.
- Errors that should stay silent were spoken, such as "Something went wrong" while typing on a weak
  connection, after marking a chat read, or when looking up emoji.
- A message typed while a voice note or files were still sending stayed unsent until the next message.
  Sending files or a voice note while something else is still going out now says so instead of nothing.
- A message that arrived while a chat was opening disappeared from the list.
- When the computer starts without internet, WhatsApp is tried again every minute, a few times, instead
  of staying closed until NVDA+Shift+W.
- Closing WhatsApp fully while it was still starting could start it again by itself.
- "WhatsApp lost its connection" could be said after WhatsApp was already closed.
- A voice note that could not be recorded, such as with a microphone the browser cannot use, is said at
  once, not only when stopping it minutes later. A recording started twice quickly could leave the
  microphone on.
- Changing a privacy setting could fail before WhatsApp's own settings had been opened once.
- Archiving, muting or deleting several chats stopped at the first one that failed.
- Pinning a message when the chat already had the most pins could fail to unpin the oldest.
- Alt+U from another section, such as Calls, moved the focus to the hidden chat list. The chat list no
  longer jumps to the top after new messages while the Archived section is open.
- Files attached as documents could go out as photos when another chat was opened during sending.
- Opening a chat no longer pulls the focus away from the message box when you started typing.
- Deleting a chat no longer closes another chat opened meanwhile. Message info no longer opens after
  leaving the chat. An event's window is named after the event.
- In a call, when the focused button goes away, such as Answer once the call connects, the focus moves to
  End instead of to nowhere.
- Checking for updates: a dropped connection during the download is reported, a release whose file is not
  uploaded yet no longer blocks the one before it, and checking while a check is running says so.
- The help text in the Link WhatsApp window has a label.

Security:

- One very long message full of formatting marks, sent by anyone, kept NVDA busy for a minute or more each
  time it was read. Formatting is now removed in an instant, and a long message read out as it arrives is
  cut after 1,000 characters ("the rest is in the chat").
- An event with an impossible start time no longer breaks the chat list.
- Read receipts (blue ticks) are no longer sent for messages that arrive while you are in another program;
  they are sent when you come back to the window.
- A group call asks first: one key rang everyone in the group.
- A group call is said to be one ("group voice call"), so a group named like a contact cannot pass for
  that person calling. The window title of a chat with someone outside your contacts says "not a
  contact".
- Text that a wa.me link puts in the message box is read out, so it is not sent unheard.
- Only web addresses (http and https) are opened from messages.
- An update is installed only if its file really is this add-on at the version its release names.
- Photos and documents opened during a session are removed when NVDA closes. NVDA's log no longer gets
  the text WhatsApp Web showed when it failed to load, or the names of opened files.
- Choosing WhatsApp Web in your own browser now says what it risks, and the connecting message says to
  choose Cancel when the browser asks at any other time.
- Releases are published only from the main branch, with GitHub's actions pinned to exact versions.

## [0.6.6]

**Required update.** Voice notes sent from WhatsApp Access could not be played on an iPhone. WhatsApp
stays closed until this version is installed.

- Voice notes are recorded in mono. People on an iPhone could not play voice notes recorded in stereo,
  from a microphone with two channels: WhatsApp told them the audio was "no longer available" and to
  ask for it again. Everyone starts in mono, also those who had turned stereo on. Stereo can still be
  turned on in the add-on's settings, which now say that iPhones cannot play it; leave it off unless
  you know everyone you send voice notes to can play it. Thanks to Moon, who found it.
- A chat's pinned message is shown above its messages, as in WhatsApp: Shift+Tab from the messages
  reaches it, and Enter goes to it. With more than one, the newest is shown, and "Go to pinned
  messages" beside it lists them all. A pinned message older than the messages loaded in the chat was
  left out of that list, which could say there were none; it is there now too.

## [0.6.5]

- Exit group is in the chat list's and the archive's menu (the Applications key), not only in an open
  chat's More options. Delete on a group you are still in offers to exit it, or exit and delete it;
  before, it did nothing and said nothing, as WhatsApp deletes a group only once you left it.
- Changing a privacy setting, such as last seen, failed with "Something went wrong": WhatsApp now loads
  that code only with its own settings screen, and the add-on loads it first.

## [0.6.4]

- With "Record voice notes in stereo" unchecked, voice notes are now sent in mono. A microphone with
  two channels gave two anyway, so they went out in stereo; now both sides are mixed into one.
- An open chat is on the screen again. The chat list asked to be as wide as its longest line, took the
  whole window and left the open chat no width at all, so OCR said "content is not visible" and
  anyone looking at the screen saw no messages. The two now share the window.

## [0.6.3]

**Required update.** In 0.6.2, Enter on a playing voice message did nothing, and voice messages could
stop playing altogether. WhatsApp stays closed until this version is installed.

- Voice messages could stop playing altogether, silently: blank tabs had gathered in the hidden
  browser, and Chromium does not load sound in a tab behind another. WhatsApp's tab is now the only one
  and stays in front; tabs opened later are closed.
- Enter on a voice message that was playing did nothing in 0.6.2 but write an error to NVDA's log:
  pausing it called the voice note recorder's pause by mistake. It pauses and goes on again now.
- The position slider is read as the time, such as "12 sec of 45 sec", not as a percentage.
- Reloading NVDA's plugins (NVDA+Ctrl+F3) while a voice message played, or during a call, could make
  NVDA crash: a timer of the closed window went on firing.

## [0.6.2]

- Enter on the voice message playing pauses it, and Enter again goes on from there, as WhatsApp's
  play button does; Escape stops. Before, Enter stopped it.
- On a voice message, Tab from the messages reaches a slider with where it plays, in seconds: Left
  and Right go back and on 5 seconds, Page Up and Page Down 30. Moved before playing, Enter plays
  from there.
- Pressing Enter again while a voice message was still being got ready said "Something went wrong";
  playing is now simply stopped, or paused.
- Linking a new computer works with WhatsApp's new login page. WhatsApp is moving logging in to a page
  of its own (web.whatsapp.com/login/), which some people already get; there the add-on said "Still
  connecting" forever instead of offering to link with a phone number.

## [0.6.1]

- When the hidden browser cannot open WhatsApp Web, for example because there is no connection or a
  firewall or antivirus blocks the browser, the add-on says so, with what the browser's page says,
  instead of "Still connecting" again and again. NVDA's log tells what the page showed.
- Once WhatsApp is connected, the add-on waits up to about three and a half minutes for it to load
  the chats, as a slow computer or a first sync of many chats needs, instead of giving up after one.
- A hidden browser starting on a new profile could be asked for its page before it had opened one.

## [0.6.0]

**Required update.** WhatsApp Web changed how it marks chats unread and how Meta AI answers, so older
versions marked chats read when asked to mark them unread and read out only "Thinking" from Meta AI.
WhatsApp stays closed until this version is installed.

- Alt+P describes a photo with Meta AI, with no other add-on needed: the photo goes to your chat with
  Meta AI with a question in your language, and its answer is read out when it is finished. The
  question asks for a short answer, what the photo is first; you can write your own in the add-on's
  settings. It also
  works on statuses. The photo and the answer stay in the chat with Meta AI. The AI Content Describer
  add-on is no longer used.
- Chats with Meta AI: its answer is read out once it has finished writing it, whole, instead of
  "Thinking" and then nothing. Its answers are no longer called "edited", the empty message it shows
  while it starts is left out, and its chat no longer says "no info" for its online status.
- In a group where only admins send messages, a community's announcements, a group you left, or a
  channel you do not run, the message box is replaced by what WhatsApp says there, such as "Only
  admins can send messages". Before, the box was there and what you typed could not be sent. In
  such groups Alt+R replies privately to the message's sender.
- Replies to community announcements. An announcement says how many replies it has, such as
  "13 replies"; Alt+R on it, or Replies in its menu, lists them with who wrote them and lets you reply,
  as WhatsApp shows them under the announcement.
- Join a group from its invite link, follow a channel from its link, and open a wa.me link as a chat,
  with its message ready in the box. Alt+L on a message opens WhatsApp links this way instead of in
  the browser, and the new Options button under the chat list has Open a WhatsApp link, with a link
  you copied filled in. Before joining you hear the group's name, community, members and whether its
  admins approve new members; a link that was reset says so. Call links are not supported yet.
- Mark all as read, in the Options button, as in WhatsApp's menu. It asks first, since read receipts
  are sent.
- Mark as unread marked the chat read instead: WhatsApp changed how it is asked. It works again, and a
  chat marked unread says "marked unread", counts in the Unread filter and for Alt+U.
- Copy invite link in a group's settings failed until WhatsApp's own invite window had been opened.

- Questions before deleting, leaving, reporting or unlinking use NVDA's own message dialog: the safe
  answer is the one focused first and the one Escape gives.
- The list in list dialogs, and the box in the call window, now have names NVDA reads.
- The README says plainly that NVDA 2025 is 32-bit and NVDA is 64-bit from 2026.1 on.

## [0.5.0]

Safer files and a safer place for your WhatsApp login.

- Everything that can be sent is in the Attach button's menu, as in WhatsApp: Document, Photos and
  videos, Audio, Contact, Poll, Event in groups, and Sticker. More options no longer has a Send menu.
  A photo chosen with Document goes as a document.

- Required updates. When WhatsApp Web changes so that older versions stop working, a release can be
  marked required: the add-on looks for one at every start, closes WhatsApp until it is installed,
  and offers it again on NVDA+Shift+W. A release is marked by a line of its section that begins with
  the words "required update" (see updates.py). This look at GitHub happens even when daily update
  checks are off, as the settings now say; it asks only for the list of releases.

- An open chat now sits beside the chat list, as in WhatsApp on a computer, instead of taking its
  place. Tab goes from the chat's last button to the chat list. Escape or the new Ctrl+W closes the
  chat; Escape again closes the window. While a chat is open, the window is named after it, such as
  "Budi - WhatsApp", without the phone number of someone outside your contacts.

- WhatsApp Access now works with NVDA 2025.1 and later, including the 32-bit NVDA of 2025, not only
  NVDA 2026.3. On a 32-bit NVDA, 64-bit browsers such as Brave are now found in Program Files and
  in the registry.

- In the chat you have open, a new message is read as "name: message" even when you chose to hear
  only who messages are from. That choice now applies only to messages from other chats.
- The message box empties as soon as you press Enter, as in WhatsApp, so you can type the next
  message straight away. Messages typed quickly one after another go out in order, each on its own;
  before, the next one was added to the one still being sent, and "test", "test", "test" became one
  message saying "testtesttest". A message that cannot be sent comes back to the box.
- A deleted message is read as "This message was deleted" once, not twice in a row.
- When someone opens your chat and reads several of your messages at once, "read" is said once, not
  once for each message. The same goes for "delivered".

- Enter on a file opens it only when it is a picture, video, sound or document. Anyone can send a
  program named like a document, such as "invoice.pdf.exe", so the add-on no longer opens programs,
  scripts, shortcuts, archives or Office files with macros; it says so, and Alt+D still saves them.
- Every file the add-on downloads gets the mark Windows gives files from the internet, so SmartScreen
  and Office's Protected View check it, as they do for files from a browser.
- File names from messages are cleaned more carefully: hidden characters that can disguise a name's
  real ending are removed, Windows device names such as NUL can no longer be used, long names are
  shortened, a file that is already there is never replaced, and a download that fails halfway leaves
  nothing behind.
- With an installed NVDA, the WhatsApp login now lives in your Windows account's own folder
  (LocalAppData\NVDA WhatsApp Access), and is moved there by itself the first time. In NVDA's
  configuration folder it was copied, with the rest of that folder, when you chose "Use currently saved
  settings during sign-in and on secure screens", to a place every account on the computer can read.
  If you ever pressed that button, press it again once after updating, so the old copy is replaced.
  A portable NVDA keeps the login with its own settings, as before.
- The add-on does nothing on the Windows sign-in screen and other secure screens.
- The hidden browser no longer opens a debugging port. The add-on now talks to it over a private pipe
  that only the add-on holds. Before, any program running on the computer could have connected to that
  port and read your chats or sent messages. The hidden browser also closes by itself if NVDA stops
  without closing it. WhatsApp Web in your own browser still uses that browser's remote debugging, as
  before.

- The hidden browser keeps each website in its own sandboxed process again (site isolation). It uses
  somewhat more memory, but a flaw shown through someone's link preview or media can't reach WhatsApp.
- Updates are installed only with GitHub's checksum of the file, and a damaged download is removed.
- Photos, videos, voice messages and documents are checked against WhatsApp's own seal (MAC) before
  they are played, opened or saved, so a damaged or altered file is refused.

Fixed, so nothing goes to the wrong chat or twice:

- A voice note recorded and stopped in one chat could be sent to the next chat opened, after going back
  to the chat list. Leaving a chat now throws its voice note away, as Ctrl+Tab already refused to move
  on with one. A voice note thrown away while it was still stopping can no longer come back and be sent.
- Pressing Enter or Ctrl+Shift+R again before WhatsApp answered sent the message, files or voice note
  twice.
- When files stop sending partway, those already sent are taken off the list, so Enter sends only the
  rest.
- Moving to another chat right after sending no longer clears that chat's draft or reply.
- A chat that failed to load no longer closes another chat opened meanwhile, and More options no longer
  pops up for a chat already left.
- In Archived, Starred, Channels, Communities, Calls and Status, the selection stays on the same item when
  the list updates by itself, so Enter, Delete or the menu act on the item you last heard.
- In groups, mentioning "An" no longer changes "@Andi" into a mention of An.

Steadier:

- NVDA no longer goes quiet for up to half a minute when the add-on's settings or the call's Microphone
  and speaker dialog open while WhatsApp is slow: the devices are listed in the background, and the
  lists fill in when WhatsApp answers.
- When a WhatsApp update breaks one feature, such as reactions or calls, only that feature stops, and
  NVDA says once which ones are off. Before, new messages could be read out twice, or nothing could be
  heard at all without a word why.
- After the add-on is updated, a WhatsApp Web page that stayed open gets the new version's code instead
  of keeping the old one, and a page that reloads is picked up again without failing the next action.
- A connection that fails halfway is closed properly, so trying again works, and the hidden browser is
  no longer started twice.
- Reloading NVDA's plugins right after NVDA starts no longer leaves an extra hidden browser running.
- Pressing NVDA+Shift+W just as WhatsApp starts with NVDA no longer starts it a second time, which could
  wrongly ask to link the phone again. If WhatsApp is still starting, the window opens once it is ready.
- Deleting, starring and sending contacts now wait for WhatsApp, so a failure, such as deleting for
  everyone too late, is said instead of "Deleted".
- Files that are too large to download (over 200 MB) are refused with a clear message, and files whose
  download or upload never finished no longer stay in the hidden browser's memory.
- Only WhatsApp's own page can tell the add-on about messages and calls; another frame inside it can no
  longer make NVDA announce a message that never came.
- Manage group no longer saves an empty description when Save description is pressed before the
  description has loaded; the box waits for it. Closing a dialog before WhatsApp answers no longer
  causes an error.
- In calls, NVDA now says when the microphone, raising your hand or "who is speaking" did not work,
  instead of saying nothing.
- Moving quickly through statuses no longer stops the next voice or video status as it starts.
- A message deleted for everyone, by you or by its sender, now shows as deleted at once, instead of only
  after the chat is opened again.
- Liking a status (Alt+Y) failed with an error, because WhatsApp Web cannot react to a status. It now
  sends a heart as a reply to the status in the poster's chat, as a quick reaction on the phone does, and
  says so. A status can be liked once each time the viewer is open.
- A sticker chosen from the list is the one sent, even if a sticker sent from the phone meanwhile
  changed the order of recent stickers.
- Ctrl+Shift+C in a group now starts a group voice call, as More options and the Calls section do.
- A new link code waits its full time on its own; it is no longer reported as expired because an earlier
  code ran out.
- A call that follows a declined one is no longer announced as "Declined" when it ends.
- A ringtone that starts while another is ending can be stopped again.
- Describing a photo (Alt+P) puts back copied files or pictures on the clipboard afterwards, not only text.
- Emptying About in the profile now says it was not emptied, instead of "Profile saved".

Safer, from a second check of the code:

- In the mode that uses your own browser, a page at a look-alike address such as
  web.whatsapp.com.example could have been taken for WhatsApp. Only web.whatsapp.com itself is now.
- People not in your contacts are named with "~" before the name they chose and "not a contact" after
  it, such as "~Budi (not a contact)", so a stranger can no longer appear as "Mom" or "Bank BCA". The
  words are there because NVDA reads "~" only at its higher punctuation levels. To hear their phone
  number too, such as "+62812… ~Budi (not a contact)", check "Show the phone number of people who are
  not in your contacts" in the settings.
- A photo, video or voice message is no longer read whole before its size is checked, so one pointing at
  a huge file can't make the hidden browser run out of memory.
- A message is never sent twice when WhatsApp reloads while it sends.
- Old Word, Excel and PowerPoint files (.doc, .xls, .ppt) and .rtf files are no longer opened with Enter,
  as they can carry macros; save them with Alt+D. A file that cannot get the mark Windows gives files from
  the internet is not opened either.
- Saving a file over one that is there no longer destroys it when the download fails.
- A leftover hidden browser is closed only when it really is the add-on's, so your own Brave is never
  closed by mistake; folders with [ ] or an apostrophe in their name work.
- Updates are checked and installed one at a time, each in a folder of its own that is removed after.
- Photos, videos and documents opened with Enter no longer pile up in TEMP: they are cleared when the
  add-on starts, on unlink and on uninstall.
- A voice note stops by itself after 30 minutes, and NVDA says so; it can still be sent.

Fixed, from the same check:

- Installing an update again before restarting NVDA deleted the kept WhatsApp login. It now keeps it, and
  WhatsApp waits for NVDA to restart before it opens again.
- A ring or a sound preview stopped while it was still loading no longer plays in full afterwards.
- When the connection is lost, WhatsApp is closed fully or NVDA exits during a call, the call ends in the
  add-on too: the ring stops and NVDA+Alt+A and NVDA+Alt+M no longer act on a call that is gone.
- Escape no longer throws away a recorded voice note; it says to send it or throw it away first.
- Stopping a recording twice no longer says something went wrong, Ctrl+D while the microphone opens throws
  the note away, and listening to your own note no longer starts the next voice message.
- Up Arrow edit and the delete question act only in the chat they were asked in.
- A status stops playing however its viewer is closed, and Alt+P there plays, stops or describes.
- Ctrl+T on two messages at once no longer mixes up their translations.
- Sound previews stop when the settings or a chat's notification dialog close.
- Unlink says when the data could not all be removed, or when WhatsApp could not be told.
- Installing an update no longer leaves NVDA silent for up to 45 seconds.

## [0.4.1]

Translation, closing WhatsApp fully, and fixes for groups. This includes everything from 0.4.0.

- Translate, only when you ask. Ctrl+T on a message reads it in your language; twice shows the
  translation to read line by line. Ctrl+T in the message box puts what you wrote into the language you
  chose, such as English, to check before sending; Ctrl+T again gives back your own words. Both
  languages are chosen in the settings. The text goes to Google Translate only when you press Ctrl+T.
- Close WhatsApp fully with NVDA+Alt+Backspace, or with a button in the add-on's settings. A dialog
  says first what that means: no new messages or calls on this computer, a call going on ends, and you
  stay linked, so NVDA+Shift+W opens WhatsApp again. Close WhatsApp or Cancel. The key can be changed in
  Input Gestures.

Fixed:

- Saving a group's description in Manage group failed, as WhatsApp moved how it is saved.
- People not in your contacts showed as a long hidden number in group participants, group info, poll
  voters, who read a message, reactions and status viewers; they now show their phone number, after
  the people with names.

## [0.4.0]

- Translate, only when you ask. Ctrl+T on a message reads it in your language; twice shows the
  translation to read line by line. Ctrl+T in the message box puts what you wrote into the language you
  chose, such as English, to check before sending; Ctrl+T again gives back your own words. Both
  languages are chosen in the settings. The text goes to Google Translate only when you press Ctrl+T.

Fixed:

- Saving a group's description in Manage group failed, as WhatsApp moved how it is saved.
- People not in your contacts showed as a long hidden number in group participants, group info, poll
  voters, who read a message, reactions and status viewers; they now show their phone number, after
  the people with names.

## [0.3.2]

- Ctrl+/ lists every keyboard shortcut, by section and in WhatsApp's words, as WhatsApp does.
- Voice messages play one after another, as in WhatsApp: when one ends, the voice message right after
  it plays, until a text or anything else comes between. In the messages list the cursor follows, and
  NVDA reads the next one; a setting keeps NVDA quiet. A small sound plays as the next one starts, and
  another when the run is over.

Fixed:

- Muted chats were never shown as muted, their menu offered to mute them again, and new messages in
  muted chats were read out. WhatsApp changed how it marks a muted chat; the add-on now asks WhatsApp.

## [0.3.1]

Fixed:

- Updating the add-on removed the WhatsApp login, so the phone had to be linked again, and the folder of
  your own sounds went with it. Both now stay through updates, starting with this one. Removing the
  add-on still removes them.

## [0.3.0]

Writing as in WhatsApp, your own choice of sounds, and the speaker you want for calls.

Writing messages:

- Messages can have several lines: Shift+Enter starts a new one. Pasting puts in plain text only.
- Ctrl+B, Ctrl+I and Ctrl+Shift+X make text bold, italic or struck through, as in WhatsApp. Formatted
  messages are read without their marks: *Meeting* is read as "Meeting".
- Emoji by name: type : and part of a name, such as :grin, then Left and Right Arrow choose and Enter
  adds. Your recent emoji come first.
- Editing works as in WhatsApp: the message's text goes into the message box, where Enter saves and
  Escape cancels. Up Arrow in the empty message box edits your last message. A message that can no
  longer be edited says why. Edited messages say "edited", also when someone edits one while you read.
- Ctrl+Tab and Ctrl+Shift+Tab in a chat open the next and previous chat of the list. A voice note being
  recorded or not sent yet must be sent or thrown away first, so it never goes to the wrong chat.

Sounds:

- The ring repeats until you answer or decline, as a phone rings, and stops at once when you do.
- Choose the ringtone: the add-on's own, one of Windows' ringtones, none, or a WAV file of yours.
  Personal chats and groups can have WAV files of yours too. Moving through the sounds plays each one,
  and Play plays the chosen one again or stops it.
- Group messages have their own sound at first (Kalimba), so they can be told from personal chats.
- A message in the chat you have open has its own softer sound, as WhatsApp's conversation tone.
- Opening and closing a chat have their own small sounds.
- Your own sounds: WAV files in a folder of yours, named as the add-on's sounds, play instead of them.
  Open the folder from the settings; it lists the names.

Calls and the hidden browser:

- Choose the speaker as well as the microphone, in the settings or with Microphone and speaker in the
  call window. A change takes effect at once, during a call too. Voice notes and statuses play on the
  same speaker.
- The hidden browser uses less memory: two fewer processes, and browser services it doesn't need are
  off. Through long sessions, such as a call all night, it gives memory back every few minutes when
  WhatsApp holds too much, and at the end of every call.

Fixed:

- After NVDA restarted, WhatsApp could fail with "Something went wrong" because the last hidden browser
  was still running; it is now closed first.
- Replies show the message they quote again.
- Volumes changed with F7 and F8 are saved at once, and pressing OK in the add-on's settings no longer
  puts back volumes that F7 and F8 changed while they were open.
- A microphone chosen in the settings is used at once, not only after saving them a second time.
- Alt+R with no message chosen says to choose one in the messages list first.

## [0.2.0]

Almost everything WhatsApp Web does, now in the add-on.

- New sections: **Starred** (Ctrl+5), **Channels** (Ctrl+6), **Communities** (Ctrl+7) and
  **Settings** (Ctrl+8).
- Channels: read posts, react, follow and unfollow, and find new channels.
- Communities: their groups and announcements; join a group or ask to.
- Settings: your profile (name, About, photo), privacy settings and blocked contacts.
- Status: write a text status, post a photo or video, and see who saw your statuses.
- Messages: create polls, pin and unpin, reply privately in groups, see who reacted, send contact
  cards and stickers, and answer or create events.
- Search the messages of every chat (Ctrl+Shift+F); a chat's media, links and documents; pinned
  messages; unread mentions in groups (Ctrl+Shift+M).
- Groups: create one (Ctrl+Shift+N); for admins, name, description, settings, invite link and
  members. Exit a group, block, report, clear or delete a chat, disappearing messages, favorites.
- Group voice calls: start one, or join the one going on; groups with a call say so in the chat list
  and at the top of Calls, where Enter joins. Joining a call you are invited to again answers it.
- In a group call: the participants, who is muted or raised a hand; raise your hand (Ctrl+H), send
  reactions, ask someone to mute, and hear who is speaking (Ctrl+Shift+G). Joins, leaves, raised
  hands and reactions are said with small sounds.
- During a call: NVDA+Alt+M mutes or unmutes from any program, with a sound for each; the WhatsApp
  window shows Return to call and Mute microphone; NVDA says when someone else mutes you.
- Last seen, online, typing and recording now arrive: you are online while the WhatsApp window is in
  front, and offline when you switch away or close it, as with WhatsApp Web.
- Chats with disappearing messages say so, with how long.
- People not in your contacts are named by their contact or phone number, not a long number.
- NVDA says when WhatsApp loses its connection and when it is back.
- Notices and other special messages are read in WhatsApp's words; view-once media says to open it
  on the phone.

Fixed:

- Labels in the new dialogs were read for the wrong boxes.
- When a dialog or a question from NVDA was open, coming back to WhatsApp said "unavailable"; it now
  goes to the open question.
- Menus and call buttons no longer have clashing or extra Alt keys.
- The Open chat button is gone (Enter opens a chat); the Sections list opens with Enter.

## [0.1.0]

The first version.

- Your WhatsApp chats in a window made for NVDA, with WhatsApp Web kept in a hidden browser (Brave,
  Chrome or another Chromium browser) or in your own browser.
- Chats, Status, Calls and Archived sections, with filters for unread chats, groups and favorites.
- Read, write, reply, react, edit, delete, forward, star and copy messages; mentions in groups; polls;
  message info; search in a chat.
- Clear voice notes: stereo, 128 kbps, with the browser's sound processing off.
- Send photos, videos, audio and documents, also by pasting them.
- Select several messages or chats with Shift+arrows and act on them all.
- Status updates that play by themselves; like, reply and download them.
- Voice calls: answer, decline, mute and end from anywhere, and call people from a chat.
- Notifications read out by the add-on, with sounds and rules for each chat.
- Five volumes, changed at once with F6, F7 and F8.
- Updates from the add-on's GitHub page, checked once a day.
