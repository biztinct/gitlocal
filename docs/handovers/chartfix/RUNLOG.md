# CHARTFIX run log (28 Dec 2026, Sydney)

Owner report on rize: "Show headcount by department as a bar chart" got "Which screen do you
mean?"; a tapped follow-up about a bar chart got the command list; bars all one colour.
Route chosen by the owner: orchestrator does it, independent checks.

| Task | Who | Model, effort | When | Checked by | Sent back |
|---|---|---|---|---|---|
| Diagnosis, fix, tests (commit 3ef048a69) | Orchestrator | Claude Fable 5.2 | 1:20-2:00 pm | see below | - |
| Code check, round 1 | New agent | Opus 5.5, high | ~1:35 pm | - | FIX FIRST: unmarked "do thi" caught the name Do Thi; "What can you do?" chip lost its card; refusals and orders with chart words skipped. Fixed: rule applies only when the phrase table finds nothing or a look; marked "do thi" only; chip exempted. |
| Chrome walk on local copy (first version) | New agent | Sonnet 5.5, medium | ~1:35 pm | - | All steps passed. Not re-walked after the later, smaller changes (JS follow-up change was removed; colour function re-checked in node). |
| Code check, round 2 | New agent | Opus 5.5, high | ~1:50 pm | - | FIX FIRST: "payroll ... as a bar chart" still hit run_status; forcing ask_only on tapped follow-ups lost status cards; "Suggest a chart" screen. Fixed: run_status gives way too; follow-up JS change removed; screen added to the door list. |
| Tests | Orchestrator | - | - | 6 new tests pass; wider suite: same 49 failures with and without the change (local copy has no AI provider) | - |
| Server clone | Orchestrator | - | ~1:55 pm | upgrade 95 s, 0 errors, backend scripts build, rule verified in shell; clone removed by hand (clean-up tool refused: stale registration) | - |

Open: a chart drawn by a real AI model after the change; signed-in live walk; the full-page PayAI chat
and the drawer still send tapped follow-ups down the normal path (only the chart rule and the new
prompt wording protect them); rounds after the second check were verified by tests, not by a third checker.
