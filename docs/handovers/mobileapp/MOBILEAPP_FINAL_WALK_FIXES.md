# MOBILEAPP — fixes from the final screen walk (23 Dec)

Uncommitted stage 5 work is in the tree; keep it. Ledger rules R1–R12, traps T1–T16 bind (read T7 before item 1).
No commit, push, deploy or stash. The word "Odoo" never in a user-visible string; easy English; vi_VN and id_ID
for any new string. Bump the manifest version of a module only if it is not already bumped in the working tree.

1. After a clock in/out from Home the address stays `/my`, so a refresh opens The wall. Keep the server behaviour
   (T7: do not change the redirect). In the page script that runs on the punch-return page, call
   `history.replaceState` to the same-language `/my/home` (keep the result message visible). Node test.
2. Phone top bar on inner pages with a back arrow: the company name is cut to "DEMO F…". At phone width show the
   PAGE title there (not the company name), one line, ellipsis only if the page title itself is too long.
3. "Sign-in and security" page shows two back arrows at phone width: keep only the app bar's.
4. Time format: the late-punch messages say "1:25 pm" while the clock card says "01:25 PM". Use the clock card's
   existing format everywhere in the offline clock texts.
5. More page: "Your pay, explained" (and "My Pay Package" if the person has it) are reachable by address but not
   listed on phone More. List every employee page the person can open, using the same rule the desktop Home
   tiles use; test.
6. Lesson: an administrator searching Learn for "phone", "home screen" or "alert" does not find the new lesson.
   Find out why (search keywords, audience, or the content not being loaded on upgrade) and fix it so it is
   found by those words by an administrator and HR user; do not undo the checker's change that keeps it out of
   PayAI's Payslips material (see MOBILEAPP_P5_CHECK.md M2). pb_learn tests must pass.

Append "Final walk fixes" to MOBILEAPP_P5_REPORT.md with file:line per item and what you could not run.
