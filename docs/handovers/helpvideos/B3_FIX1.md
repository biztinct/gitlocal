# HELPVIDEOS batch 3 — fix round 1 (after the end-of-batch check)

Worker brief, stands alone. Worktree `hv-batch3`. Do not commit, push, deploy, run the app, the recorder or a
database. White-label: the word "Odoo" never appears in anything a user can see or hear. Minimal product
fixes, each with a test and a version bump; never widen access; never change pay, time or leave results.
Another session works in `hv-batch4` on batch 4 files only: do not add batch 4 work here.

## MUST FIX
1. **Back-office video player cuts long captions off at the right edge** instead of wrapping (seen at
   1440 × 900 as the office user: "…Check the bank details nex"). The employee player already positions
   captions so they wrap; the back-office player (`pb_help_videos/static/src/office.*`) does not. Affects
   captions longer than about 68 characters: about 310 of 2,561 lines across all office videos and
   languages. Make office captions wrap to two lines inside the picture at every window size from 320 px to
   2560 px, same look as the employee player, never covering more than the bottom strip. Add a test.

## A user would trip on these
2. PayAI matching misses (add terms + corpus lines; keep neighbours right):
   "someone has a new manager" → change-a-manager; "someone passed probation, what do I do" →
   decide-a-probation; "I have a spreadsheet of new phone numbers" → update-people-from-a-file;
   "a new hire needs to send us their details" → ask-a-new-starter-for-details (today it offers
   add-an-employee, wrong).
3. People → Joining (pb_joining), for a starter with a mobile number and NO email:
   a. "Send a reminder now" only copies a message ("Message copied. Paste it into WhatsApp or a text.") but
      then records "Reminded 1 times". Do not count a copied message as a reminder sent: label the button
      for what it does in that case ("Copy a reminder") and record it truthfully ("Reminder copied …") or
      not at all. Fix "Reminded 1 times" grammar (1 time / n times; vi, id too).
   b. Step 2 says "They have started. Reminders run by themselves." — untrue when there is no email on
      file. Show wording that is true for that case ("No email on file: remind them yourself.").
   c. Right after inviting, the list says "0 people joining" while the new card shows; it reads 1 after a
      reload. Refresh the count after the invite.
4. Vietnamese: the People side menu item for Joining and the Workforce side menu item seen in the Vietnamese
   pictures of see-who-is-late / upload-a-punch-file have an icon but no visible label — add the labels
   (find which items; use the words the breadcrumbs already use, e.g. "Gia nhập"). Documents tab open button
   "Chế độ xem" → "Xem". Caption in renew-or-end-a-contract (vi, ~80 s) says "danh sách bàn giao" while the
   screen says "Danh sách việc cần làm khi nghỉ việc": make the caption use the screen's words.

## In the videos (fix in case scripts / cue placement; say exactly which need a re-record)
5. `office.prepare-for-a-joiner`: caption at ~22–27 s sits on the "First-day details" button being pressed;
   proof at the end is only "Saved" — end on the saved details visible again if the screen can show them.
6. `office.keep-a-document-on-file`: caption at ~39 s covers the lower half of the drop area.
7. `office.renew-or-end-a-contract`: caption at 80–85 s says pressing opens the leaving checklist, which is
   never shown — either show it or reword to what is shown; end proof should let the viewer see the choice
   made if the screen offers it. Add one plain sentence that the person is paid up to the end date only if
   that is what the product does (check the code; otherwise say nothing about pay).
8. `office.change-a-manager`: about 10 s (66–76 s) with an Undo notice and no caption — add a caption or
   shorten.

Everything else from the check is on the film-around list (I will paste it into `B3_NEEDS.md`): do not fix.

End with: which cases to re-record (and languages), whether a re-seed is needed, tests run, versions bumped.
