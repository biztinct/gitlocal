# PAYAI DESK P2, fix round 3: report

**Findings 1, 3, 4, 5 are fixed. Rpc contract: same keys and states.**

**Files (`pb_payai_desk` only):** `models/payai_desk.py`, `models/payai_desk_case.py`, `desk/registry.py`, `desk/checks_approvals.py`, `i18n/vi_VN.po`, tests (new: `test_desk_company.py`, `test_desk_parallel.py`).

1. **Company.** Look, ask and dots use the record's company; the case keeps it. The count is now per person **per company** (new stored field `company_id` on `payai.desk.usage`). The record opens before the on/off check, so an unreadable record says `no_access` even when the Desk is off. A user outside the case's company gets `no_access`.
2. **Approver without a working login.** A `setup` verdict from day one, with a full support note. The safe "waiting for" answers disappear. If one yes is enough and another holder can sign in, they stay. New dot: "The person asked cannot approve yet."
3. **AI cost.** The case row is locked before any AI call, so a re-run costs nothing. Two sent questions still count as two. With six or more at once on one case, the last may get an error, without an AI call.
4. **Hard model fails:** always `unsure`.

**No new sudo.** One new SQL line: the row lock (bookkeeping).

**Tests.** Desk + settings, `pdesk_p2f` (dropped): 99 of 99 pass. On the old code the 9 tests for these fixes fail; four parallel asks made 16 calls, now 8.

**Not run.** Real AI, browser, server, neighbouring suites, Vietnamese on screen.

**Open.** Finding 2 (owner). Ledger T12 is now out of date.
