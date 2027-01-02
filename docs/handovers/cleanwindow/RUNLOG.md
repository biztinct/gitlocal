# CLEANWIN run log (2 January 2027)

Owner decisions: the window opens clean every time; five icons above the typing box; Clear chat keeps the
chat in Past chats; no New chat icon; Codex builds the window, Claude checks; ask before releasing. Added the
same day: make the headcount chart and reports faster; Expand opens a big window with the typing box.

| Step | Who | Result |
|---|---|---|
| Server part (own chat per opening, Past chats, delete) | Claude | reviewed by gpt-6.3-astra, faults fixed |
| C1 window | gpt-6.2-sol medium | three checks by new Opus agents, two fix rounds |
| C2 big window | gpt-6.2-sol medium | checked by Opus; five leftovers fixed by Claude |
| Speed: headcount by department counted directly, pay schemes read in batch | Claude | 129-140 s live before; 0.7 s on a made-up company of 4,500 people |
| Speed: pay reports add up in the database, each payslip's facts read once | Claude | 114 s to 21 s processor time (local, 4,500 payslips); reviewed twice by gpt-6.3-astra, faults fixed; `test_bulk_totals_match_one_by_one` |
| Browser walk 1 (1440, 1024, 360, EN and VI) | Sonnet medium | 12 faults: C2_FIX1, fixed by gpt-6.2-sol |
| Review of fix round 1 | Opus medium | four small faults fixed by Claude |
| Browser walk 2 | Sonnet medium | 11 of 12 pass; lost `.lrn-cq` style, phone targets, pinned pie axes, hint contrast fixed by Claude |
| Ticked companies: bar people count, full-page chat and saved charts sent no company selection (older, live fault) | Claude | fixed, node checks |

Tests: no new failures against the version before this work (known older failures remain in pb_learn,
pb_payai_actions and `TestEgressSeams.test_04e`).

Left as they are: after More, language switch, the chart card keeps the account's language; "How many
employees received overtime last month?" still answers with the whole headcount (older); small chart can cut
a long name at 360 px; the Welcome card can cover part of a running tour.

Released 2 January 2027, 3:56-4:08 pm Sydney, with client set-up stages 4 and 5 and help videos batch 7 (pbrel-20270102-045553-9304, 714 s down). Not done by Claude: a signed-in walk on the live sites; the live speed is to be read from the log after the first real question.
