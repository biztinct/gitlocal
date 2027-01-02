# HELPVIDEOS — product screen fixes from the second review (28 Dec 2026)

Three independent reviewers watched all 68 re-recorded help videos frame by frame. This brief lists the faults that are in the
PRODUCT SCREENS (not the video scripts). Fix them in the product modules of this worktree (branch `helpvideos`).

## Rules (binding)
- Do NOT commit, push, deploy, or touch `tools/help-video/` (another worker is editing it right now). Do not start agents.
- White-label: the word "Odoo" must never appear in any user-visible string (labels, help, messages, translations). Never rename
  technical identifiers.
- All user-facing text in very easy English; Vietnamese and Indonesian natural and consistent. Reuse existing Payobook styles
  and components; no new colours or fonts.
- Translations: add/correct entries in the module's `i18n/vi_VN.po` and `i18n/id_ID.po`. An upgrade does NOT overwrite stored
  translations of existing `model:` / `model_terms:` terms: when you CHANGE an existing msgstr of such a term, add a targeted
  post-migration that updates only those terms (pattern: `pb_ask_hr/migrations/19.0.1.2.0/post-nav_p3d_reload_terms.py`,
  and `pb_close/migrations/19.0.1.4.3/post-migrate.py`). Never use `_update_translations`, `_load_module_terms` or `overwrite=True`.
  Code terms (`code:` python/javascript) load from the .po and need no migration.
- Bump the manifest version of every module you change (one patch step) and keep any version assertions in its tests in step.
- Add or update a focused test where the module already has tests for that area. You cannot reach the practice database from
  your sandbox; write tests so the operator can run them, and say exactly which to run.
- No absolute local paths in committed files. Find each string by searching the repo for the quoted text; do not guess modules.

## Must fix
P1. Back-office Time Off approvals: after Approve, the right-hand "Needs you" panel still shows the approved request with count 1
    and live approve/refuse buttons. It must refresh (count and list) after approve/refuse, without a page reload.
P2. Sign-in page, Vietnamese: placeholders "Enter your email" / "Enter your password" stay English. Translate (vi and id).
    Indonesian sign-in button reads "Log masuk" (Malay): must be "Masuk". Vietnamese footer link "Legal" reads "Hợp pháp": "Pháp lý".
    (These may be base-system terms; override them in the existing Payobook debrand/portal module that already carries sign-in
    page translations, not in the base system.)
P3. Employee overtime list (/my overtime), vi and id screens: the overtime type name shows in English
    ("Vietnam — Weekday Overtime"). Show the translated name (make the name translatable or translate the shipped records),
    and fix the status badge: en label must read "Waiting for approval" (sentence case) and the badge must not break into a
    ragged 2–3 line pill at 390 px.
P4. Employee clock-fix request list, Indonesian: status shows English "Submitted". Translate (vi already "Đã gửi" — also make
    vi sentence case "Đã gửi", not "Đã Gửi").
P5. Ask HR (employee), Indonesian wording:
    - attachment help "masing-masing hingga 3, 10 MB" → clear "Maksimal 3 file, masing-masing hingga 10 MB" (check the en source
      and vi too).
    - "Sorted it another way?" → meaning is "Solved it some other way?": id "Sudah teratasi dengan cara lain?"
    - relative date "2 beberapa hari yang lalu" → "2 hari yang lalu".
    - notice under a reply "jawab HR. Balas jika…" → "HR sudah menjawab. Balas jika…".
    - use "HR" everywhere (not "SDM"); "1 sudah menjawab" → "1 sudah dijawab"; filter "Buka" for open questions → "Terbuka".
P6. My Leave (employee), Indonesian: help under "Pengajuan saya" says "tarik atau batalkan dan tanyakan lagi" → "…dan ajukan lagi".
    English label "Waiting Approval" → "Waiting for approval" (same words as the Requests page).
    Vietnamese "Tính Nửa ngày" → "Tính nửa ngày".
P7. Employee page top title is cut off at 390 px on many pages ("Ask HR: ne…", "My Timesh…", "Chi tiết phiếu…", "Kebijak…",
    "Lemba…", "Absen …", "Hari lib…"). Fix once in the shared employee page header so a long title wraps to two lines or scales
    down instead of being cut; check it does not push the language or bell controls off screen.
P8. Employee timesheet at 390 px: the "Request a fix" links are cut at the right edge and each date wraps over 4–5 lines;
    in the clock-fix request list the requested time next to the status is cut ("08:00 AM – 0"). Make these readable
    (date on one line in short form, link fully visible, time range fully visible or wrapped whole).
    "1 day missing" on Home/timesheet must open the week that contains the missing day, not the current week.
P9. Time format on vi and id employee pages: clock page, clock-fix time pickers and shift times show AM/PM ("03:54 PM") while
    Home uses 24-hour. Use the user's language time format consistently (24-hour for vi and id). Indonesian clock page
    "Kam 24 Des 2026 di 05:00 PM" → "… pukul 17.00"; "Terakhir keluar" → wording consistent with "absen pulang".
P10. Number format on vi and id employee leave pages: balances show "9.0", "29.5" — use the language's decimal comma (and no
    trailing ".0" if the en page hides it). Back-office pay runs vi: "₫50.2 triệu" → "₫50,2 triệu".
P11. Indonesian naming consistency on employee pages: timesheet is "Lembar waktu" everywhere (not "Catatan waktu saya");
    manager is "atasan" everywhere on the clock-fix form (not "manajer"); shift is "sif" consistently; overtime table columns
    "Nilai"/"Sebenarnya" → natural words (e.g. "Tarif"/"Aktual"); phone-app guide "Dinding"/"Alamat-Alamat" → natural words
    for the en source terms (read the en source first).
P12. Vietnamese: payslip list card "Tiền lương ròng" → "Lương thực nhận" (same as detail page); "bản PDF theo chủ đề" →
    natural wording for the en source; Home greeting should use the given name like en/id if the en template does;
    Requests tab "Yêu cầu" vs page heading "Đơn của tôi" → one term; leave calendar weekday headings "T T T T T T C" →
    "T2 T3 T4 T5 T6 T7 CN".

## Fix if small (skip and report if not)
S1. Payslip detail: "Amount" heading not aligned with the amounts. Home card "HR answered your question" subtitle cut with "…"
    on vi/id (allow two lines). Phone-app guide: logo squeezed too small; "Off" value breaks inside the word on vi/id.
    Clock page round button small text touches/overflows the circle on vi/id.
S2. Public holidays (employee): heading pushed right beside the small "Time off" label; company card shows a bare "0"/"1"
    with no label. Leave "Add it" button tight against the help text above.
S3. Back-office vi: right-hand approvals panel says "Sick leave" (untranslated leave kind) while the main card says "Nghỉ ốm";
    Add employee "Tại Vietnamese / Tiếng Việt" → "Bằng tiếng Việt"-style wording; country "Vietnam" vs "Việt Nam";
    pay scheme called three things ("Chế độ lương", "chương trình lương", "chính sách lương") → one term ("Chế độ lương");
    pay run "đợt lương" vs "kỳ lương" → one term; Add employee review list says asked "by a link" while also saying no welcome
    link is sent (fix the contradiction in the source text); en Time Off green button reads only "Apply for";
    "Input changes" heading sits on its box border.
S4. Tax page (employee) at 390 px: the month column scrolls away so the highlighted amount has no month — keep the first
    column sticky.

## Report
Write `docs/handovers/helpvideos/P6_REVIEW2_PRODUCT_FIX_REPORT.md`: per item fixed / skipped (why), files and versions changed,
migrations added, tests to run, and anything the operator must check on screen.
