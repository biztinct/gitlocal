# N2/N3 fix round 1 (from the independent on-screen check, 30 Dec)

Same rules as N2_N3_PAYAI_LEARN_BRIEF.md (no commit/push/deploy; the word "Odoo" never in user-visible text;
easy words; en+vi in the back office, en+vi+id on employee pages). Everything else in the check passed.

1. **"Open the lesson" under the new leave-approval answer opens the wrong lesson.** As an administrator on
   Payroll → Runs, ask "How do I approve leave?", press "Open the lesson": it opens the Runs lesson, and the
   answer is headed "About this screen" while on Pay runs. Cause: the new answer in
   `pb_learn/models/learn_helper.py` is marked as a screen answer (`source_kind: screen`, `key: screen:wftimeoff`)
   and `openLesson` in `coach.js` (~1983) uses the current screen. Make the answer not claim to be about the
   current screen unless the person IS on the Time Off screen; "Open the lesson" must open the time-off lesson
   (station `wftime`) or not be shown.
2. **Vietnamese menu name wrong.** The answer says "Mở Lực lượng lao động"; the side menu and page heading say
   "Nhân sự". Use the words on the screen (check the vi_VN translation of the Workforce menu / hub heading in the
   repo and use exactly that; tab "Nghỉ phép", "Hàng chờ phê duyệt", "Phê duyệt" are right).
3. **Near-miss wordings get pay-run text with the leave video**: "How do I approve leave for Lan?",
   "Can I approve holiday for my team?", "approve leave". Widen the leave-approval answer safely to plain
   variants (approve leave / time off / holiday / day(s) off / vacation, with optional "for <name>" / "for my
   team" / "a request", en + vi), keeping the existing rule that pending-decision and capability checks run first.
   Add corpus lines. Do not capture "approve the run", "approve payroll", "approve overtime", "approve a trip".
4. **Employee page buttons 40 px high** when on one line (`pb_me_payai` ask_policy.scss): make the new video
   buttons min-height 44 px. (Leave the older Ask buttons alone.)
5. **Length wraps alone on a phone** ("· 32 s" on its own line): keep the separator and the length together and
   let the title wrap (non-breaking join / nowrap span on the length).
6. **Drawer or Learn switched to Tiếng Việt on an English account**: the button text is Vietnamese but the video
   opens in English. When the drawer/Learn language is known, open the player with that language as the starting
   picture/voice/caption choice if that recording exists, unless the person has a saved choice. If the player
   cannot take a starting language cleanly, say so and leave it.
7. **Two "Watch" buttons side by side** in the Learn library row ("Watch" = walkthrough, "Watch the video"):
   in library rows label ours "Video · <length>" (vi: "Video · <length>") with the play icon, and keep the
   full "Watch the video · <length>" in the outline.
8. **Loose matches.** "do not lock the week" offers the close-the-week video; "how do i add an employee bank
   account" offers the add-employee video. Negations ("do not", "don't", "không", "jangan", "tidak") give no
   video; a question about a specific sub-thing of a person's record (bank account, address, salary, contract,
   photo, manager…) does not get the add-employee video. Add corpus lines (positive and negative).
9. **Lengths in Help → Help videos (back office) and the employee directory show "101 s"**, the new chips say
   "1 min 41 s". Use the same friendly format everywhere a length is shown (en/vi/id), one shared formatter per
   front end; update pinned tests.

Re-run all the offline tests from the brief and append a "Fix round 1" section to
N2_N3_PAYAI_LEARN_REPORT.md with real results.
