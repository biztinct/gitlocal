# GROUPINGS P5 — report ("Another field")

Implemented by Opus, 11 December 2026. Spec: `GROUPINGS_P5_HANDOVER.md`. Ledger: `GROUPINGS_LEDGER.md`
(GQ28–GQ34 added). Close-out: `GROUPINGS_CLOSEOUT.md` (updated).

## 1. What was built

`pb_group` 19.0.2.5.0 → **19.0.2.6.0** (no migration; nothing is written on upgrade).

| File | What |
|---|---|
| `pb_group/models/pb_grouping.py` | `OTHER_DENY_NAMES`, `OTHER_DENY_WORDS`, `OTHER_DENY_MODELS` (+ prefixes), each family commented; pure `other_field_denied(name, type, label, comodel)` (whole words of the technical name AND the English label; `_id` ignored on links unless the label says "ID"; a label naming the platform is denied); `_real_column(field)` (stored, or a delegated field whose `hr.version` twin is stored; never company-dependent or translated); on `pb.grouping`: `_tile_names`, `_other_allowed` (reader-independent rule), `_reader_may_read` (`env(su=False)` + `_has_field_access`), `_type_hint`, `_other_entry`, `_other_fields()` → `[{field, label, type_hint}]` sorted by folded label; `_catalogue_entry` falls back to an "other" entry (hint "Another employee field", icon `tag`, `custom: False`, `other: True`); `_employee_field` returns None for a non-tile field that fails `_other_allowed` (→ the existing "This field was removed" path) |
| `pb_group/models/pb_group_room_groupings.py` | `get_room` gains `grouping_other_fields` (`{field, label, type_hint, taken}`, no counting); grouping rows gain `other`; new write-gated RPC `grouping_field_peek(field_name)` → `{field, values, blank, people, sample (6, largest first), many (> 50 values), scattered (text field, ≥ 10 people with a value, distinct ≥ 80 %)}`; `start_grouping` resolves the field as the READER (not sudo), so a field outside their list is refused whatever the client sends |
| `pb_group/static/src/{js,xml,scss}/grouping_studio.*` | sixth tile **Another field** (icon `layoutList`, last); below the tiles a card with a search box (accent-folded: "chuc danh" finds "Chức danh") and the list (label + type hint; "Already a grouping" rows disabled); picking a row peeks (no save) and shows the tile chips, "For example: …" and the guidance lines; **Save and continue** makes the draft through `start_grouping`; "Pick a field from the list first." when the list is open with nothing picked; a tile click clears the list pick; a draft on an "other" field re-opens with it picked; edit mode keeps step 1 locked and the tile shows the field's name; `allTaken` counts the list too |
| `pb_group/i18n/pb_group.pot`, `vi_VN.po` | 14 new msgids, each with `#. module: pb_group`, `#. odoo-python`/`#. odoo-javascript`, `#: code:` and a Vietnamese msgstr |
| `pb_group/tests/test_groupings_p5.py` (new) | cases 1–7 and 9 (10 tests) |

### Screen words (English → Vietnamese)

Another field → Trường khác · Any other field on the employee record → Bất kỳ trường nào khác trong hồ sơ
nhân viên · Find a field → Tìm một trường · A choice list / A link to another record / Short text →
Danh sách lựa chọn / Liên kết tới một hồ sơ khác / Văn bản ngắn · No field matches. You can add your own
in Form builder. · Counting… · For example: … · This would make 63 units. That is a lot to name people
for. · Nearly everyone has a different value, so this would not group people. · Nobody has a value in
this field yet. · Pick a field from the list first. · (Python) Another employee field. None contains
"Odoo"; field labels that would are skipped.

### The deny list (summary — the code is the source)

- **Exact names**: `department_id` (built-in grouping); bookkeeping (`create_uid`, `write_uid`, `user_id`,
  `work_contact_id`, `parent_path`, `country_code`, `work_entry_source`, `ruleset_id`, `structure_id`,
  `contract_id`, `contract_template_id`, `pb_paid_by_advance_id` …); names (`name`, `legal_name`,
  `full_name_vn`); private tab (`sex`, `gender`, `marital`, `country_id` = nationality, `certificate`,
  `study_field`, `study_school`, `km_home_work`, `distance_home_work(_unit)`, `children`,
  `departure_description`); three Vietnamese labour-report columns (`bd_phsk` = health grading,
  `different_subjects`, `basic_overtime_electricity` — meaning unclear, so out).
- **Words in the name or English label**: technical (message, activity, resource, uid, version, lang,
  tz, image, attachment, rung, seen, zoho, connected, presence, last, today, the seven weekdays, token,
  password, secret…); identifiers (id, number, no, code, ref, key, barcode, badge, pin, ssn, passport,
  visa, permit, identification, citizen, insurance, bhxh, bpjs, npwp, pan, uan, esi, nric, social,
  licence, plate, vehicle, car); contact and family (email, mail, phone, mobile, private, emergency,
  address, street, zip, city, district, province, ward, commune, home, contact, spouse, relationship,
  child(ren), dependant, name); birth/age; money and statutory (bank, account, iban, salary, wage,
  money, amount, deduction, compensation, fee, fund, allowance, tax, pit, ptkp, cpf, shg, pr, si,
  enrollment, contribution, override); special-category (religion, blood, health, medical, pregnant,
  disability, ethnic, race, union, gender, sex, marital, nationality, residency, immigration,
  criminal); judgements (performance, rating, rehire, departure, review, warning, disciplinary,
  eligibility, evidence); education and earlier jobs (education, major, university, school, previous).
- **Linked models**: `res.users`, `res.partner`, `res.partner.bank`, `res.groups`,
  `resource.resource`, `resource.calendar`, `hr.version`, `hr.department`, `hr.departure.reason`,
  `hr.attendance`, `pb.person`, and anything under `ir.`, `mail.`, `bus.`, `account.`.
- **Also out**: types other than choice / link / short text; not a real column; company-dependent or
  translated fields; the five tiles and Form-builder fields (they keep their tiles); any field whose
  `groups` the person setting up is not in.

## 2. Fields offered (labels only — no employee values were read)

Read-only listing of the `hr.employee` field definitions on the live databases (11 Dec, `ir_model_fields`
only), run through the same `other_field_denied` + `_real_column` rule; the local copy and the server
clone (p0clone data) produced the identical 21 rows through the real `_other_fields()`.

**rize — 21 fields**: Absence policy family · Also reports to · Attendance calculation policy · Buddy ·
Coach · Contract Type · Country of work (leave) · Division · Employee Type · Fire Prevention Officer ·
Job level · Job Title · Job Title · Location · Manager · Overtime Status · Paid by · Safety training
group · Stand-in buddy · Trial period · Work Region.

**payobook — 22 fields**: the same 21 plus **Grade**.

A group administrator WITHOUT HR rights does not see five of them (they are HR-only fields): Absence policy
family, Attendance calculation policy, Safety training group, Trial period (HR officer) and Contract Type
(HR manager). "Job Title" appears twice: `job_title` and `job_title_text` (GQ32; in Vietnamese they read
"Chức danh" and "Công việc Tiêu đề"). Vietnamese labels exist for 15 of the 21; the other six show in
English to a Vietnamese reader (the field's own label has no Vietnamese).

## 3. Deviations from the handover (and why)

1. **Picking a list row only PEEKS; Save and continue makes the draft.** The handover said picking "behaves
   exactly like picking one of the five tiles"; a tile click makes/re-aims the draft at once. For the list
   that would delete and rebuild the draft's units on every row a person tries while browsing. Test case
   10 already reads "pick → chips → Save and continue", so the save sits there; it is the same
   `start_grouping` call, steps 2 and 3 are unchanged.
2. **One extra guidance line**, shown only when true: "Nobody has a value in this field yet." (a field
   with zero values cannot be created — the old refusal — so the person learns it before step 2).
3. **A "For example: …" line** (up to six value labels from the peek, largest first) under the chips — the
   handover's peek returns `sample` but did not place it; a live preview beats a description (rule §5.4).
4. **The deny list is wider than the handover's list**, privacy first: education and earlier jobs,
   judgements (performance, rehire, departure reason), statutory statuses that reveal residency, family or
   ethnicity (Singapore CPF / PR / self-help fund, Indonesia PTKP, Vietnam SI enrolment, tax regimes), home
   address parts (district, province, ward), the weekday-location fields, "Advance paid by", and three
   Vietnamese report columns whose meaning is unclear. Links to user accounts (HR responsible, the four
   approver fields, HR business partner) are out — the values are logins, not a way to group.
5. **`_employee_field` applies the deny rule** (reader-independent) so "a field that later lands on the
   deny list" really follows the "field was removed" path: the grouping places nobody, its tile says the
   field was removed, it can be put away. For the five tiles and Form-builder fields nothing changes.
6. **The peek also accepts a tile field** (same gate as `start_grouping`), and carries `many` /
   `scattered` computed server-side so they are testable.

## 4. Tests

| # | Case | Result |
|---|---|---|
| 1 | `_other_fields()`: no tile, no `department_id`, no Form-builder field; a choice (`x_zq_band`), a link (`parent_id`) and short text in; every row an allowed type and a real column; named examples of every family absent (more than 20 of them exist in the test database); plus the pure rule on 25 deny and 7 allow examples (incl. "company" ≠ pan, "shipping" ≠ pin) | pass |
| 2 | a field restricted to system administrators: offered to the superuser, NOT to a group administrator (list, room payload); `start_grouping` and the peek refuse it for them | pass |
| 3 | peek on a fixture: 3 values, 1 blank, 5 people, sample largest first; a link's sample is the manager's name only; refuses `private_email`, `barcode`, `name`, `department_id`, unknown, `''`, `create_uid`; HR user without the write right → AccessError; switch off → refused. 3b: 52 distinct texts → `many` and `scattered`, sample of 6; a choice field is never "scattered" | pass |
| 4 | `start_grouping('x_zq_band')` → draft (`other: True`, label and name "ZQ Band", units Alpha/Bravo/Charlie, 1 no value) → publish → listed as taken, second start refused → `scope_key_for` and Try a person ("ZQ P5 Ana" → Alpha) → `scope_options`; a link field (`parent_id`) groups by manager; with the field forced onto the deny list: `_field_missing`, nobody placed, room row "field missing", put away works | pass |
| 5 | `start_grouping` on `private_email`, `name`, `barcode`, `user_id`, `create_uid`, unknown → "Pick one of the fields on the list."; no grouping row written | pass |
| 6 | Vietnamese label from the field's own translation ("ZQ Dải"); type hint translated; GQ19: made in English, read in Vietnamese as "ZQ Dải" (screen name and route phrase); a typed name is kept | pass |
| 7 | `get_room` with a live grouping: `_value_counts_for` spied — called for tiles and the live grouping only, never for an "other" field; list rows carry exactly `field, label, type_hint, taken` | pass |
| 8 | suites `pb_group`, `pb_approval_config`, `pb_lifecycle` vs the base commit — see below | same failures |
| 9 | the 14 new msgids in the `.pot` and `vi_VN.po` with all three markers, an occurrence, a Vietnamese msgstr, no "Odoo" | pass |
| 10 | Chrome, local + server clone — see §5 | pass |

**Case 8.** Local copies of `tf2_p7_walk` upgraded to the base commit `6122d6241` (`grp5_base`).

| Run | Tests | Failed + errors |
|---|---|---|
| base `6122d6241` (pb_group from a snapshot directory) | 436 | 6 + 4 |
| P5 `b3b88d119` (= `aaa2b0356` for pb_group) | 446 (436 + 10 new) | 6 + 1 |

The 7 red tests outside `pb_group` are the same in both runs with identical assertion texts (hashed after
normalising paths and numbers): the GQ3 set (`test_u10` inbox error, seed re-run, approval colours, three
Vietnamese catalogue checks) and `test_wf2p5b_p1_english_is_byte_identical`. The 3 extra base errors are
artefacts of running the base `pb_group` from a snapshot directory (`FileNotFoundError` on
`../pb_import_kit/…`, GQ34); `pb_group` itself: **69 tests, 0 failed, 0 errors** on P5 (base P4 had 0).

## 5. Chrome (case 10)

Headless Chrome over CDP from Node 24 (GQ9), console listener on every page: **no console message on any
page** in any run. Phone = 390 px emulated.

**Local** (`grp5_ui`, DEMO walk admins EN/VI):
- EN 1500: Add a grouping → nine tiles, **Another field** last → list of 21 → empty search shows "No field
  matches. You can add your own in Form builder." → "manag" → **Manager** → chips "2 values · 20 people
  blank", "For example: Budi Santoso, Tan Wei Ling" → Save and continue → units (8 people / 2 people / No
  value 20) → Create → "Manager is ready" → People & backups **Split by: Departments · Manager · New
  grouping** → route step picker "for the whole company | for the person's department | for the person's
  manager".
- VI 1500: "chuc danh" (no accents typed) → **Chức danh** → "9 giá trị · 13 người còn trống" → created →
  Split by "Phòng ban · Quản lý · Chức danh" (the English-made Manager reads "Quản lý", GQ19) → picker
  "… theo quản lý của người đó | theo chức danh của người đó"; a taken field shows "Đã có cách chia".
- EN 390 and VI 390: single-column tiles and list, peek chips, no sideways scroll.
- Draft behaviour: Company tile → Another field: only the Another field tile looks picked; Save and
  continue with nothing picked → "Pick a field from the list first."; pick Work Region → units → back to
  step 1: list open with Work Region picked and its chips; leave, come back through "Unfinished —
  continue": same; Discard works. Edit units on the live Manager grouping: step 1 locked ("This grouping is
  in use…"), tile "Another field · Manager", no list. (This walk found that a tile click left the old list
  pick behind — fixed before the commit.)

**Server clone** (`ops/claude_clone.sh` from p0clone, commit `b3b88d119`): upgrade **0 ERROR/CRITICAL**,
pb_group 19.0.2.6.0, switch '1'; clone-only DEMO admins EN/VI. EN 1500: Another field → "job title" (two
rows) → Job Title "1 value · 11 people blank" → units → Create → Split by "Departments · Job Title · New
grouping" → picker "… for the person's Job Title". VI 1500: list in Vietnamese, Quản lý peek, Split by
"Phòng ban · Chức danh", picker "theo chức danh của người đó". EN 390 and VI 390 (list, peek, picker): no
sideways scroll. **Clone dropped** (service inactive, database gone, `/tmp/claude-clone` removed;
START/DONE and the fixtures NOTE in `/opt/deploy-notes.md`). Local server stopped, local copies dropped,
screenshots deleted.

## 6. Release

Released on Saturday 12 December 2026 at 4:59 pm Sydney. The combined release
`pbrel-20261212-055108-8950` at `a52631b55` returned OK. All five databases installed
`pb_group` 19.0.2.6.0 and `pb_approval_config` 19.0.1.14.1. Each upgrade logged zero errors.
The groupings switch stayed on in each database. Grouping, blocked-request and active scheduled-job
counts matched their pre-release values. The service was down for 7 minutes 38 seconds.
Live Chrome showed the searchable “Another field” list and the grouping labels on the trip route.

## 7. Commits on 19.1

- `aaa2b0356` GROUPINGS P5: "Another field" — split people by any suitable employee field (tested and
  clone-checked as `b3b88d119` before a rebase onto `ad921a71f`, which touched only `pb_approval_config`;
  the `pb_group` tree is identical)
- GROUPINGS P5: report, close-out, ledger GQ28–GQ34 and the pending row — see git log

## 8. New gotchas

GQ28 (custom field `groups` unimplemented), GQ29 (`_has_field_access` and sudo), GQ30 (stale JS bundle on a
running local server), GQ31 (whole-word deny list catches harmless words), GQ32 (two "Job Title" fields),
GQ33 (Title Case label in route sentences), GQ34 (base run from a snapshot directory).
