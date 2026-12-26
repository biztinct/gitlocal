# LEAVEPOLICY — design of record

**What:** the Leave policies screens, rebuilt as a Guided Studio (three columns).
**Standard:** `docs/design/GUIDED_STUDIO_STANDARD.md` (binding; this document applies it).
**Prototype:** `docs/design/leave-policy-studio-poc.html` (open in a browser; the four "Open as" buttons at the top
show the list, a change in progress, a live policy, a brand-new policy).
**Facts:** `LEAVEPOLICY_FACTS.md` (F-numbers). **Build:** `LEAVEPOLICY_BUILD_HANDOVER.md`. **Rules:** `LEAVEPOLICY_LEDGER.md`.

Where this document and the prototype differ, **this document wins** (section 15 lists the known differences).

Quality bar (owner's words, binding): **"extreme WOW, intuitive, out-of-this-world experience, best in class."**
Hero moment of this screen: **the "Try it" card** — HR moves a joining date and watches the months light up and the
days change, before anything is published.

---

## 1. The idea in one paragraph

Today "Leave policies" on the Kinds of leave screen opens a stock card list titled "Absence Policy Editions", and
each card opens a stock form with five tabs (Annual balance, Rules, Overtime, Workflow, How calculation works) full
of internal words: edition, source reference, exit divisor, payroll treatment, funding. Replace both with (a) a
quiet **Leave policies** list, one row per country policy, and (b) a **policy studio**: eight steps down a left
rail, one decision per step in the middle, and on the right the policy building itself plus a worked example HR
can play with. The same studio, locked, is how a live policy is looked at. What a policy *does* (the model, its
checks, the frozen-once-live rule, postings, payroll) does not change at all.

## 2. Vocabulary (binding — screen words on the left are the only ones a user sees)

| On screen | In the code | Notes |
|---|---|---|
| Leave policy | `pb.leave.policy.edition` (one row = one version of one policy) | never "absence policy", never "edition" |
| Version | an edition | used only in "start a new version" |
| Draft | `state = draft` | |
| Live | `state = published`, started, not ended | chip "Live since 1 Dec 2026" |
| Starts 1 Jan 2027 | published, `effective_from` in the future | chip, indigo |
| Ended 31 Dec 2026 | published, `effective_to` in the past | chip, grey; hidden from the list by default |
| Publish | `action_publish` | |
| Change from a date | `action_new_edition` + a start date | never "Create next edition" |
| Starts on / Ends on | `effective_from` / `effective_to` | |
| The written policy this follows → Document | `source_reference` | required by the model |
| Date on the document | `source_effective_date` | |
| Full-time people only | `full_time_only` | |
| Days of annual leave in a full year | `annual_days` | |
| Someone who joins part-way through the year gets | `joiner_proration` | choices in 6.2 |
| Cutoff day of the month | `month_cutoff` | |
| How many unused days move into next year | `carry_basis` + `carry_cap` | |
| Most days anyone can start a year with | `opening_cap` | "0 = no limit" |
| The month they leave counts as | `exit_proration` | |
| A day of pay = monthly pay ÷ | `exit_divisor` | |
| Most days paid out | `exit_cashout_cap` | |
| Kind of leave (a line in step 5) | `pb.leave.policy.rule` | matches the "Kinds of leave" screen |
| How many / Counted in / Limit applies | `quantity` / `counting` / `limit_period` | "0 = no limit" |
| Most days in one request | `max_request_days` | "0 = no limit" |
| Doctor's note after … days | `medical_after_days` | "0 = never" |
| Proof of the event needed | `event_evidence_required` | |
| Pay: Paid / Part paid / Unpaid / Decide later | `pay_treatment` paid / partial / unpaid / unconfigured | |
| Who pays: The company / An outside benefit / Both | `pay_funding` employer / external / mixed (`none` is set for Unpaid, `unconfigured` for Decide later) | |
| Share of pay kept (%) | `paid_fraction` × 100 | only for Part paid |
| Company's share (%) | `employer_paid_fraction` × 100 | only for Both |
| Open question | `review_reason` | "requests of this kind wait for HR while this is filled in" |
| Page in the document | `source_pages` | inside the fold "More" of a line |
| Cap overtime hours | `overtime_policy_enabled` | |
| Most hours a month / a year | `overtime_monthly_limit` / `overtime_annual_limit` | |
| Who allowed 300 hours | `overtime_extended_limit_authority` | |
| Email and leave form / In Payobook | `workflow_mode` email_form / portal | |
| Who agreed to drop the email and form | `workflow_authority_ref` | |
| Notes for HR | `interpretation_notes` | |
| Pay to decide | treatment or funding `unconfigured` | same words as the Kinds of leave screen |

Category names shown to users (the model's labels are kept in the database; these are the screen labels):

| key | On screen | key | On screen |
|---|---|---|---|
| annual | Annual leave | bereavement | Bereavement |
| wellness | Sick leave | marriage | Marriage |
| hospitalization | Hospital stay | menstrual | Menstrual |
| maternity | Maternity | child_marriage | Child's marriage |
| paternity | Paternity | family_death | Death in the family |
| miscarriage | Miscarriage | household_death | Death in the household |
| adoption | Adoption | baptism | Child's baptism or khitan |
| childcare | Childcare | surrogacy | Surrogacy |
| unpaid | Unpaid leave | | |

The policy **code** (`code`, the family key such as `RIZE_TIMEOFF`) is never shown. A new policy gets one made for
it (ledger A3); a new version inherits it.

## 3. The list — "Leave policies"

Not a studio (it is a list; standard section 1). One page, max width 1080px, centred.

- Top bar: breadcrumb `Time off › Leave policies`; on the right an outline **Kinds of leave** button (back to the
  screen the person came from).
- Heading "Leave policies", one line under it: "The rules behind each country's leave: how many days, what carries
  over, what is paid." Primary button **Add a policy** (plus icon).
- One card holding one row per **policy** (family = same code + company + country), not per version. A row shows:
  a 40px tile with the 2-letter country code · name (display face) with "Country · N people" under it ·
  "Yearly leave / 20 days" · "Live since / 1 Dec 2026" (or "Not live yet") · chips · a chevron.
- Which version a row stands for: the live one; else the one that starts next; else the newest draft.
- Chips, in this order, only those that apply: `Live` (green) · `Starts 1 Jan 2027` (indigo) · `Draft` (grey) · `Change drafted for 1 Jan 2027` (indigo; a draft exists beside the live one) ·
  `N kinds need a pay decision` (amber) · `Ended 31 Dec 2026` (grey).
- Clicking a row opens the studio: on the draft if there is one ("Change drafted…" or a pure draft), otherwise on
  the live version, locked. When a row has both, the locked live view's top bar shows "Open the draft".
- Under the card one hint line: "A live policy is locked. To change one, open it and press **Change from a date**.
  The old rules stay for requests made before that date."
- A quiet link row at the very bottom, visible to leave administrators only: "Also here: **Year opening** ·
  **Grant or check one person** · **Balance postings** · **Final leave pay-outs**" (the four existing screens,
  unchanged apart from these names; facts F78–F82. Today they have no way in from any Payobook screen).
- Ended policies are hidden; a "Show ended (n)" switch on the right of the heading shows them.
- **Empty state:** an illustration-free card: "No leave policy yet", one line "A policy sets the yearly days, what
  carries over and what is paid when someone leaves.", primary **Add a policy**.
- **Not allowed:** a person without the leave administrator role sees the list and the locked studio only; no Add,
  no Change, no Publish.

## 4. The studio shell

Exactly the standard's anatomy (standard section 2), with these fillings.

**Top bar.** `← Back to Leave policies` · `Time off › Leave policies › <name>` · chip (`Draft` grey-indigo, or
`Live since <date>` green, or `Starts <date>` indigo) · spacer · `✓ Saved` · `N of 8 steps done` + meter ·
`Skip to the end`. Locked mode: instead of Saved/meter/Skip, ONE primary **Change from a date** (pencil icon); if a
draft of the next version already exists the primary reads **Open the draft**.

**Rail.**

| # | Group | Title | Live status line (examples) | Done when | Amber when |
|---|---|---|---|---|---|
| 1 | Required | Who it covers | `India, from 1 Jan 2027` · before: `Country and start date` | name, country, start, document filled | visited and any missing |
| 2 | Required | Yearly leave | `20 days · half-month rule` | yearly days > 0 | yearly days = 0 |
| 3 | Required | Unused days | `8 days per year of service` / `Up to 8 days carried` | visited | start-of-year limit below yearly days |
| 4 | Required | When someone leaves | `Paid up to 60 days` | divisor > 0 | divisor ≤ 0 |
| 5 | Required | Other kinds of leave | `10 kinds · 6 need a pay decision` / `10 kinds, all decided` / `None yet` | ≥ 1 kind and none undecided | any undecided, or none |
| 6 | Optional, with defaults | Overtime limits | `Off` / `40 h a month · 200 h a year` | valid | 300 h without "who allowed" |
| 7 | Optional, with defaults | How people ask | `Email and leave form` / `In Payobook` | valid | In Payobook without "who agreed" |
| 8 | Finish | Check and publish | `2 things to look at` / `Everything is ready` | never (it is the action) | — |

"N of 8 steps done" counts steps 1–7 that are done (so the most before publishing is 7 of 8; publishing is the 8th).
Step 5 with undecided pay shows amber and does not count as done, **but does not block publishing** (section 10).

**Side card 1 — "THE POLICY SO FAR"** (locked mode: "LIVE POLICY"). Ring with the 2-letter country code; fills by
steps done ÷ 7 (locked: full). Name ("New policy" when empty); sub line `Company · Country`. Facts:

| Label | Value |
|---|---|
| Starts | `1 Jan 2027` / grey `Not set` |
| Covers | `84 people, full-time` (people whose record points at this policy; ledger A4) |
| Yearly leave | `20 days` |
| New joiner | `Half-month rule` |
| Carried over | `8 per year of service` / `up to 8` |
| On leaving | `paid up to 60 days` |

Then label `READY TO GO LIVE` (locked: `HEALTH`) and three lines: kinds of leave (tick / rose "No kinds of leave
yet") · pay decisions (tick "Every kind has a pay decision" / amber "6 kinds wait for a pay decision") · sums (tick
"Joiners and leavers are worked out" / amber "Some sums are left to HR").

**Side card 2 — "TRY IT"** (dark). Which example shows:

| Current step | Title | Inputs | Picture | Big line | Working rows |
|---|---|---|---|---|---|
| 1, 2, 7, 8 | Try it · A new joiner | Joins on (date) | 12-month strip, earned part of each month lit green | `15.83 days` + "of annual leave in 2027, joining 20 Mar 2027" | — |
| 3 | Try it · At the end of the year | Days left on 31 Dec (number) · Year of service (slider 1–6) | split bar carried (green) / lost (rose) | `14 carried, 0 lost` + "Year 3 of service: the limit is 24 days" | Starts next year with · 34 days |
| 4 | Try it · Someone who leaves | Last day (date) · Days taken this year · Monthly pay | 12-month strip, earned months lit | `₹21,000` + "paid for 10.5 unused days" | Earned this year · Carried in · Taken · A day of pay · (Days to pay back, if any) |
| 5 | Try it · A request | Asks for (slider 1–20 days) of the open line (or the first line) | — | `Within the limits` / `Over the limit` + "5 days of sick leave" | Limit · Doctor's note · Proof of event · Pay. A fixed foot line: "A real request is also checked against what the person has already taken." |
| 6 | Try it · A busy month | Overtime this month (slider 0–60 h) | bar: within cap green / over cap rose | `38 h can be paid` / `5 h over the cap` | Cap: 40 h a month / No cap is set |

Rules for the example (binding):
- The numbers come from the server method `studio_example` (handover 3.4), which runs **the same sums** the
  postings use, on the draft's current values, and saves nothing. Called 250 ms after the last keystroke on either
  side; while waiting, the old result stays, dimmed.
- When the policy leaves the sum to HR (joining rule or leaving rule "HR decides each time", or "Whole months only"
  with a start that is not the 1st), the big line is **"HR decides"** with one line why, and that month is hatched
  amber on the strip. Never a made-up number.
- Money in the leaving example uses the company's currency. The example year is the policy's start year.
- The example never mentions a real person and never writes anything.

**Stage footer.** Ghost `← Back` (not on step 1) · primary `Save and continue →` (locked mode: `Next →`, outline).
Step 8 has no continue; its primary is **Publish**.

## 5. Step 1 — Who it covers

Heading: **Who does this policy cover, and from when?** Lead: "One policy per country. People keep the rules that
were live on the day they asked."

1. Card, three fields in a row: **Name** (required; placeholder "e.g. India · Annual leave") · **Country**
   (required; a list of countries; **locked on a new version**) · **Starts on** (required; date; for a new version
   it cannot be today or earlier). If the person works in several companies a fourth field **Company** appears
   (locked on a new version); otherwise the current company is used silently.
2. Card, one row: **Full-time people only** — "Part-time people are left out until HR confirms them." + switch.
3. Card "The written policy this follows": **Document** (required; "e.g. Time Off Policy v1.0") · **Date on the
   document** (optional).
4. Only for a new version: indigo hint "Today's policy ends on **31 Dec 2026**, the day before this one starts."
   (follows the start date live).

**A brand-new policy is not saved until this step is complete** (the record cannot exist without these four
answers). Until then the top bar shows grey "Not saved yet" instead of "Saved", the other rail steps are faded
with the tooltip "Finish step 1 first", and **Save and continue** is disabled with the missing fields marked. From
the first save on, every step is reachable at any time. A new version is a saved draft from the start.

Errors shown here in plain words: start date already used by another version of this policy ("Another version of
this policy already starts on that date."); start date in the past for a new version.

## 6. Steps 2–4 — the annual leave rules

### 6.1 Step 2 — Yearly leave
Heading: **How many days a year, and what does a new joiner get?** Lead: "Type the yearly days, then pick how the
first year is shared out."

1. Card: label "DAYS OF ANNUAL LEAVE IN A FULL YEAR", the **big number input** (`20`, suffix "days a year", step 0.5).
2. Card "Someone who joins part-way through the year gets" — four choice tiles:

| Tile | One line | Value |
|---|---|---|
| HR decides each time | HR types the days for each mid-year joiner. | `review` |
| By the day | A share of the year, counted in days. | `daily` |
| Whole months only | Only someone starting on the 1st earns that month. | `monthly` |
| **Half-month rule** *(Usual choice)* | Start by the cutoff day: the whole month. Later: half. | `half_month` |

   When the half-month rule is chosen here **or** in step 4: a small field **Cutoff day of the month** (1–27,
   default 15) under the tiles.

### 6.2 Step 3 — Unused days
Heading: **What happens to days nobody took?** Lead: "Set how many days move into next year. The rest are lost on
31 December."

1. Card "How many unused days move into next year?" — two tiles: **The same for everyone** *(Usual choice)* "One
   limit, whatever the length of service." (`fixed`) · **More with each year of service** "The limit grows every
   January." (`service`). Then two fields: **Days carried at most** / **Days per year of service** (label follows
   the tile) · **Most days anyone can start a year with** ("0 = no limit").
2. Card "MOST DAYS CARRIED, BY YEAR OF SERVICE": four boxes Year 1–4 with the limit for each, live (replaces the
   old "Years 1–4: 8 · 16 · 24 · 25" text line).

Error here: "The start-of-year limit must be at least the yearly days. Use 0 for no limit."

### 6.3 Step 4 — When someone leaves
Heading: **What is paid out when someone leaves?** Lead: "Unused days are paid in the final pay, up to a limit."

1. Card "The month they leave counts as" — two tiles: **HR decides each time** "HR types the months worked for a
   part month." (`review`) · **Half-month rule** *(Usual choice)* "Leave by the cutoff day: half the month. Later:
   the whole month." (`half_month`). When chosen: "Uses cutoff day **15**, set in step 2." (the words "step 2" jump
   there).
2. Card, two fields: **A day of pay = monthly pay ÷** (`30`) · **Most days paid out** (`60`).

## 7. Step 5 — Other kinds of leave

Heading: **Which other kinds of leave are there?** Lead: "One line per kind. Open a line to change it."

- If any line has no pay decision: amber band on top — "**6 kinds have no pay decision.** A pay run stops at these
  until someone decides."
- One card listing the lines. Lines without a pay decision first under the small amber heading "NEED A PAY
  DECISION", then "DECIDED". (No headings when nothing is undecided.)
- A closed line: name · one summary line (`182 calendar days each time` / `12 working days a year` / `No limit`) ·
  chips: amber `Open question` (if filled) · grey `Proof needed` (if on) · pay chip (green `Paid by the company`,
  green `Paid by an outside benefit`, green `Paid by company and benefit`, green `Part paid (50%)`, grey `Unpaid`,
  amber `Pay to decide`) · chevron.
- The **Annual leave** line is special (ledger A6): its summary reads "20 days a year, set in step 2" and its
  amount fields are not shown; it keeps Most days in one request, Doctor's note, Pay, Proof, Open question. It
  cannot be removed. A brand-new policy starts with this one line already there (Paid, by the company).
- One line open at a time (opening another closes the first). An open line shows:
  - a field row: **How many** ("0 = no limit") · **Counted in** (Working days / Calendar days / Months) ·
    **Limit applies** (Each year / Each time) · **Most days in one request** ("0 = no limit") · **Doctor's note
    after** ("days, 0 = never");
  - **Pay**: Paid / Part paid / Unpaid / Decide later. For Paid or Part paid: **Who pays**: The company / An
    outside benefit / Both. For Part paid: **Share of pay kept (%)**. For Both: **Company's share (%)**. Choosing
    Unpaid sets "nobody pays" silently; choosing Decide later clears who pays;
  - a row **Proof of the event needed** "For example a certificate." + switch;
  - **Open question** (one line of text; helper: "requests of this kind wait for HR while this is filled in");
  - last row: "Used by the kind of leave **IN Sick Leaves**" or amber "Not linked to a kind of leave yet — link it
    on the Kinds of leave screen" (read-only information; facts section B) · on the right ghost **Remove**.
  - a fold "More": **Page in the document**;
  - on the **Maternity** line when the country is India, Vietnam or Indonesia, an info line instead of trusting
    the number: "For this country the days follow a fixed rule when a request is approved." (facts F96; ledger A9).
- **Add:** a row of dashed chips, one per category not used yet ("Add: Hospital stay · Childcare · …"). Pressing
  one adds the line, opened, with Pay = Decide later. A category can be used once per policy.
- Empty (cannot normally happen because of the annual line): "No kinds yet. Add the first one below."

## 8. Steps 6–7 — the optional ones

### 8.1 Step 6 — Overtime limits
Heading: **Should overtime be capped?** Lead: "When on, hours above the cap cannot be paid as overtime."

One card. Row **Cap overtime hours** "Usual answer: off, unless the country's law sets a cap." + switch. When on:
**Most hours a month** ("up to 40") · **Most hours a year** (200 / 300 segmented) · when 300: **Who allowed 300
hours** (required; "e.g. Labour office letter, 3 Mar").

### 8.2 Step 7 — How people ask
Heading: **How do people ask for leave?** Lead: "This is what an approver must see before saying yes."

1. Card, two tiles: **Email and leave form** *(Usual choice)* "The manager's email and the signed form are kept as
   proof." · **In Payobook** "People ask and managers approve on screen." When In Payobook: **Who agreed to drop
   the email and form** (required; "e.g. HR Head, email of 12 Nov").
2. Card: **Notes for HR** (optional, 3 lines; "Anything the written policy leaves open").

## 9. Where the old "How calculation works" tab goes

The tab is removed. Its content is replaced by the Try it card (which shows the calculation instead of describing
it) plus these short strings:

| Old sentence (gist) | New home |
|---|---|
| Quantity 0 means no cap | "0 = no limit" beside each such field |
| Annual balance settings, not the Rules quantity, set the annual days | the Annual leave line: "20 days a year, set in step 2" |
| A missing pay or funding decision blocks payroll | the amber band in step 5 and the check on step 8 |
| An unresolved clause blocks approval | helper under Open question |
| Publish a new edition for future changes; do not rewrite | the lock note in locked mode and item 3 of the publish list |
| Employer-paid fraction arithmetic and examples | info icon beside "Who pays", one sentence: "Pay runs count the part the company does not pay as unpaid days." |
| Overtime evidence alert | info icon beside "Cap overtime hours": "Pay runs then need the approval and the monthly timesheet for overtime hours." |

## 10. Step 8 — Check and publish

Heading: **Ready to go live?** Lead: "Nothing changes for anyone until you publish."

1. Card: the checklist. Each line = round icon, a bold line, an optional grey line, and (if fixable) a small
   outline **Go to step n**.

| When | Kind | Bold line | Grey line | Jump |
|---|---|---|---|---|
| step 1 complete | ok | Covers 84 people in India | From 1 Jan 2027 · full-time only | |
| step 1 incomplete | **blocker** | Name, country, start date and document are needed | | 1 |
| ≥ 1 kind | ok | 10 kinds of leave | | |
| no kinds | **blocker** | Add at least one kind of leave | | 5 |
| undecided pay | warning | 6 kinds have no pay decision | You can publish. Pay runs stop at these until someone decides. | 5 |
| open questions | warning | 1 open question | Requests of that kind wait for HR. | 5 |
| joining rule = HR decides | warning | HR types the days for every mid-year joiner | Pick a rule in step 2 to have it worked out. | 2 |
| leaving rule = HR decides | warning | HR types the months for every part-month leaver | | 4 |
| In Payobook without who agreed | **blocker** | Say who agreed to drop the email and form | | 7 |
| 300 h without who allowed | **blocker** | Say who allowed 300 overtime hours | | 6 |
| new version | ok | Today's policy ends 31 Dec 2026 | Done for you when you publish. | |
| new version would overlap and cannot be closed | **blocker** | Today's policy cannot end before this starts | Pick a later start date. | 1 |
| nobody points at this policy | warning | No one is on this policy yet | Put people on it from their record. | |

2. Card "What changes from today's policy" (new version only) with a count chip: a four-column list
   `what · old value (struck) → new value (green)`, one row per changed value across steps 2–7 and per kind (days,
   pay, added, removed). No changes: "Nothing yet. This would be an exact copy."
3. The launch card (tinted): title **Publish this policy** (or **Not ready yet** when a blocker exists), numbered
   list: "It applies to requests from **1 Jan 2027**." · (new version) "Today's policy ends on **31 Dec 2026**." ·
   "Once live it is locked. To change it, start a new version." · big primary **Publish** (bolt icon), disabled
   while blocked.

**Publishing** closes today's version the day before and makes this one live, in one go (handover 3.5). Then the
done card: green tick, "**Rize India · Annual leave goes live on 1 Jan 2027**" (or "is live" when the start is
today or earlier), one line "Today's policy ends on 31 Dec 2026. 84 people are covered.", buttons **Back to Leave
policies** (primary) and **Open the policy**.

A draft can be deleted: ghost **Delete this draft** at the bottom of step 8 (asks once, in an in-page confirm, "Delete
this draft? The live policy is not touched.").

## 11. Looking at a live policy (locked mode)

The same studio. Differences only:
- top bar as in section 4; all fields dashed and not editable; tiles show the chosen one, the others faded;
- step headings are the step titles (not questions) and the lead line is dropped;
- step 1 opens with a lock hint: "This policy is live and locked, so past requests keep these rules. To change
  something, start a new version from a date.";
- step 1 also shows **Ends on** — the only thing that can still be set on a live policy: a date field with a small
  **Set end date** button (not today-or-earlier's past: the date must be today or later); helper "Use this to stop
  a policy without replacing it.";
- step 5 lines open read-only; no Add, no Remove;
- step 8 shows the checklist as "health" (no jumps), no changes card, no launch card;
- the Try it card works exactly the same (it is the best way to answer "what would X get?").

**Change from a date:** pressing it opens an in-page pop-up: "From when should the change apply?" + one date field
(default: tomorrow, or the 1st of next month if that is within 45 days; must be after today and after the live
version's start) + primary **Start the change**. It makes a draft copy and opens the studio on step 2 with the
rail of step 1 already done.

## 12. Ways in

| From | Lands on |
|---|---|
| Kinds of leave › **Leave policies** button (today's way in) | the list |
| ⌘K palette: "Leave policies" | the list |
| The "Set by your leave policy" chip on a kind of leave (if it is clickable today; facts section B) | the locked studio of that policy, step 5, that line open |
| A draft row in the list | the studio, on the first step that still needs something, else step 8 |
| The stock Time Off configuration menu "Absence Policy Editions" | renamed "Leave policies", opens the list. The stock card list and form stay in the code as an off-menu fallback only |

## 13. States — nothing is a dead end

| State | What the person sees |
|---|---|
| Loading the studio | skeleton of the three columns |
| Save fails (network) | "Saved" turns into amber "Not saved — retrying"; a retry happens on the next change or step move; leaving the screen warns once |
| Save refused by a rule | the field gets a rose line with the plain-words reason; the rail step turns amber |
| Someone else published this policy while it was open | a band "This policy has just gone live. It is locked now." and the screen switches to locked mode |
| Two people edit the same draft | last save wins; a quiet band "Changed by <name> a moment ago" when newer values arrive on the next save |
| The example cannot be worked out | "HR decides" + why (section 4) |
| The example call fails | the card keeps the last result, dimmed, with "Could not refresh" and a retry link |
| No permission to edit | locked mode without the Change button |
| Country has no people yet | "Covers 0 people" and the warning in step 8 |

## 14. Motion, keyboard, access, narrow screens
As the standard (sections 5 and 6). Specific to this screen: the 12-month strip animates each month's fill
(300 ms) when the date moves; the split bar animates its two parts; the "N kinds need a pay decision" count in the
rail updates the moment a pay choice is made.

## 15. Known differences between the prototype and this document (this document wins)

1. The prototype works the examples out in the browser; the build asks the server (section 4).
2. The prototype has no Company field, no "Ends on" in locked mode, no "Delete this draft", no "Change from a
   date" pop-up (it jumps straight to a prepared draft), no "Show ended" switch and no bottom link row on the list.
3. The prototype's list is fixed sample data; its Singapore row opens the India sample.
4. The prototype has no "More" fold (Page in the document) and no "Company's share (%)" field on a line.
5. The prototype shows no loading, save-failed or "changed by someone else" states.
6. The prototype's rupee formatting and "84 people" are sample values; its request example says "Can go ahead /
   Stopped" (the build says "Within the limits / Over the limit" and adds the foot line).
8. The prototype lets every step be opened on a brand-new policy before step 1 is saved; the build does not (section 5).
9. The prototype's list shows "Draft · 5 of 8 steps done"; the build shows "Draft".
10. Headings in the prototype use Manrope; the product renders them in Inter 800 (standard section 4). Match the
    product, not the prototype's font.
7. The dark "Prototype · Open as" strip at the very top is not part of the product.

## 16. Deliberately NOT in this build

- No change to what a policy does: the model's fields, checks, frozen-once-live rule, postings, year opening,
  final pay-outs and payroll hand-off stay exactly as they are.
- No redesign of the three sibling screens (Year opening, Balance postings, Final leave pay-outs) or of the
  "Entitlement and Exit Operations" pop-up; they are only linked.
- No way to put people on a policy from this screen (it shows the count only).
- No linking of a line to a kind of leave from this screen (it shows the link only).
- No "try it on a real person" (a later idea: pick an employee and see their real numbers).
- No change to the Kinds of leave screen other than where its "Leave policies" button goes.
- No change to Add employee.
