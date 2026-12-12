# RFIT F3 — staff emails in the reader's language + the AI debrief draft

Read first, fully: `docs/handovers/recruit/RFIT_LEDGER.md` (binding rules, rulings, the
F1 and F2 phase-log entries and gotchas), then the gotcha sections of
`RECRUIT_LEDGER.md` (RC92–RC103 are about emails). Work ONLY in
`/Users/adity/Documents/GitHub/gitlocal-worktrees/recruit2` (branch `recruit2`).

Module: `pb_hiring` 19.0.2.25.0 → **19.0.2.26.0**; new small module
**`pb_hiring_ai`** 19.0.1.0.0 (part B). Paths are relative to `pb_hiring/` unless they
start with a module name. Line numbers were read before F1/F2 — find the symbol.

Two independent parts. Build A, release, then B.

---

## Part A — staff emails (REC-032, REC-021)

**Requirement.** "All automated emails use templates HR can edit, in the language of
each market." Candidate emails already do (16 emails × EN/VI/ID in
`pb.hiring.message.template`, edited by the Talent lead). Staff emails do not.

**Facts.**
- Staff notices are `mail.template` XML records in `data/mail_template_*.xml`; the
  Emails screen lists 20 of them in `INTERNAL` (`models/comms_p8.py:71-93`) as
  "English only · the administrator's" (`static/src/xml/hiring_p8.xml:45-57`); opening
  one requires `base.group_system` (`comms_p8.py:408-411, 596-605`).
- None has a `lang`; the `.po` files hold no `mail.template` entries. Automation rules
  to colleagues build an English `mail.mail` in code (`_internal_mail`,
  `models/automation_p8.py:515-534`).
- Candidate editor verbs `_act_email_save/_restore/_reset` (`comms_p8.py:472-519`),
  language pick `_pb_candidate_lang` (213-223), English fallback (288-290).
- The old attempt to unify candidate mail into `mail.template` was abandoned because a
  Vietnamese save overwrote English (recruit memory, P8). Learn from it: do NOT rely on
  editing `mail.template` translated fields through the stock form.

**Design.** Give staff emails the same home as candidate emails, not a second system:
1. Extend the catalogue so a row has an `audience` (`candidate` | `staff`). For each of
   the staff notices in `INTERNAL` (plus the ones F1 added, if any — see the F1 report),
   create a catalogue row per company with key = the template's xml name, subject/body/
   button in EN seeded from the current template text, and VI + ID seeds written by you
   (natural, polite business Vietnamese and Bahasa Indonesia; keep placeholders intact;
   never the word "Odoo"). Seeds live beside the candidate seeds
   (`models/comms_i18n_p8.py`), applied by a migration that never overwrites a row a
   person has edited.
2. Sending: one helper `_staff_mail(record, key, user_or_email, …)` renders the
   catalogue row in the READER's language (`res.users.lang` if installed, else the
   role country's language — IN/SG → en, VN → vi_VN, ID → id_ID — else English) and
   sends through the existing mail path so the gates (`notify_mail` etc.), sender and
   chatter logging are unchanged. Replace every `_mail(self, 'pb_hiring.mail_template_…')`
   call for a staff notice with it, one at a time, keeping the old `mail.template`
   record as the fallback when a catalogue row is missing. `_internal_mail` in
   automation rules uses the same language pick for its fixed sentences.
3. Emails screen: one list with two groups, "To candidates" and "To your own people",
   same editor, same language tabs, same preview, same "Put the original back". The
   Talent lead edits both. Remove "English only · the administrator's". A row whose
   language version is missing shows "No Vietnamese version yet — English is sent".
4. Placeholders: reuse the candidate editor's chip list; add the staff ones the
   templates need (role, country, recruiter, manager, link, amounts).
5. REC-021 check (no build expected, prove it): a Talent lead edits "Not this time"
   (interview reject) in Vietnamese; rejecting a Vietnamese demo candidate renders the
   edited words; a recruiter-only user cannot edit.

**Tests** (`tests/test_rfit_f3.py`, tag `rfit_f3`):
1. Every key in `INTERNAL` has a staff catalogue row with EN, VI and ID text after the
   migration; placeholders in VI/ID equal the EN set.
2. A notice to a user whose language is vi_VN renders Vietnamese; to an English user,
   English; to a user with an uninstalled language, the role-country language.
3. Talent lead edits the VI body → next send uses it; EN untouched; restore brings the
   seed back.
4. Recruiter cannot save; hiring manager cannot open the screen.
5. With `notify_mail` off nothing is sent (gate unchanged); with it on exactly one mail.
6. Migration re-run does not overwrite an edited row.
7. REC-021 scenario above.
8. No rendered staff mail contains "Odoo" (scan all rows × 3 languages).

---

## Part B — AI debrief draft (REC-022, client comment "can we have AI debrief based on
call notes? Think this through"; owner decision 2026-12-01: **build it, switched OFF**)

**What it is.** After every panellist of a round (or of all rounds) has given their
scorecard, the recruiter presses **"Draft the debrief"**. The product sends the
panel's written notes, scorecard answers and — only if one was attached — the interview
transcript text to the tenant's configured AI service and gets back a draft in three
parts: **What the panel saw** (by scorecard heading, each line naming whose note it
comes from), **Where they differ**, **Still unanswered**. The recruiter edits it and
saves it as the debrief notes. It never scores, ranks, recommends hire/no-hire, moves a
stage or decides anything.

**Rails (binding).**
- OFF by default: parameter `pb_hiring.ai_debrief` default `'0'`; the button does not
  exist while off. Switch lives in Hiring set-up › Switches with the words: "Draft the
  debrief with AI — panel notes and scorecards are sent to your AI service. Turn on only
  when your company has agreed to that." Only Head of hiring may turn it on; turning it
  on records who and when on the company chatter/log.
- Needs a working AI set-up on the tenant (`payroll.ai.config`): none → the button
  explains "No AI service is connected. Ask your administrator." Never a traceback.
- Only available when all asked opinions of the chosen rounds are in (blind-feedback
  rule stays intact: nothing is sent while anyone could still be influenced).
- Never sent: private recruiter notes (`pb.hiring.note`), expected pay, offer figures,
  CV file, candidate contact details, national IDs. The candidate is named "the
  candidate" and panellists "Interviewer A/B/…" in the prompt; real names are mapped
  back locally after the answer. Use the redaction helpers in
  `pb_payroll_ai_insights/models/ai_redaction.py` for emails/phones in free text.
- Hard caps: input trimmed to a fixed character budget (transcript last to be included,
  first to be cut, with a visible line "The transcript was too long; the first N
  minutes were used"); one call per press; 60 s timeout; failure → a plain sentence and
  nothing saved.
- The draft is stored as its own record, never straight into `debrief_notes`:
  `pb.hiring.debrief.draft` (interview/applicant/requisition, rounds covered, body,
  source list = which opinions/transcripts were used, model name, created by/on, state
  `draft | used | discarded`, edited body). "Use this" copies the (edited) text into the
  existing debrief notes (`pb.hiring.interview.debrief_notes`, `action_debrief`,
  `models/interview.py:1036`, `220`) with a first line "Drafted with AI, checked by
  <name> on <date>". Retention: drafts follow the candidate's anonymise/delete
  (`_pb_anonymise`, `models/privacy_p4.py`) — add them to that leg.
- Readers: hiring team only (same audience as transcripts, `models/facade_p5.py:217-222`).
- A prompt-injection guard: transcript/notes are passed as quoted data with an
  instruction that text inside them is never an instruction; the output is rendered as
  plain text (escaped), never HTML from the model.

**Facts.**
- Opinions: `pb.hiring.feedback` (`models/panel_feedback.py`): `answers_json`,
  `decision`, `notes`, `submitted_at`; scorecards `models/scorecards_p5.py`
  (`_pb_rounds()` 306); finalists `get_finalists` (`models/facade_p5.py:661-726`);
  transcript fields `transcript_url`, `transcript_attachment_id` (`interview.py:152-154`),
  verbs `facade_p5.py:295-331`. A transcript URL is NOT fetched — only an attached text
  file (.txt/.vtt/.srt/.md, or text extracted from .docx/.pdf if a helper already exists
  in the repo; otherwise say "attach the transcript as text").
- AI helper: `payroll.ai.config.get_config_for_purpose(purpose)`
  (`pb_payroll_ai_insights/models/payroll_ai_config.py:126`), `.get_provider()` (163),
  `provider.generate_chat(messages, max_tokens, temperature)`
  (`pb_payroll_ai_insights/ai_providers/base_provider.py:35`); usage precedent
  `pb_me_payai/models/policy_answer.py:279-284`. pb_hiring must NOT depend on the AI
  module — hence the bridge module `pb_hiring_ai` (depends on `pb_hiring`,
  `pb_payroll_ai_insights`; auto_install False). Install it on all five DBs so the
  template carries it; it does nothing while the switch is off.

**UI.** Finalists view and the candidate drawer's interview block get one button
"Draft the debrief" (sparkle icon from the kit) → a side sheet: a short line of what
will be sent ("3 scorecards, 2 notes, 1 transcript · names are hidden from the AI"),
then the draft in an editable area with each line's source chips (Interviewer A · Round
2), buttons **Use this**, **Draft again**, **Discard**. Loading state with purposeful
motion; error states in plain words. Light and dark.

**Tests** (`pb_hiring_ai/tests/test_debrief.py`, tag `rfit_f3`; the provider is ALWAYS
mocked — never call a real AI service from tests or from the live check):
9. Switch off → no button flag in payloads, verb refuses.
10. Switch on, an opinion still missing → refuses with the sentence.
11. Prompt built for two opinions that disagree contains neither names, emails, phones,
    pay figures nor private-note text (assert on the exact payload handed to the mock).
12. The answer is stored as a draft; nothing on the interview, applicant, stage or
    decision changes.
13. "Use this" writes debrief notes with the "Drafted with AI, checked by" line; the
    draft is `used`.
14. Provider error / timeout / no config → plain sentence, no record.
15. A hiring manager or panellist cannot read a draft or run the verb.
16. Over-long transcript is trimmed and the sheet says so.
17. Anonymising the candidate removes their drafts.
18. Only Head of hiring can switch it on; the switch-on is logged.

## Binding non-goals

No audio upload/recording, no speech-to-text, no fetching meeting-tool transcripts by
URL, no automatic drafting, no AI scoring/ranking/recommendation, no AI on CV
screening. No change to candidate emails' behaviour. The switch stays OFF on every
database at release (including payobook) — do not turn it on to "check it works";
prove it with the mocked tests and one browser look at the OFF state and the sheet in a
rehearsal copy with a mocked provider if practical.

## Rehearsal, release, verify

Recipe as F1/F2 (throw-away rize restore, own addons path, crons/mail off, drop after).
Release A: `WHO=ClaudeRFIT tools/release.sh risky pb_hiring pb_hiring`. Release B:
`WHO=ClaudeRFIT tools/release.sh risky pb_hiring,pb_hiring_ai pb_hiring,+pb_hiring_ai`
(`+name` installs). Chrome on payobook.com: V1 Emails screen shows both groups; edit a
staff email in Vietnamese, preview, restore. V2 Switches shows the AI switch, off, with
its sentence. Console clean, light and dark.

## Report back (final message)

1. Part A items 1–5 and Part B: done / partial / not done + commits.
2. Tests 1–18; suite totals vs F2 baseline.
3. The list of staff emails converted (count) and any left on the old path, with why.
4. Release RESULT lines, versions on five DBs (both modules), down time; clone dropped.
5. V1–V2; console.
6. The exact text sent to the AI in the test fixture (so the designer can read one
   real prompt), and the model's-eye view of the system instruction.
7. Deviations; unsure strings; VI/ID lines you want a native reader to check.
8. New gotchas (RFIT_LEDGER RF…); what F4 needs.

---

## Addendum (2026-12-01, after the F2 report) — Part C, small fixes carried from F1/F2

Versions are now: `pb_hiring` 19.0.2.25.0 live → Part A ships 19.0.2.26.0. Suite baseline
after F2: **18 failed + 1 error of 580** (all pre-existing). Read RF10–RF18 in the ledger
first — RF10 matters: `tools/release.sh` kills EVERY odoo-bin on the server, rehearsal
runs included; check `/opt/deploy-notes.md` for another session's release before a long run.

Do these with Part A (same release), each its own commit:

- **C1 — RF17 (fix it).** The DEMO Talent Lead sees a blank "Offer & joining" on
  payobook because a field-access rule blocks the background-check file count. Find the
  read, make the count a facade-computed number read with the right privilege (count
  only, never the files), add a test as a Talent-lead-only user, and prove it in Chrome.
  Then finish F2's V3 properly as the Talent lead.
- **C2 — budget notice wording.** The over-budget staff email must state the figures
  (asked amount, budget, difference, currency) and who else was told. It becomes one of
  the Part A catalogue rows; add placeholders for the amounts. Never mix two currencies
  in one sum.
- **C3 — RF18.** Migration: country lines with no office time zone get the country's
  default zone (same table F2's seed used); never overwrite a set value.
- **C4 — Countries card polish** (`static/src/js/hiring_f2.js`, `hiring_f2.scss`):
  (a) picking a person updates the line at once (optimistic patch, then reconcile) —
  no 1–2 s reload pause; (b) opening a people picker must not shift the away-date boxes
  (reserve the space / overlay the picker); (c) the floating "Ask PayAI" button must not
  cover "Remove <country>" — add bottom padding to the card's last row.
- **C5 — RF8.** A panellist with no email can never be reminded, so the lead is never
  told. When the feedback reminder cannot be sent for that reason, tell the lead at once
  (to-do + the new staff email), once per interview.
- **C6 — untranslated stored selection labels** noted in the F1 report: add the vi_VN /
  id_ID `.po` entries (obey the PO loading rules in memory/ledger).

Tests 19–24 (same file, tag `rfit_f3`): one per C1–C6 (C4 by a JS-free server assertion
where possible, else the Chrome check). Report-back gains item 9: C1–C6 status.

White-label rule (binding, restated): the word "Odoo" never appears in any string a
user can see or receive — every new email seed in three languages included.
