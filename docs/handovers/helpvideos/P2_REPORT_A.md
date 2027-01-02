Wrote all six Batch A cases and documented the required fixtures and recorder setup in [P2_NEEDS_A.md](docs/handovers/helpvideos/P2_NEEDS_A.md).

| Case file | Steps | Checks and recording needs |
|---|---:|---|
| `start.sign-in-and-home.js` | 4 | Checks Lan’s greeting, five shifts to confirm and 39 days across both leave balances. Uses the existing seed. The first caption needs to start with the filmed sign-in. |
| `start.put-on-your-phone.js` | 5 | Checks the app name, three iPhone instructions, saved reminder and guide reopening. Needs iPhone emulation. The footage covers the in-page guide. |
| `start.turn-on-alerts.js` | 4 | Checks that alerts show as enabled on the Alerts page and stay enabled after opening More. Needs Android emulation, notification permission and working Web Push registration. Phone delivery remains unverified. |
| `answers.see-your-requests.js` | 4 | Checks the seeded approved annual leave in the full timeline and as the sole finished request under Done. |
| `answers.ask-hr.js` | 7 | Checks the submitted subject, details and status, then reads an earlier reply from Hoa. Needs one seeded answered ticket. |
| `answers.read-policies.js` | 4 | Checks the handbook title, preview, new tab and inline PDF response. Needs `pb_me_payai`, a published demo PDF and popup capture to show the document itself. |

**Caption label sources** use both `i18n/vi_VN.po` and `i18n/id_ID.po` in each listed module. The exact msgids are:

- `pb_me_portal` — `Home`, `More`, `Turn on`, `Requests`, `Done`
- `pb_me_portal_website` — `Not now`, `Put on home screen`
- `pb_ask_hr` — `Ask HR`, `Send to HR`, `All my questions`
- `pb_me_payai` — `Policies`, `Read`

All six passed `node --check` and static checks for metadata, step counts and caption timing. Actual duration and browser behavior await the orchestrator’s run. Source review confirmed the known Home behavior of combining annual and sick leave in one balance and found no additional product defect.