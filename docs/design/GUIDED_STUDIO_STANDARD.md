# Guided Studio standard — the three-column set-up screen

**Status:** owner standard since 2026-12-01. **Binding** on every new or rebuilt configuration screen in Payobook,
whoever builds it (Fable, Opus, Codex). Every design doc and build handover for such a screen cites this file.

**Owner's words (2026-12-01),** looking at Add employee step 3 next to the old Leave policy form: "how premium the
look and feel and design is. It has Left column with hand holding steps, Middle with premium look forms and right
with progress and simulation … wonderful colours, fonts … I want you to make this design standard … for any similar
kind of configuration as it is very intuitive."

**Reference builds:** Add employee (`pb_new_hire`, the original), Leave policies (`pb_leave_setup` on the shared shell `pb_guided_studio`, first
build made to this standard). **Reference mock-ups:** `docs/design/new-hire-studio-poc.html`,
`docs/design/leave-policy-studio-poc.html`.

This file adds to, and never overrides: the design mandate ("extreme WOW, intuitive, out-of-this-world experience,
best in class"), the locked design system (indigo `#5A4BB0`, white cards, Lucide icons, no emoji, no gradients, one
solid primary button per bar), the word rule (concise, one decision per step) and the white-label rule (the word
"Odoo" never reaches a user).

---

## 1. When this standard applies

**Shared product wording.** Customer names, project notes, rollout explanations and unanswered client questions belong in review documents, not shared product screens. Help text must work for every tenant; tenant-specific values come from configuration. Generic worked examples are welcome when they explain a setting. Put overtime rules under **Workforce → Settings → Overtime rules**, beside **Overtime Ceilings**, rather than in a separate standalone navigation flow.

**Owner refinement, 2026-12-09 — plain English and editing in place.** All wording must be easy for a novice to understand. Use short, familiar labels and small examples instead of technical explanations. Do not force a multi-step journey when related rules are easier to understand together. For everyday overtime policy editing, use one page with inline changes, staff groups side by side and a nearby worked example. Less-used settings may expand on the same page. This refinement takes precedence over the step-count and rail requirements below for that workflow; the existing visual, accessibility and calculation standards still apply.

Use the Guided Studio when someone **sets up or changes ONE thing that takes more than one decision**: a policy, a
scheme, a rule set, a template, a person, a connection, a workflow.

| Use it | Do not use it |
|---|---|
| Creating or editing one record with 3+ decisions, or 8+ fields | A list, board or cockpit (many records at a glance) |
| Anything where a wrong answer costs money or time later (pay, leave, access) | A one-field change (rename, switch on/off): use an inline edit or a small pop-up |
| Anything whose effect can be shown before it is saved | A pure audit list (read-only rows) |

A stock form with notebook tabs is **never** an acceptable place for a customer to configure something. If a build
touches a screen that still uses one, rebuilding it to this standard is in scope (design mandate, "legacy surfaces
get upgraded").

## 2. Anatomy

```
┌ top bar ──────────────────────────────────────────────────────────────────────────────────┐
│ [← Back to <list>]  Area › List › Name   (Draft)        ✓ Saved   3 of 8 steps done ▬▬▬   [Skip to the end] │
├──────────────┬─────────────────────────────────────────────┬──────────────────────────────┤
│ LEFT RAIL    │ STAGE                                       │ SIDE                         │
│ 236px sticky │ minmax(0,1fr)                               │ 328px sticky                 │
│              │                                             │                              │
│ REQUIRED     │ STEP 3 OF 8 · REQUIRED          (eyebrow)   │ ┌ THE <THING> SO FAR ──────┐ │
│ ✓ Step one   │ The question, as a question     (h1)        │ │ ring + name + sub        │ │
│   live status│ One short lead line.                        │ │ 5–7 key facts            │ │
│ ✓ Step two   │                                             │ │ READY-TO-GO checklist    │ │
│ ③ Step three │ ┌ card ─────────────────────────────────┐   │ └──────────────────────────┘ │
│ 4 Step four  │ │ the one decision                      │   │ ┌ TRY IT (dark card) ──────┐ │
│ OPTIONAL,    │ └───────────────────────────────────────┘   │ │ 1–3 inputs to play with  │ │
│ WITH DEFAULTS│ ┌ card ─────────────────────────────────┐   │ │ a picture of the result  │ │
│ 6 …          │ └───────────────────────────────────────┘   │ │ ONE big number / verdict │ │
│ FINISH       │                                             │ │ the working, 3–5 rows    │ │
│ 8 Check and… │ [← Back]              [Save and continue →] │ └──────────────────────────┘ │
└──────────────┴─────────────────────────────────────────────┴──────────────────────────────┘
```

### 2.1 Top bar (sticky, white, 1px bottom border)
Left to right: outline **Back to \<list name\>** button · breadcrumb (last part bold, display face) · status chip
(Draft / Live since …) · spacer · **Saved** tick (green, quiet) · **N of M steps done** with a 110px green meter ·
**Skip to the end** (small button, bolt icon). In read-only mode the right side is ONE primary button for the next
real action (for example "Change from a date").

### 2.2 Left rail — hand-holding steps
- Groups, in this order, as small uppercase headings: **REQUIRED** · **OPTIONAL, WITH DEFAULTS** · **FINISH**.
  Optional steps must have working defaults so they can be skipped.
- 5 to 8 steps. More than 8 means the thing is two things: split it.
- A step item = a 26px dot (number; green tick when done; amber warning when it needs attention; **the current
  step always shows its number on indigo**, whatever its state — SHELLMOVE P3), a 2–4 word title
  and **a live one-line status in the person's own data** ("20 days · half-month rule", not "Completed").
  Status green when done, amber when it needs attention, grey before it is visited.
- The current step is a white raised card. **Every step can be clicked at any time**; nothing is locked behind
  another step. The last step collects whatever is missing.
- The last step is always **Check and \<verb\>** ("Check and add", "Check and publish").

### 2.3 Stage — one decision per step
- Eyebrow `STEP n OF m · GROUP` (indigo, uppercase), then the step's **question as a question** (h1, 27px, display
  face, weight 800), then at most ONE lead line.
- Then cards. A card holds one decision. Choices with consequences are **choice tiles** (title + one line, the usual
  one tagged "Usual choice"), not dropdowns. The single most important number of a step gets the big number input.
- Word budget (binding): tile or card = short title + ONE line of about 8 words; no paragraph on a working step;
  explanations go behind an info icon, a tooltip or a fold. Important facts stay, in their shortest true form.
- Problems first: anything needing the person sits on top in an amber band; what is fine is folded or below.
- Footer of the stage: ghost **Back** on the left, the ONE solid primary on the right (**Save and continue**; on
  the last step the real verb, big).

### 2.4 Side — progress and simulation
Two cards, always in this order.
1. **"THE \<THING\> SO FAR"** (white): a ring that fills as steps complete, with initials or a 2-letter code inside;
   name; one sub line; 5–7 key facts as label/value rows (value right-aligned, "Not set" in grey); then a short
   **readiness checklist** (green tick / amber warning / rose blocker) under an uppercase label.
2. **"TRY IT"** (dark indigo `#241F52`, white text): a **worked example that follows the step being edited**. It
   has 1–3 small inputs the person can change (a date, a slider, an amount), a simple picture (a year strip, a
   split bar), ONE big result line, and the working in 3–5 rows. It recalculates as the person types on either
   side. It never saves anything. If the product cannot work the answer out, it says so in words ("HR decides")
   rather than showing a number.

The example must use **the same sums the product will really use** (server side, or a helper shared with the
server). A simulation that can disagree with the real result is a defect.

### 2.6 Index mode (Settings pages)
A Settings page (the main Settings, and every menu's own Settings) is an **index of many small things**, not one
record. It uses the same three columns with these differences, and every other rule stands:
- It may have **more than 8 steps** when the rail starts with a **"Find a setting"** box (shell slot `rail-top`;
  `filter` hides steps that do not match; `rail-empty` says so when none do).
- Steps are grouped by area (Company, Access… or the menu's own sections), not Required / Optional / Finish.
- Dots show the step's **icon** (`dotIcons`), current = icon on indigo, needs attention = the warning triangle.
- **No progress meter, no Save-and-continue footer, no Skip, no Saved tick** (`progress={false}`, `footer={false}`,
  `skip={show:false}`, `showSaved={false}`). The eyebrow reads "<group> · <area>" (`eyebrow`).
- The rail scrolls on its own when it is taller than the window (`index`).
- Inside a menu (a lens of a hub that already shows where you are) the top bar is hidden (`top={false}`).
- Side card 1 is the area (name, "N settings · M need attention", a jump to each warning); side card 2 (dark) is
  "Where this shows". Live facts only (SETTINGSFLOW SF-R8).

## 3. Behaviour

| Topic | Rule |
|---|---|
| Saving | Every step saves a draft when the person leaves it; the top bar shows "Saved". Leaving the screen never loses work. A draft can be reopened from the list and lands on the first unfinished step. |
| Moving about | Rail click, Back / Save and continue, Skip to the end, and the keyboard (see 6). Required-ness is checked on the LAST step, not by blocking navigation. |
| The last step | A checklist of every issue, each with a "Go to step n" button. Blockers (rose) disable the primary; warnings (amber) do not. When editing something that already exists, a **"What changes" before → after list**. Then ONE primary with a numbered "what happens next" list beside it. |
| After the primary | A done card (green tick pops in), one sentence of what is now true, two buttons: back to the list, open the thing. |
| Looking at a live record | **The same three columns, read-only.** No second "view" form. Fields are shown dashed and locked, the lead line is replaced by one lock note on step 1, and the top bar offers the next real action. |
| Errors | A server refusal appears on the step that caused it, in plain words, with what to do. Never a raw technical pop-up. |
| Empty | A brand-new record opens on step 1 with defaults already filled and the side cards drawn with "Not set" values, never a blank side. |
| Loading | Skeleton blocks in the shape of the three columns; the example card shows its last result dimmed while a new one is fetched. |

## 4. Look — the tokens

One light look. Use the product's existing tokens; these are the values the two reference builds use.

| Token | Value | Used for |
|---|---|---|
| Ink | `#1E1B2E` | text |
| Muted / Faint | `#64748B` / `#94A0B4` | secondary text / uppercase labels |
| Canvas / Card / Soft | `#F4F5FB` / `#FFFFFF` / `#FAFAFD` | page / cards / insets |
| Line / Line 2 | `#E2E8F0` / `#EEF0F6` | card border / inner dividers |
| Primary / hover | `#5A4BB0` / `#4A3D96` | the one solid button, current dot, eyebrow |
| Primary soft / light / dark | `#EDEAF8` / `#CBC2EE` / `#241F52` | chosen tile fill / tile border / the dark example card |
| Done | `#2E7D4F` on `#E4F3EA` | ticks, done status, meter |
| Attention | `#B45309` on `#FDF1DD` | amber warnings |
| Blocker | `#DC2668` on `#FCE7EF` | rose, blockers only |
| Teal | `#0F8B8D` on `#E0F2F2` | "set for you" / "Usual choice" |
| Display face | the stack `'Manrope','Inter',system-ui`, weight 700–800, letter-spacing −0.02em. Manrope is not loaded in the product today, so headings render in **Inter 800**: that is the approved look. Do not add a font. | h1 27px, card h3 15px, big numbers |
| Body face | Inter 400–600, 14px / 1.5 | everything else; numbers `tabular-nums` |
| Uppercase labels | 11px, weight 600, letter-spacing .08em | rail groups, side labels |
| Radius | 14px cards, 12px tiles, 10px buttons, 9px inputs, 99px chips | |
| Shadow | `0 1px 2px rgba(30,27,46,.05), 0 8px 24px rgba(30,27,46,.06)` | current rail step only; cards are flat with a border |
| Grid | `236px minmax(0,1fr) 328px`, gap 20px, padding 20px | |

Icons: Lucide, through the product's icon helper. No emoji. No gradients (the progress ring is the one conic fill).

## 5. Narrow screens

| Width | Layout |
|---|---|
| ≥ 1180px | three columns |
| 760–1179px | rail + stage; the two side cards drop below the stage, side by side |
| < 760px | one column; the rail becomes a horizontal scrolling strip of steps; side cards below |

Nothing scrolls sideways except the rail strip. Both side cards stay reachable at every width.

## 6. Motion, keyboard, access
- Motion with a purpose only: cards rise in 6px / 200ms on a step change; the meter, ring and example picture
  animate between values; the done tick pops. Respect "reduce motion".
- Keyboard: Tab order is top bar → rail → stage → side. `Alt+↓ / Alt+↑` next / previous step. `Ctrl/⌘+Enter` =
  the primary button. Choice tiles are real buttons with a visible focus ring.
- The rail is a `nav` with the current step marked; the stage is `main`; the side is `aside`. Colour is never the
  only signal: every state also has an icon and words.

## 7. Words
- Screen words, never code words. Name the thing by what the customer calls it.
- Titles of steps are nouns ("Unused days"); headings of steps are questions ("What happens to days nobody took?").
- Buttons say what happens ("Publish", "Change from a date"), never "Submit", "Execute" or "Process".
- A zero that means "no limit" says so beside the field ("0 = no limit").
- The word "Odoo" never appears in anything a user can see.

## 8. What this standard adds to the original Add employee screen

Proposed by the architect 2026-12-01 and shown in the Leave policy mock-up. Owner to confirm; any that are refused
are struck from this list and from the builds.

| # | Addition | Why |
|---|---|---|
| S1 | The example on the right can be **played with** (change the date or amount, watch the answer) | People trust a rule they have tested |
| S2 | A **Saved** tick in the top bar; drafts reopen at the first unfinished step | Nobody wonders whether to press something before leaving |
| S3 | **"What changes"** before → after list on the last step when editing something that exists | The approver sees exactly what they are agreeing to |
| S4 | **The same screen, locked, for looking** at a live record | One screen to learn instead of two |
| S5 | **"Usual choice"** tag on the common option of every choice | Faster, safer set-up for a new customer |
| S6 | Designed layouts for **laptop and tablet widths** (side cards move below) | The example never disappears |
| S7 | **One shared set of building blocks** for the shell, so every guided screen is identical and quicker to build | Consistency; see 9 |

## 9. Code

**The shell lives in one module: `pb_guided_studio`** (created by the LEAVEPOLICY build, class prefix `pbgs-`).
A new guided screen depends on it and supplies only its steps, its side facts and its example.

| Piece | What it gives | Where |
|---|---|---|
| `guided_studio.scss` | tokens (mapped on the `.pbim` kit variables), top bar, buttons, grid, rail, stage, fields, choice tiles, big number, side cards, dark example card, checklist, launch card, done card, toast, dialog, skeleton, breakpoints | `pb_guided_studio/static/src/scss/` |
| `GuidedStudio` (OWL) | the page: top bar, rail, stage header and footer, side column; slots for the step body, the facts card and the example card | `pb_guided_studio/static/src/js/guided_studio.js` |
| `useGuidedStudio()` | step list, current step in the URL, visited steps, status per step, go / next / back / skip, Ctrl+Enter, leave guard, toast, dialog, `ask` (late replies dropped) and `later` (debounce) | same file |
| `GsExample`, `GsYearStrip`, `GsSplitBar`, `GsChecklist`, `GsChoiceTiles`, `GsBigNumber`, `GsDone` | the repeated parts | `pb_guided_studio/static/src/js/parts.js` |
| `gsIcon()` | cached Lucide icon (one `markup()` per name and size) | `pb_guided_studio/static/src/js/icons.js` |

Rules:
- New guided screens **use the shell; they do not copy it.** All three guided set-up screens now render through
  it: Leave policies (built on it), Add employee (`pbnh-`, SHELLMOVE P2) and Workforce setup (`pbws-`, SHELLMOVE
  P3). Each keeps only its own steps, side card and screen rules under its prefix, with the shell root carrying
  that prefix (`rootClass`). **Only the Updates flow (`pbu-fl-`) still carries its own copy of the chrome**; moving
  it onto the shell is in scope for the next build that has another reason to touch it (see
  `docs/handovers/shellmove/SHELLMOVE_P3_REPORT.md`, closing note).
- A screen's own classes use its own prefix (`pblp-` for leave policies). Never restyle a `pbgs-` class from a
  screen's stylesheet: add a modifier in the shell instead, so every screen gets it.
- The example's numbers come from the server, from the same functions the real operation calls.
- Static tests to clone for every guided screen: no vendor name in any visible string, every icon name exists, no
  emoji, exact `_t` import with a literal first argument, every string in the `.pot`.

## 10. Checklist for a design or a review

1. 5–8 steps, grouped Required / Optional, with defaults / Finish; last step "Check and \<verb\>".
2. Every rail status line is live data, not "Done".
3. Every step heading is a question; one lead line at most; word budget met.
4. Every choice with a consequence is a tile; the usual one is tagged.
5. Side card 1 shows the thing so far + a readiness checklist; side card 2 is a worked example that follows the
   step, can be played with, and uses the real sums.
6. Drafts save by themselves; "Saved" is shown; any step is reachable at any time.
7. The last step lists every issue with a jump, shows what changes, and has one primary.
8. A live record opens in the same screen, locked, with the next real action in the top bar.
9. Empty, loading, error and narrow-width states are designed.
10. Tokens from section 4; Lucide icons; no emoji; no gradients; one solid primary per bar.
11. No code word and no "Odoo" in any visible string; strings translatable.
12. Walked in a browser with the console open, every step, before it is called done.
