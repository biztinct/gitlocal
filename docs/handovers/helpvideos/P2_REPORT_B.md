Batch B only. I added six employee leave cases with English, Vietnamese and Indonesian captions.

| Case file | Steps | What it checks |
|---|---:|---|
| `leave.see-days-left.js` | 4 | Lan has 9 annual days and 30 sick days left. She has used 3 of her 12 annual days. |
| `leave.ask-for-half-a-day.js` | 7 | The preview deducts half a day. The saved afternoon request is waiting for approval. |
| `leave.add-a-document.js` | 5 | The chosen filename appears before saving, then appears as a link on the request. |
| `leave.see-where-your-request-is.js` | 4 | The upcoming request is waiting for approval. The older request is approved. |
| `leave.withdraw-a-request.js` | 4 | The same request changes from waiting for approval to cancelled. |
| `leave.holidays-and-who-is-away.js` | 7 | The public holiday appears on the seeded date. The leave calendar shows Mai Le on her approved day off. |

[Batch B seed requirements and caption sources](docs/handovers/helpvideos/P2_NEEDS_B.md) lists the half-day setting, shared waiting request, sample holiday, and exact Vietnamese and Indonesian `.po` msgids.

All six files passed `node --check` and case-loader validation. No kit changes are needed. The upload case uses Playwright’s file input with an in-memory sample PDF, so the native file picker is outside the recording. Browser behavior and recording lengths remain unverified pending the orchestrator’s run. The leave request list displays dates in `YYYY-MM-DD` across languages.

No commit, deployment or screenshots for this batch.