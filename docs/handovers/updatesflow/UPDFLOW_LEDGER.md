# UPDFLOW — ledger (rules, rulings, gotchas)

Every UPDFLOW document references this file. Append; never rewrite history. IDs are stable.

## 1. Standing rules (bind every line of code and every word)

| ID | Rule |
|---|---|
| R1 | **White-label:** "Odoo" never appears in anything a user can see or receive (labels, tooltips, toasts, errors, emails, downloaded files, manifest name/summary, `.po` msgstr). Technical identifiers are untouched. |
| R2 | **Concise and intuitive (owner, 2026-11-29, standing):** few words, one decision per step, important facts kept in their shortest true form, second-order explanation behind a tooltip / popover / fold. The budgets in DESIGN §3 are binding. If a sentence you are about to add is longer than its budget, cut it or move it. |
| R3 | **Plain words on screen:** person, team, pay scheme, pay item, pay month, pay run, sheet, file. No model, field, code or ticket name on any screen or in any message. |
| R4 | **Design bar (owner):** "extreme WOW, intuitive, out-of-this-world experience, best in class" — a hero moment (here: the live sheet preview), zero dead-ends, motion with purpose, keyboard ergonomics. Lucide icons only, no emoji, no gradients, ONE solid primary button per step, brand indigo `#5A4BB0`. |
| R5 | **One addons directory** `/odoo/odoo-server/addons`; five databases payobook, payobook_template, p0clone, rize, sudima; **never abm**. Release only through `tools/release.sh`. Read `/opt/deploy-notes.md` first. |
| R6 | English, Vietnamese (vi_VN) and Indonesian (id_ID) from the start; follow the repo's `.po` rules (FACTS §M). |
| R7 | A screen is not done until it has been used in a real browser with the console open: every state in DESIGN §14, the widths in the handover, three languages, keyboard only, reduced motion. |
| R8 | A screen change updates its lessons and coach marks in the same programme (FACTS §O). |
| R9 | One feature = one commit, explicit file staging, pushed. No credentials, client names or real personal data in the repo. Demo records are prefixed `DEMO`. |
| R10 | Demo data on payobook is never deleted. Nothing is created on rize or sudima. |
| R11 | Build in a git worktree from `origin/19.1`, never in the main checkout (it is ~210 commits behind and has unrelated uncommitted files). |

## 2. Owner's request (2026-11-29) — the brief

1. The Updates "Start" step is premium but confusing; make the bulk flow intuitive and friendly, keep or raise the
   premium feel.
2. Steps down the left column, like Add employee.
3. Not verbose: quick to read, important information kept.
4. Codex builds it from this pack.

The owner had not yet reviewed the prototype when this pack was written. If the owner asks for changes, the architect
updates the prototype and DESIGN together and adds a line here.

On 29 November the owner changed the studio button to **Bulk import** and its destination to step 1. The four populated sheets gained the People filter panel. The blank new-employee sheet keeps its headers-only download. This ruling supersedes the original studio entry in the build handover.

## 3. Architect rulings (tell the owner at closeout, in plain words)

| ID | Ruling | Why |
|---|---|---|
| A1 | **Front end only, plus one read-only server method.** No change to what a sheet contains or to how a file is read, matched, checked, approved, applied, scheduled or undone. FACTS §L showed the browser cannot know the exact headings (pay items, one-off, leave), so `sheet_headings` is added, built from the same code as the downloads (handover §3.4). | The complaint is about the screen; the engine is proven and live ×5. |
| A2 | Five steps: What to update · Your sheet · Match columns · Review changes · Apply. "Start" is split in two; the other three keep their meaning. | One decision per step (R2). |
| A3 | **"Add new employees" becomes its own job on the screen.** On the server it is still a lasting sheet + the blank new-employee sheet. | It was a fold in the middle of another job; people arriving from Add employee could not find it. |
| A4 | When the person chose "Add new employees", the review's "add rows that match nobody as new employees" switch starts **on** (it stays off by default for every other job). | Choosing that job is the explicit opt-in the earlier owner decision asked for (opt-in per file); a second switch-flip is noise. Ask the owner to confirm at closeout. |
| A5 | The review **grid is not touched**. Only the surround is lightened (legend and hint into a popover, the lane tiles removed from this step). | Highest-risk code on the screen; nothing in the complaint is about cells. |
| A6 | The sheet preview shows real headings, at most 9 + "+n more", with grey bars for filled sheets. No real names are fetched for it. | Hero moment without a new data path or a privacy question. |
| A7 | The same component (`PbUpdatesDesk`) and its public method names stay; the flow shell is new markup inside it. | Other modules patch this component and open it (FACTS §E). |
| A8 | Step keys stored in drafts do not change; the new first step is a new view name and is never stored in a draft. | Old drafts must keep opening (FACTS §F). |
| A9 | The Updates home gets a small tidy only (job tiles + one-line hero), last, and can be dropped without affecting the flow. | Keeps the risky part small. |
| A10 | Changing the job after a file was read keeps the file as a draft and starts clean (inline strip, no dialog). Changing a reading option (month, date, leave types) re-reads the same file. | No silent loss, no dead end. |

## 4. Gotchas (inherited ones that will bite; add new ones below with the next id)

| ID | Gotcha | Source |
|---|---|---|
| UF1 | The main checkout is ~210 commits behind `origin/19.1`: read and build only from a worktree of origin. | R11 |
| UF2 | Never run tests while the live service is stopped (test mode opens the web port). | UPDATES ledger G19 |
| UF3 | OWL reads `t-as="lt"` (and other operator-like names) as an operator. Do not name loop variables `lt`, `gt`, `and`, `or`. | UPDATES ledger G60 |
| UF4 | Never build a new `markup()` per render (the DOM is re-inserted every time: flicker and lost focus). Cache icons / build once. | OWL flicker note |
| UF5 | No JS globals in templates; `_t` with a literal first argument and the exact import; one sentence per text node. | NEWHIRE ledger |
| UF6 | Sass `min()` / `max()` break the bundle: use `calc()` or `unquote`. | WS11 |
| UF7 | After JS/SCSS changes the asset attachments must be cleared per database (the release script does it); locally bundles are not rebuilt by themselves. | CLAUDE.md, NH44 |
| UF8 | A class name reused for two things silently merges their styles (the prototype's rail lost its layout when a "done" card shared the rail's `done` state class). Prefix every new class `pbu-fl-`; state classes are `is-…`. | prototype, 2026-11-29 |
| UF9 | **Outside contract of the desk:** `pb_new_hire` patches `loadHome` and calls `canHire`, `newUpdate("lasting")`, `state.joinerSheet.open`, `openJoinerSheet()`. Rename or remove one and Many at once opens a blank screen (a throw inside `onWillStart`). | FACTS §A4, §E1 |
| UF10 | `newUpdate` is bound bare in the home template, so its first argument can be a MouseEvent. Never bind it bare; treat a non-string as "no job". | FACTS §A7 |
| UF11 | The hub lens never receives `props.action`; a context deep link works only on the standalone action. The lens is remounted on every lens switch. | FACTS §A5, §E2 |
| UF12 | `UpdReview` takes `rv` once in `setup` and relies on the `t-key="state.view"` remount; its props are a closed list (an extra prop is a hard error in dev mode). | FACTS §H1 |
| UF13 | Draft step keys are a server whitelist (`match`, `review`, `apply`); an unknown key is silently replaced. `kind` is a server Selection: a new job travels only inside `choices`. | FACTS §F2, §F3 |
| UF14 | Tests read the front-end files: no `odoo` on any line of `updates_desk.xml` (comments count), no `Odoo` in `updates_desk.js` / `updates_review.js`, and `updates_desk.xml` must contain `Setting them needs the HR officer role`. | FACTS §N3 |
| UF15 | An unknown icon name renders a tick with no error. `calendarRange`, `userRound`, `eraser` exist only through the desk's own `icon()`. | FACTS §K |
| UF16 | `updates_desk.scss` is shared with the pay-run patches (`monthonly`, `payrun_oneoff`, `payrun_since`) and the year-to-date view. Grep all template files before deleting a rule. | FACTS §A1 |
| UF17 | The "N columns" count the screen shows today (`pickedColumns`) over-counts pay items and leaves out the three identity columns. Use `sheet_headings.total`. | FACTS §C3, §L |
| UF18 | A Payobook sheet carries its own pay month / date and it wins over the one picked on screen (a note line says so). | FACTS §C2 |
| UF19 | `can_hire` in the home payload does not include "nobody approves new people yet"; that refusal appears only when rows are judged or on Apply. | FACTS §D4 |
| UF20 | A new-employee sheet is an ordinary lasting file: a row that matches a person already here is applied as a change to that person. | FACTS §D7 |
| UF21 | A `.po` entry needs three markers (`#. module:`, `#. odoo-javascript`, `#: code:addons/…:0`) or the load crashes or drops it silently. Append as text; never `polib.save()`. No `.pot` in `pb_updates`; `pb_new_hire` has one. | FACTS §M |
| UF22 | A wrong service name in a component's dependencies, or a JS global in a template expression, blanks the whole web client with no server error. Browser + console before calling anything done. | UPDATES ledger G3, G47 |
| UF23 | A new asset file is not picked up by itself: add it to the manifest bundle and bump the version. | FACTS §A2 |
| UF24 | The existing-people workbook and the new-employee workbook use different heading orders. Contract start and scheme pay items can fall beyond column nine of the new-employee sheet. Reserve preview positions for required headings and a selected pay item, then display those headings in workbook order. | Baseline workbook and W3 |
| UF25 | A viewer can check a file but the existing draft service deliberately declines to save it. The switch confirmation must say that a viewer will need to choose the file again. | `updates_drafts.py` · `save_draft` |
| UF26 | Reloading the standalone Updates action after Many at once loses the extra action context. The initial visit has the studio return destination. A reload opens Updates home. | Local Chrome MCP baseline |
| UF27 | Leave cutover validation uses the desk's business date. The workstation and the person in the test company can already be on different calendar days. Take the valid date from the desk. Freeze the capture instant when comparing historical workbook signatures. | T-04, T-06 |
| UF28 | A saved draft ID can survive a later failed write. Wait for the first save and check the result of the current save before showing the Switch or Replace success path. | W5, draft save queue |
| UF29 | All five original workbooks use English identity headings in Vietnamese and Indonesian. The owner confirmed that the translated preview must preserve them verbatim. A translated browser tile does not prove that a downloaded heading is translated. Compare the preview with a workbook opened in that language. | Baseline download in both locales, Vietnamese Chrome W3 |
| UF30 | At 390 px, resizing a desktop Chrome window can silently leave a wider layout viewport. Emulate the viewport and assert its actual width before measuring the desk and the People rail. | W15 layout measurement |
| UF31 | Returning from Match with the same mapping must reuse the existing review, which holds cell fixes and opt-outs. Changing a destination invalidates that review. | W7–W9 |
| UF32 | A local role change made outside the running web server needs a registry cache signal before a browser test can verify revoked rights. A restricted user can also receive a manual matching step for a previously automatic workbook. | W9 disposable account |
| UF33 | A saved job belongs to its server kind. An older draft can contain no job at all. Reopen a lasting draft as Change existing people unless a compatible saved job says otherwise. | W11, earlier-format draft |
| UF34 | Some parts of one sheet can apply immediately while another part waits. In that case the reassurance must say which parts wait. The original outcome line stays available on the chip. | Mixed personal and pay lanes, W10 |
| UF35 | A server-supplied topic or lane name can remain in English after the browser's static labels are translated. Translate the known control caption in the client while preserving the workbook and uploaded headings exactly. | W16 |
| UF36 | An existing catalogue term used by both Python and JavaScript also needs a JavaScript marker and a static source reference. After a catalogue change clear the browser localization cache before repeating a language walk. | T-23, W16 |
| UF37 | A viewer whose lasting sheet has no permitted values stops at Review. A leave template with an eligible change exercises the separate check-only Apply state and its role explanation. | W18 |
| UF38 | The small-screen progress bar has a separate width transition. Check it along with the step panels under the system reduced-motion preference. | W14, W18 |
| UF39 | All four populated downloads already accept the Records filter payload. Pass it to both preview and download. Hiding the panel keeps its selection, while a fresh job clears it. | Bulk import follow-up |
