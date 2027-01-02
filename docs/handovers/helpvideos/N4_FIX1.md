# N4 fix round 1 (from the independent end-of-batch check, 30 Dec)

Same rules as the N4 brief (no commit/push/deploy; the word "Odoo" never in user-visible text; film around
cosmetic faults and list them; fix what a user would trip on). Five videos are good to ship; do not change the
recordings of approve-overtime, plan-shifts, send-payslips, change-pay. The N4 work is now committed
(458065266) in this worktree; a separate worktree is building the next batch from that commit, so keep changes
small and local.

## Must fix

T1. `office.record-a-leaver`, first caption (all languages) says "Search for Resignations" but the search is
    never shown: the video starts on the list. Either show the real way an HR officer gets there (menu path or
    the search, filmed) or change the caption to say what the picture shows.
T2. Same video, caption "In People, open Exits" (~0:53–1:03): no Exits item is visible in the People menu in the
    picture and a white "Opening your workspace" splash covers the jump at ~1:00–1:03. Show the real click
    path to Exits (the tab may be folded behind MORE — film opening it), and wait for the splash to finish
    before the caption/step starts.
T3. `office.fix-a-clock-time`, last caption (all languages) says Minh "now has eight hours for Friday" while the
    picture shows only 01:00 PM – 05:00 PM. Say what the picture shows (the saved times and that the day is no
    longer an exception), or show the place where the day's total is visible.
T4. `office.record-a-leaver`, Vietnamese picture: the Resignations list and form are almost entirely English
    (title, columns, Approve / Not accepted / Take it back, stage names, field labels, confirmation text), so
    the Vietnamese captions name things the viewer cannot find. Add the missing vi_VN translations for the
    resignation list/form/confirmation strings in the owning module's i18n (follow the repo's PO rules: the
    entry needs the right source reference type so it loads; msgfmt must pass), version bump. Then the
    captions must use exactly those words.
T5. "Show me how" makes the header taller at ≤1000 px on three of the new screens (the brief said no height
    change): Workforce → Time → Exceptions 74.5 px vs 52 px at 1000/768/390 (at 768 the round button drops
    under the "Exceptions queue" title and touches it); Workforce → Schedule at 768: 167 vs 137 px (button
    wraps to its own row); People → Exits at 768: 67.5 vs 39.5 px (wraps). Place the round button so it shares
    the existing row at every width ≤1000 px (as on Overtime, Pay out, All contracts, Add employee).
T6. People → Contracts opens "Contracts ending soon", which has no button; the button and the video's start
    are one press further under "All contracts". Show the button on the Contracts landing view too (same
    video), or start the video from the landing view and film the press to "All contracts".
T7. Learn library rows for "Exits and final settlement" (exits) and "Pay review and pay changes" (payreview)
    show no video link although their outlines do; rows that are full (Guide / Watch / Try) need the same
    treatment as the others the owner will see — add the compact "Video · <length>" as a fourth item where the
    row has room at desktop width, or say why not. The Pay review row says "Not in your menu" while its video
    is offered: do not offer a video on a row the person is told they cannot open.
T8. Matching: "An employee is leaving. What do I do?", "Someone is leaving, what do I do?", "Có người nghỉ
    việc, tôi phải làm gì?" give no video; they should give `office.record-a-leaver` (add terms + corpus lines:
    leaving / resign / resignation / quit / last day / nghỉ việc / thôi việc / berhenti / resign).

## Also (older buttons, same component)

C8. Time off at 1000 px: header 92 vs 59 px. Close a week and Runs: the button keeps its full label at every
    width (never switches to the round one) and has no tooltip; Close's header grows 48 px. Make all ten
    screens behave the same way at ≤1000 px.

## List only (do not fix, just copy into the report's leftovers list)

Raw dates "2026-12-23" / "2027-01-04…"; "1 requests", "request(s)"; "Needs you" still lists an approved
request; `{account_last4}{birth_year}` pattern shown on Pay out; breadcrumb "Payments and delivery" vs menu
"Pay out"; Vietnamese "Hết tiền" for "Money out" (means out of money) — THIS ONE fix (wrong meaning):
use the product's own term for money going out, e.g. "Tiền chi ra"; tiny unstyled Save/Close buttons and a
cut-off take-home figure in the Change pay dialog; "What changes: Pay, pay"; empty-filter text "Nothing
matches “” here"; mixed "làm thêm giờ"/"tăng ca"; blank menu labels in Vietnamese (Joiners; one Workforce
item); "Thoát khỏi cuộc trò chuyện"; Saturday column cut ("SAT 9 Ja").

Tell me which cases must be re-recorded and which seed variants (if any) re-run. Re-run the offline tests and
append "Fix round 1 (batch check)" to N4_SIX_OFFICE_VIDEOS_REPORT.md.
