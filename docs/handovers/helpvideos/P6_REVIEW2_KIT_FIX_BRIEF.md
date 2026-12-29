# HELPVIDEOS — video script, caption and practice-data fixes from the second review (28 Dec 2026)

Three independent reviewers watched all 68 re-recorded help videos frame by frame. This brief lists the faults in the VIDEO
SCRIPTS, CAPTIONS and PRACTICE DATA. Work only in `tools/help-video/` (another worker is editing the product modules right now;
do not touch them). Do NOT commit, push or deploy. Do not start agents. No absolute local paths in files.
White-label: the word "Odoo" must never appear in any caption, title, spoken line or seeded text.
Captions: very easy words, short; each caption must name what is on screen in the SCREEN's language, and the thing it names
must be visible and outlined for most of that caption (target visible from the first third to the end).
The product worker is changing some labels (listed at the end); make assertions tolerant or update them so both agree.

## Scripts (timing and visibility)
K1. office.add-an-employee: caption 8 ("leave sign-in on Not yet") plays over step 3 before the sign-in choice is on screen —
    scroll to and outline the choice first, hold it for the caption. Captions 3 and 4: open the team / job list so the named
    option is seen being picked. Caption 9: outline must not cut through the help line; show the switch clearly off before
    scrolling. Caption 12: either say "Click Add Linh" or do not outline it without a caption. Caption 9 wording (all three
    languages): say plainly that turning it off means no letter is prepared now. Caption 13 vi: include "without a sign-in".
    Caption 7 id: "Masukkan gaji bulanan yang disepakati. Di sini delapan belas juta dong."
K2. office.approve-leave: clear keyboard focus from the Filters button before recording (purple focus ring competes with the
    outline). Caption 9 en: "just this request" (no "her"). Caption 3 vi/id: "Trạng thái là …" / "Statusnya …" and use the
    status word shown on that screen's language. Caption 10 depends on product fix P1 (the Needs you panel refreshes) — keep the
    final check asserting the panel is empty.
K3. office.close-the-time: caption 10 add "unless you reopen the week" (all languages). Caption 2: pointer dot must not cover
    the arrow it points at (offset the dot or outline the arrow).
K4. office.run-a-pay-run: en tab row partly cut under the header at start — scroll so it is fully visible. Caption wording:
    4 id use the Indonesian term used on the chapter title, not "pay run"; 5 id the pay run (not the wages) is a draft;
    6 vi make clear tax and insurance belong to deductions only; 7 id include "full/exact amount"; 8 vi use "khóa" as on screen.
K5. answers.read-policies (all): after "tap Read" actually open the guide and hold on it for the last caption.
K6. time.read-your-timesheet (all): caption 5 says swipe sideways but all columns are visible and no swipe happens — either
    perform a visible swipe where the table really overflows, or change the caption to what is shown.
K7. time.ask-for-overtime (all): caption 4 "choose the kind of overtime" — outline the field and show the choice.
K8. pay.see-your-tax: en and vi captions must also say to swipe the table (id already does), and the swipe must be visible.
    pay.open-your-payslip: vi/id captions on the EN screen must use the screen's own word ("Net pay") as other captions do.
K9. start.sign-in-and-home: caption 3 — picture moves on before the caption ends (hold); caption 5 — outline cuts through
    "More"; widen it. start.put-on-your-phone vi: the reopened guide shows for about one second — hold it for the caption.
K10. leave.*: add-a-document 5 (file not visible until the end), ask-for-days-off 3 (id) and 6 (vi, id), ask-for-half-a-day 2
    and 6 (en), see-where-your-request-is 4 (outline lasts 1 s of a 6 s caption): scroll/select BEFORE the caption starts and
    keep the outline for the whole caption; the Send button must be clear of the bottom menu. ask-for-half-a-day 2: name sick
    leave as the example. see-where-your-request-is 4 vi: use "Nhãn" as in caption 3. Indonesian captions: say "pengajuan"
    (as on screen), not "permintaan". time.see-and-confirm-shifts id: say "sif" as on screen (product is settling on "sif").
    answers.ask-hr 2 (all): the box is labelled Details (optional) — name the box as labelled.
    time.fix-a-clock-time 3 vi: restore "One day has no clock time".

## Practice data in the viewer's language
K11. Seeded sample content is English on vi/id screens: the earlier HR question and HR's reply ("Where can I see my
    payslips?" …), the request title in the Requests list, the policy document title and preview, the holiday "Sample company
    holiday", leave reason "Medical appointment", department "Sales", extra fields "Shuttle route"/"Uniform size" and their
    help, pay line names (Basic salary, Lunch allowance …). Where the field is translatable, seed vi and id values; where it
    is plain text typed by a person, the recorder may set it per screen language before recording (the seed already runs per
    snapshot — keep seeds idempotent and the self-checks passing twice in a row). Pay run name "Sunrise · 2026-12" → a friendly
    name such as "Sunrise · December 2026" if the name is seeded by us.
K12. Normal days show 8.0 scheduled but 9.0 worked (looks like a mistake): seed punches so a normal day reads 8.0 / 8.0
    (respect the break), keeping the one missing day and the overtime example intact.
K13. The "Show me how" button shows a video length; after re-recording make sure the catalogue lengths come from the new
    run.json files (say how to regenerate).

## Labels the product worker is changing (keep scripts in step)
"Waiting Approval" → "Waiting for approval" (My Leave, overtime badge); Indonesian sign-in button → "Masuk"; id timesheet →
"Lembar waktu"; id status "Submitted" → translated; vi "Đã Gửi" → "Đã gửi"; vi payslip card → "Lương thực nhận";
times on vi/id pages become 24-hour; decimal comma on vi/id leave balances; "1 day missing" opens the week with the missing
day; long page titles wrap instead of being cut.

## Report
Write `docs/handovers/helpvideos/P6_REVIEW2_KIT_FIX_REPORT.md`: per item done / not done (why), and what the operator must run.
You cannot reach the practice app from your sandbox; the operator records and sends failures back.
