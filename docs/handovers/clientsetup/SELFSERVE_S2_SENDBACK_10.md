# SELFSERVE S2 — send-back 10 (browser walk of the release state; small screen faults)

The fifth security pass found the OFF state safe to release (one stray `@api.model` on
`res.users.reset_password` was removed by the orchestrator: keep it removed). Full tests of the
send-back 9 delivery are running. A browser walk of the screens with the switch OFF passed every
step (question sets, saved mix, usual choices, keep all, 390 px, contrast, focus, no console
error) and found the small faults below. Fix these only; do not touch the client-apply code in
this round (its own list comes after the release is cut). Report under "Send-back 10".

1. **"Choose something else" throws the usual choice away before anything is saved.** On a
   usual-choice question, pressing it, changing nothing and reloading leaves the question under
   "Your answers" as "Not answered", and "Keep all" drops from 5 to 4. The usual choice stays
   offered until the client SAVES a different answer; pressing "Choose something else" only
   opens the editor. A client who saved a different answer can still get the usual choice back
   ("Use the usual choice instead") while the answer is not confirmed.
2. **An empty grey bar under the question title** on questions with a usual choice: the result
   line `p[data-usual-result]` is displayed although it is `hidden` (a style overrides the
   attribute). Hidden means not rendered.
3. **"Saved in settings" after keeping a usual choice** is untrue and frightening: nothing is
   saved in settings. Two cases, two plain lines: when the usual choice is what the site already
   does — "This is how your site works today. Nothing needs to change."; otherwise — "Saved as
   your answer. Our team checks it before changing anything." Check every other place the page
   says "settings" about a kept answer (the step line "Draft for your administrator" is fine).
4. **Missing space or break** on the plan screen: "Essential27 answered questions will be
   hidden." → the set name, then the sentence on its own line.
5. **Applying a set is sometimes one press and sometimes two** (no "Apply the set" step when no
   answered question would be hidden). Keep one press when nothing is lost, but always confirm
   what happened in one line that stays until the next action: "Essential is in use: 108
   questions in 8 topics." When answered questions would be hidden, keep the second step and
   say how many.
6. **A stale line**: "Kept 1 usual choice." stays after the client picks a different option.
   Clear it on any later change of that question.
7. **"Keep all" leaves some questions under "Usual choice ready" with no word why.** After the
   press say: "Kept 4. 2 more need a look because they depend on your own details. Open them to
   keep or change." and mark those two in the list.
8. **Usual choices shown as field : value** are hard to read: "Days run out after year end
   (months) · Never". Where a usual choice is shown to the client, write a short sentence
   ("Unused days never run out.") — go through the usual table and give every choice whose
   display is a label-and-value pair a sentence in en / vi / id. Do not change the wording of
   the questions themselves in this round.

Tests for 1, 3, 6 and 7 (server side) and a page test for 2. Same rules; only
`pb_client_setup`; do not commit or push; bump the version.
