# HUDDLE — product and screen design (binding)

Owner-approved direction: **Option 3 "Chat + Memory"** of the clickable mock-up
`docs/design/huddle-poc.html` (open it, press "3 · Chat + Memory", click everything). The mock-up
defines look, tone, spacing, motion and wording. This document adds every screen, state and rule the
mock-up does not show. Where the two disagree, **this document wins**; say so in the report.

Words in `"double quotes"` are exact on-screen strings. The white-label rule applies: the word "Odoo"
never appears in anything a user can see (HUDDLE_LEDGER R1).

---

## 1. What Huddle is

A private group chat for a small founding team that **keeps the record by itself**. People talk (typed
or spoken) exactly as they would in a messenger. Huddle picks out tasks, dates, decisions and ideas,
shows what it caught, and a person keeps each one with a single tap. Later anyone can open Today,
Calendar or Brief, or ask a question, and get the answer with the messages behind it.

One product, two surfaces, **one code base of screens**:

| Surface | Who | Where | Layout |
|---|---|---|---|
| Phone app | every member | `https://payobook.com/huddle`, saved to the home screen | one column + bottom bar |
| Big screen | every member | the same address on a laptop, **and** a "Huddle" entry inside the Payobook web app for members who have a normal Payobook login | three columns |

The big-screen layout is the same app at a wider width (section 9). It is not a second implementation.

### Owner decisions (2026-12-03)

| # | Decision |
|---|---|
| O1 | Name on the icon, menu and everywhere: **Huddle**. |
| O2 | AI reading is **on**, with two switches: a per-message **"Off the record"** and a per-room **AI on/off** (admin). |
| O3 | **Phone alerts are in the first build.** |
| O4 | Members can be **invited by email**. An invited person gets a login that opens Huddle and nothing else. |
| O5 | Installed on the **payobook** database only. Never on a tenant database. |
| O7 | **English only in the first release.** Other languages (Vietnamese first) come later, so every on-screen string must be translatable from day one; no translation files are shipped now. |
| O9 | **Voice notes: the sound is deleted as soon as it has been written up.** Only the text is kept. |
| O10 | **Payobook administrators keep access.** An administrator can open any room without being invited. |
| O6 | Option 3 behaviours are binding: opens on Chat; captured items are shown and **kept by a person**; Ask is the centre button. |

### The quality bar (owner's words — score yourself against it in the report)

**"Extreme WOW, intuitive, out-of-this-world experience, best in class."** Concretely:

- **Hero moment**: you say "I'll call the bank by Friday", and a card slides in under your own bubble —
  "Task caught · Call the bank · You · Fri 4 Dec · Keep". One tap and the ring on Today moves.
- **Zero dead ends**: every state in section 11 is designed; every failure names its reason and the next step.
- **Plain words** on every label, toast and summary. No code vocabulary, no ids.
- **Motion with purpose**: new bubble pops in (280 ms), capture card follows 150 ms later, sheets slide
  up (320 ms), rings and bars animate to their new value (700 ms). Nothing else moves. Respect
  `prefers-reduced-motion` (no transforms, instant values).
- **Concise**: a tile is a short title + one line of about 8 words. No paragraphs on a working screen.
- Measured against the best consumer messenger, not against a stock back-office form.

---

## 2. Visual system

Copy the mock-up's CSS values exactly. Summary:

- Colours: primary indigo `#5A4BB0` (hover `#4A3D96`, soft `#EDEAF8`, light `#CBC2EE`, dark `#241F52`);
  ink `#1E1B2E`; muted `#64748B`; line `#E2E8F0`; canvas `#F4F5FB`; cards white. Semantic: green
  `#2E7D4F`/`#E6F3EB` (done), blue `#2563EB`/`#E5EDFD` (task), amber `#B45309`/`#FDF1DD` (date, warning),
  rose `#DC2668`/`#FCE7EF` (late, recording, error).
- **No gradients, no emoji.** Icons are Lucide outline SVG, 2 px stroke (the mock-up's inline sprite lists
  every icon needed; add from Lucide when a new one is required).
- One solid primary button per view; everything else outline or ghost. Danger = rose text.
- Radius: cards 16, hero 18, bubbles 16 (5 on the tail corner), chips 99, buttons 10–11.
- Type: headings Manrope 700 (fallback Inter, system); body Inter 14/1.45; chat text 13.5–15 depending on
  width; **inputs 16 px on phones** (iOS zooms the page below 16).
- Member colours: each member gets a fixed colour from this ring in join order — `#5A4BB0`, `#2563EB`,
  `#2E7D4F`, `#B45309`, `#DC2668`, `#0F766E`, `#7C3AED`, `#475569` — used for the avatar circle and that
  member's progress bar. Avatar = photo if the login has one, else the first initial on the colour.
- Phone chrome: `100dvh`, safe-area padding top and bottom, no browser scrollbars inside the app, pull
  down on Chat loads older messages.

---

## 3. The bottom bar (phone)

Five places. Left to right: **Chat**, **Today**, **Ask** (round raised centre button, sparkles icon, no
label), **Calendar**, **Brief**.

- The current place is indigo; others `#94A3B8`.
- Chat shows a rose count of unread messages when you are elsewhere. Today shows a rose count of
  *your open tasks + items waiting for your yes*.
- The bar hides while the keyboard is open on Chat.

---

## 4. Chat

### 4.1 Header
Member avatars (max 3, then "+2"), room name, and under it `"4 members · private"` with a lock icon.
Tapping the header opens **Room** (section 10). When a meeting is running the sub-line becomes
`"Meeting running · 12 min"` in rose and a `"End meeting"` outline button sits on the right.

### 4.2 "Catch me up" card
Shown at the top of Chat when anything changed since the member last had Chat open **and** at least
two hours have passed. One line: `"Since Tuesday: 1 decision · 1 task for you · 1 date"` (only the
non-zero parts; the day word is "this morning", "yesterday", a weekday, or a date beyond 6 days).
Tap → a short sheet titled `"Since Tuesday"` listing, in this order: decisions agreed or replaced, tasks
given to you, dates set or moved, tasks now late, votes waiting for you. Each row opens its item.
One button: `"Got it"` — closes the sheet and hides the card until there is something new. Built from
the records, not from AI (works with AI off).

### 4.3 Messages
- Day separators: `"Today"`, `"Yesterday"`, then `"Mon 30 Nov"`.
- Other people: avatar, name above the first bubble of a run, white bubble. You: indigo bubble, right.
  Time shows on tap (and always on the big screen, on hover).
- **Reply**: swipe a bubble right (phone) or hover → reply icon (big screen). The reply shows a
  one-line quote of the original above its text; tapping the quote scrolls to and flashes the original.
- **Long-press / right-click menu** on any message: `"Reply"`, `"Make a task"`, `"Make a date"`,
  `"Make a decision"`, `"Park as an idea"`, `"Copy"`; on your own message also `"Remove"` (and `"Edit"` for
  15 minutes after sending). A removed message stays as a grey line `"Message removed"`. An edited
  message shows `"edited"` beside the time and is read again by the AI.
- **Photos and files**: paperclip in the composer. Photos show as a rounded thumbnail (tap = full
  screen); other files as a chip with name and size. Limit 15 MB each. The AI never reads attachments.
- **System lines** (small, grey, centred, no bubble) tell the story of changes made outside a message:
  `"Leo moved “Register the company” to Sat 12 Dec"`, `"Sara joined"`, `"Maya started a meeting"`,
  `"AI reading was switched off by Maya"`.
- **Off the record** messages carry a small lock tag `"Off the record"` under the bubble.

### 4.4 Capture — the heart of the product
After a message is sent, Huddle reads it (with the last few messages for context) and may attach
**one or more captures** under the bubble. A capture is always one of:

| Kind | Chip colour | Card heading | Card line example |
|---|---|---|---|
| Task | blue | `"Task caught"` | `Call the bank · You · Fri 4 Dec` |
| Date | amber | `"Date caught"` | `Investor call · Fri 4 Dec, 10:00` |
| Decision | indigo | `"Decision caught"` | `Pilot starts 15 Dec with 5 customers` |
| Done | green | `"Marked done"` | `Pricing page draft` |
| Idea | rose | `"Idea caught"` | `Referral reward for pilot customers` |
| Brief | indigo | `"Change to the vision"` / `"Change to the strategy"` | the new wording |

**The card** (waiting for a yes): heading, the line, and `"Keep"` (solid) · `"Change"` (outline) ·
`"Not needed"` (outline). Any member may answer; the first answer wins and everyone sees it.

- `"Keep"` → the card collapses into a chip (`Task · Call the bank · You · Fri 4 Dec`) with a brief green
  tick; the item now exists. Tapping the chip later opens the item.
- `"Change"` → a small sheet with only that kind's fields (section 6), pre-filled, button `"Keep"`.
- `"Not needed"` → grey struck-through chip `"Task not kept"`. Tapping it offers `"Keep after all"`.
- A card nobody answers stays, and is also listed on Today under `"Waiting for a yes"`. After 14 days
  it turns into the grey `"not kept"` chip by itself.

**When the day is unclear** ("next week", "end of the month", "soon"): the card line shows
`"Call the bank · You · which day?"` and `"Keep"` is replaced by `"Pick a day"` (opens the date picker;
`"No date"` is allowed for tasks, not for dates).

**Done — two cases.** If the person who owns the task says it is done, it is marked done **at once**:
green chip `"Marked done · Pricing page draft"` with `"Undo"` beside it for the rest of that day. If
someone else says it, it is a normal card: `"Mark Arjun’s task done? · Investor deck, version 2"`.

**Going against an agreed decision.** If a message would change something already agreed, an amber
card appears instead: heading `"This would change a decision"`, line
`"Pilot starts 15 Dec — agreed on 28 Nov by all four."`, buttons `"Put it to a vote"` (solid) ·
`"Just thinking aloud"` (outline; removes the card). Votes are section 6.4.

**What the AI must never do** (HUDDLE_LEDGER R4): create, change or delete a task, date, decision,
idea or the brief without a person's tap — the single exception is the owner saying their own task is done.

### 4.5 Composer
Left to right: paperclip, text box (`"Message the room"`), **lock** toggle, **microphone**, **send**.
- Lock off (default): outline lock. Lock on: solid rose lock, the box gets a rose outline and the
  placeholder reads `"Off the record — not read by AI"`. It resets to off after each send.
- Empty box → the send button is replaced by a bigger microphone. Text present → send.
- Enter sends on the big screen (Shift+Enter = new line). On phones Enter makes a new line.
- When AI reading is off for the room, the lock is hidden and a quiet line sits above the composer:
  `"AI reading is off for this room"`.

### 4.6 Voice notes
- **Tap** the microphone: recording starts; the composer becomes a rose bar with a blinking dot, a
  live level meter, the running time, `"Cancel"` on the left and a round tick on the right. Tap the tick
  to send. **Hold** the microphone: same, release to send, slide left to cancel. Limit 3 minutes; at
  2:50 the time turns rose; at 3:00 it stops and sends.
- First tap ever: the browser asks for the microphone. **No consent card of ours** (standing owner ruling).
  If the browser refuses: toast `"Microphone is blocked. Allow it in your browser settings."`
- The bubble appears at once: play button, waveform, length. Under it `"Writing it up…"` with a shimmer.
  The note can be played only during this short time.
- **Once written up, the sound is deleted for good (O9).** The bubble becomes a text bubble with a small
  microphone tag `"Voice note · 0:24"` above the words. No play button, no waveform.
- When ready: the text appears under the waveform. If the note was not in English, the English text
  shows first with a line `"Spoken in Hindi ·"` + link `"Show original"` / `"Show English"`. Each member can
  set **"Show voice notes in"**: `"English"` (default) or `"The language spoken"` (Room › You).
- Captures work on the written text exactly as for a typed message.
- Play (only while the sound still exists): tap; tap the waveform to seek.
- Could not be written up: `"Couldn’t write this up."` + link `"Try again"`. The sound is kept, and stays
  playable, until a write-up succeeds — it is never deleted before there is text to replace it.
- If a write-up returns zero words, show “Nothing to write up”, “Try again” and when the sound expires. Keep playback for 72 hours from the first empty result. A successful retry replaces the sound with text immediately. Once the time is up, show “Recording expired” and remove playback and retry.
- Off the record + voice, or AI reading off: **nothing is sent for writing up**, so the sound is the only
  record and is kept and playable. The bubble says `"Off the record — not written up"` /
  `"AI reading is off — not written up"`.

### 4.7 Typed messages in another language
Under a typed message that is not in English: link `"Show in English"` (fetched on first tap, then
remembered). Capture reads the original in any language; the captured item's words are written in English.

### 4.8 Sending states
Sending: bubble at 60 % opacity with a small clock. No connection: stays in place with
`"Waiting to send"`; goes by itself when the connection returns (section 11). Failed for another
reason: rose `"Not sent · Try again"`.

---

## 5. Today

Top: `"Good morning"` / `"Good afternoon"` / `"Good evening"`, and the date `"Thursday 3 December"`.

1. **Hero** (soft indigo card): progress ring = share of all tasks that are done; beside it
   `"2 open for you"` (or `"You are all clear"`), and a second line built from: `"1 task late in the team"`,
   `"next date tomorrow"`.
2. **`"Waiting for a yes"`** (only if any): the unanswered capture cards, newest first, with the same three buttons.
3. **`"Yours"`**: your open tasks, late first then by due date. Tick to finish (animates, ring moves, a
   system line is added to Chat). Empty: `"Nothing open. Enjoy it."`
4. **`"Next dates"`** + link `"All"` (→ Calendar): the next two.
5. **`"Goals"`**: one bar per goal — name, `"2 of 4"`, bar. Tap → that goal's tasks. If no goals exist:
   one quiet row `"Group tasks under a goal"` → opens Brief › Goals.
6. **`"Who is on track"`**: one bar per member in their colour — `"Arjun · 0 of 2 done"`; a rose dot if they have a late task.
7. Link at the bottom: `"All tasks"` → the Tasks list (chips `"Open"` · `"Mine"` · `"Late"` · `"Done"`; `+` to add by hand).

---

## 6. The things Huddle keeps

Every item remembers the message it came from. Its detail sheet always has a row
`"From the chat"` showing that message's first line, author and day; tapping it jumps to the message in
Chat and flashes it. Items added by hand show `"Added by Maya on 3 Dec"`.

Every change to an item writes a system line in Chat (4.3), so the chat stays the one true story.

### 6.1 Task
Fields: **What** (one line, required) · **Who** (one member, required; default the speaker) · **By when**
(a day, optional) · **Goal** (optional). States: open, done. *Late* = open and the day has passed.
Detail sheet: tick, the four fields (tap to change), `"From the chat"`, `"Remove"` (rose text, asks
`"Remove this task?"` · `"Remove"` / `"Keep it"`).

### 6.2 Date
Fields: **What** · **Day** (required) · **Time** (optional) · **Who is going** (members, default everyone) ·
**Note** (optional, one line). Past dates stay in the calendar, greyed.

### 6.3 Decision
Fields: **What was decided** (one or two sentences) · **Agreed by** (members who tapped `"Agree"`).
- When kept, the person who kept it and the author of the message count as agreed. Others see the
  decision in Chat with an `"Agree"` button until they tap it. The line reads `"28 Nov · all four agreed"`
  or `"20 Nov · 3 of 4 agreed"`.
- States: **Agreed**, **Replaced** (kept, struck through, linked to what replaced it).
- A decision is never edited. To change it, replace it (by hand: `"Replace this decision"`; or through a vote).

### 6.4 Vote
Started from the amber card or from a decision's sheet (`"Put a change to a vote"`). One question, written
by Huddle from the message (editable before posting): `"Move the pilot to January?"`.
- A vote card appears in Chat for everyone: the question, `"Yes"` / `"No"`, a bar, `"1 of 4 answered"`.
- It closes when everyone has answered or after 48 hours. **More than half of all members saying Yes
  passes it**; anything else leaves the decision as it was.
- Passed: the old decision becomes Replaced, a new decision is recorded with the people who said Yes,
  system line `"Decided: pilot moves to January (3 of 4)"`. Not passed: `"No change: pilot stays 15 Dec"`.
- You can change your answer until it closes.

### 6.5 Goal
Fields: **Name** · **Target day** (optional). Managed in Brief › Goals. A goal's bar = its done tasks over
all its tasks. Removing a goal leaves its tasks with no goal.

### 6.6 Idea (parking lot)
Fields: **What** · who said it · day. Actions: `"Make it a task"`, `"Drop"`.

### 6.7 Vision and strategy
- **Vision**: one statement (max 200 characters).
- **Strategy**: up to 7 points, each a title + one line.
- Changed with the pencil, or by keeping a `"Change to the vision"` capture.
- Every wording is kept. Under each: `"Reworded twice · last on 20 Nov"`; tap → the history list with who and when.

### 6.8 Minutes
Three kinds, all in one list on Brief:
- **Weekly** — written by itself every Sunday at 20:00 room time for Monday-to-Sunday; the current
  week shows as `"Being written"` and is always up to date when opened.
- **Meeting** — written when a meeting ends (6.9).
- **On request** — `"Write minutes now"` for any from/to days.

A minutes page: title (`"Week of 30 Nov"` / `"Meeting · Thu 3 Dec, 14:00–14:40"`), who took part, a short
summary paragraph (3–5 sentences, written by AI; left out if AI is off), then sections **Decided**,
**Done**, **New tasks**, **Dates set**, **Still open**, **Ideas parked** — each row opens its item. Sections
with nothing are left out. Buttons: `"Copy as text"`, `"Share"` (the phone's share sheet where available).

### 6.9 Meeting
`"Start a meeting"` (Room, or the `+` menu on the big screen). While it runs, Chat's header shows
the timer and everything said belongs to the meeting. `"End meeting"` → its minutes are written and
posted in Chat as a card `"Minutes are ready"` → opens the page. A meeting left running ends by itself
after 4 hours. One meeting at a time.

---

## 7. Calendar

Month grid (Monday first), today as a solid indigo circle, days with a date in amber. Swipe or arrows
change month. Tap a day → that day's items below the grid. Under the grid: `"Coming up"`, the next
dates as rows (amber day tile, what, `"Fri · 10:00 · Arjun leads"`). A switch `"Show task days too"` adds
open tasks' due days as small blue dots. `+` adds a date by hand. Empty month: `"No dates this month."`

---

## 8. Ask

Title `"Ask"`, sub-line `"Answers come only from what this room has said"`.
A text box (`"Ask about decisions, tasks, dates…"`) with a microphone (speak the question), and four
starters: `"What did we decide on pricing?"` (built from the latest decision's subject),
`"What is still open for me?"`, `"What is coming up in the next two weeks?"`, `"Sum up this week"`.

- While thinking: the question, then three pulsing dots.
- The answer: short plain sentences, then **source chips** (`"Leo · 24 Nov"`, `"Minutes · week of 23 Nov"`,
  `"Decision · 28 Nov"`). Tapping a chip opens that message or item.
- Nothing found: `"I can’t find that in this room."` + `"Try asking it another way."` Never a guess.
- Earlier questions from this visit stay above, newest at the bottom. They are private to the person
  who asked and are not kept after the app is closed.
- AI off for the room: the page shows `"Ask needs AI reading. An admin can switch it on in Room."`
- Off-the-record messages are never used for an answer.

---

## 9. Brief

One scrolling page: **Vision** (hero card) · **Strategy** · **Goals** · **Decisions** (agreed first, then a
fold `"Replaced (2)"`) · **Minutes** · **Parking lot**. Each section header has `+` or a pencil where adding
makes sense. Empty sections show one inviting line, e.g. `"No vision yet. Say it in the chat, or write it here."`

---

## 10. Big screen (three columns, width ≥ 1024 px)

Exactly the frame at the bottom of the mock-up's Option 3 page.

- **Left (190 px)**: Chat · Today · Tasks · Calendar · Decisions · Vision and strategy · Minutes · Ask.
  Current = solid indigo. Unread and to-do counts as on the phone.
- **Middle**: the chosen section. Chat is the default. Decisions / Vision and strategy / Minutes are
  the matching parts of Brief, each as its own page.
- **Right (330 px)** — always visible, updates live: hero ring `"4 of 10 tasks done"` · two figures
  (`"Decisions this month"`, `"Voice notes written up"`) · **Goals** bars · **Who is on track** bars ·
  **Coming up** (next three dates). Clicking any row opens it in the middle.
- 640–1023 px: two columns (the right column moves under a `"Numbers"` button). Below 640: the phone layout.
- Inside the Payobook web app the same three columns sit to the right of Payobook's own side rail; the
  rail gets one entry, `"Huddle"` (chat-bubble icon), shown to members and to Payobook administrators.

---

## 11. Room (settings — everything an admin could need, on screen)

Opened from the Chat header. Sections:

- **Members**: rows with avatar, name, `"Admin"` tag, and for admins a `⋯` menu (`"Make admin"` /
  `"Remove from room"`). Button `"Add someone"` → sheet with **Name** and **Email** →
  `"Send invite"`. Result row: `"Invite sent to sara@…"` with `"Copy invite link"` and `"Send again"`. If the
  email already has a Payobook login the sheet says `"Sara already has a login — add her?"` · `"Add"`.
  A removed member loses access at once; their past messages stay.
- **You**: `"Alerts on this phone"` switch (section 12) · `"Alert me about"`: `"Everything"` / `"Only what
  involves me"` (default) / `"Nothing"` · `"Show voice notes in"` (4.6) · `"Add Huddle to your home screen"` (13).
- **Room** (admins): name · time zone · `"AI reading"` switch with the line `"Lets Huddle catch tasks, dates
  and decisions, write up voice notes and minutes, and answer questions."` Turning it off asks
  `"Switch AI reading off for everyone?"`.
- **Meeting**: `"Start a meeting"` / `"End meeting"`.
- **Leave**: `"Leave this room"` (the last admin cannot leave: `"Make someone else an admin first."`).

More than one room: the data allows it; the first build shows a single room. If a member belongs to
several, the Chat header's room name becomes a switcher. Creating a second room is an admin action
under Room › `"New room"`.

---

## 12. Alerts

Asked for **only after a tap** on `"Alerts on this phone"` or on the one-time card shown on the second
visit: `"Get a buzz when the team posts?"` · `"Turn on alerts"` / `"Not now"`.

| Event | Who is alerted (default "Only what involves me") | Text |
|---|---|---|
| New message | everyone except the author — **only under "Everything"** | `Leo: Registration papers go in by the 10th…` |
| You are named in a message | you | `Leo mentioned you: …` |
| A task is given to you | you | `New task for you: Call the bank · Fri 4 Dec` |
| A vote starts | everyone | `Vote: Move the pilot to January?` |
| A decision is kept | everyone | `Decided: Pilot starts 15 Dec` |
| A date is tomorrow (09:00 room time) | those going | `Tomorrow 10:00: Investor call` |
| Your task is due today (09:00) / became late (09:00 next day) | you | `Due today: Pricing page draft` |
| Minutes are ready | everyone | `Minutes are ready: Week of 30 Nov` |

- Messages arriving within 60 seconds are bundled into one alert (`"3 new messages in Huddle"`).
- No alert for your own actions. No alert while you have Chat open and visible.
- Off-the-record messages alert as `"Leo sent a message"` with no content.
- Tapping an alert opens the app on the message or item.
- iPhone note shown under the switch when not installed: `"On iPhone, add Huddle to your home screen first."`
- Browser refused: `"Alerts are blocked for this site. Allow them in your phone settings."`

---

## 13. Getting it onto the phone

- Android / desktop Chrome: when the browser offers install, show a card once on Today:
  `"Put Huddle on your home screen"` · `"Install"` / `"Later"`.
- iPhone Safari: the same card, button `"Show me how"` → a sheet with two pictured steps:
  `"1  Tap Share"`, `"2  Tap Add to Home Screen"`.
- Icon: white chat bubble on a solid `#5A4BB0` rounded square. Name `"Huddle"`. Opens full screen with
  no address bar, splash = icon on `#F4F5FB`.
- Signed out: Payobook's normal sign-in page, then straight back to where you were going.

---

## 14. Every state (zero dead ends)

| Situation | What the person sees |
|---|---|
| First ever open, empty room | Chat shows a centred card: chat-bubble badge, `"This is your Huddle"`, `"Talk as usual. I’ll keep the tasks, dates and decisions."`, and three example lines that fill the box when tapped. Today/Calendar/Brief show their inviting empty lines. |
| Loading | Skeleton bubbles / rows (grey blocks), never a spinner on a blank page. A cached copy of the last view shows instantly on reopen. |
| No connection | Thin amber strip under the header: `"No connection — showing what was saved"`. Typing still works (4.8). Ask, voice write-up and Keep show `"Needs a connection"`. |
| Back online | The strip turns green `"Back online"` for 2 seconds; waiting messages go; lists refresh. |
| AI reading off | 4.5 line; no cards; voice notes are not written up (`"AI reading is off — not written up"`); Ask and the summary paragraph are replaced as in 8 and 6.8; everything by hand still works. |
| AI is slow or failed on a message | Nothing is shown (no error on the bubble). The message is retried in the background. Long-press always offers `"Make a task"` etc. |
| Daily AI limit reached | One quiet line above the composer: `"Huddle is resting its AI until tomorrow. Chat still works."` |
| A Payobook administrator who is not a member (O10) | Full page: chat-bubble badge, the room's name, `"You’re a Payobook administrator"`, `"Join to read and take part. The room will see that you joined."`, button `"Join this room"`. Joining adds them as an admin of the room and writes the system line `"Maya joined as a Payobook administrator"`. With several rooms: one row per room, each with `"Join"`. |
| Not a member and not an administrator | Full page: lock badge, `"This room is private"`, `"Ask an admin to add you."`, button `"Back to Payobook"`. |
| Removed while using it | Next action shows the same page. |
| Two people answer a card at once | First wins; the second sees it already answered, with `"Kept by Leo"`. No error. |
| Item was removed | Tapping a chip for it shows `"This task was removed."` |
| File too big / wrong type | `"That file is over 15 MB."` / `"That type of file can’t be sent."` |
| Voice note too short (< 1 s) | Discarded silently. |
| Session ended | Sign-in page, then back to the same place. Unsent text is kept. |
| 500+ messages | Loads the newest 50; older load in pages of 50 on pull-down with a small `"Loading earlier…"` line. `"Jump to latest"` pill when scrolled up and something new arrives. |

---

## 15. Words

- Buttons are verbs: `"Keep"`, `"Change"`, `"Not needed"`, `"Send invite"`, `"Put it to a vote"`.
- Never: capture, entity, extraction, record, proposal, model, transcript, token, sync, cache, PWA.
  Say: caught, kept, written up, home screen, saved.
- Days: `"Today"`, `"Tomorrow"`, `"Fri 4 Dec"`; with time `"Fri 4 Dec, 10:00"`; other years add the year.
- People: `"You"` for the reader, first names for others.
- Numbers of people agreeing: `"all four agreed"`, `"3 of 4 agreed"`.
