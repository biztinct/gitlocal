# Repository operating instructions

## First action in every work session

Before starting requested work, Codex, Claude and other operators must fetch the current main branch and read the shared deployment log: `git fetch -q origin 19.1 && git show origin/19.1:docs/deploy/PENDING.md`. This includes resumed sessions and worktrees based on older commits. If the log cannot be read, say so before assuming the queue is clear.

If anything is pending, make the first owner-facing update a plain-English list of what is waiting, why, and whether it is ready. During ordinary release hours before 7:00 am Sydney, announce the ready releases and proceed under the owner's standing permission. From 7:00 am, and outside those hours, ask whether to deploy the named ready changes now or leave them queued. Wait for the owner's explicit answer before releasing from 7:00 am or outside hours. An owner hold or an unresolved test failure always stays in effect. Recheck the log before deploying so another session's work is preserved.

For every code or configuration change:

1. Commit relevant changes, excluding unrelated or concurrent-session work.
2. Re-check the latest branch and deploy the latest combined repository state to every active environment and database in scope, preserving other sessions' changes.
3. Test changes on the isolated clone, including end-to-end Chrome checks. After a live release, use read-only availability and version checks.
4. Report the commit, deployment targets and test results.
5. Remove every PNG or screenshot created by the current test run. Preserve existing product assets, user images and unrelated files.

Ask for genuinely missing targets, credentials or required test paths.

## Main branch: `19.1` — everything lands there (owner rule, 2026-12-02)

`19.1` is the main branch and GitHub's default. `19.0` is a frozen archive: never commit to it.
Work from Claude and Codex must end up on `origin/19.1`, not only on a local or side branch.

- Side branches and worktrees are fine for building. Before anything is released to the server,
  bring it onto `19.1` (rebase or merge onto the latest `origin/19.1`) and `git push origin HEAD:19.1`.
  If the push is rejected, fetch, rebase onto `origin/19.1`, re-test and push again. Never force-push `19.1`.
- `tools/release.sh` refuses to release a commit that is not on `origin/19.1`.
- Commits that come after a release (reports, ledgers, notes) are pushed to `19.1` the same day.
- Untested drafts that must not reach `19.1` are pushed to a `parked/<name>` branch, not left local-only.
- The repository is public: before every push, check what is staged for secrets and customer data
  (no customer spreadsheets, PDFs, `RIZE/` data or `outputs/` folders).

## Sydney release hours and clone testing

- Ordinary release hours are Monday–Friday from 1:00 am inclusive until 1:00 pm exclusive, and all day Saturday and Sunday, in Australia/Sydney. **Ask first from 7:00 am (owner decision, 17 December 2026):** the owner has already authorized ready releases that start before 7:00 am Sydney in these hours. For a release that would start at 7:00 am or later, on any day including weekends, ask the owner in the current conversation, naming the changes and the expected time the sites will be down, and wait for a clear yes. Record the approval time and scope in the deployment log. The release command does not check this; the operator must. Allow enough time for release and recovery before the window closes. Restore service promptly if a release encounters a problem.
- **Several releases per window are allowed (owner decision, 17 December 2026, replaces the one-release limit of 9 December 2026).** Any release inside the window may go ahead as soon as its row is ready, also when an earlier release already ran in the same window; before 7:00 am no extra owner approval is needed, from 7:00 am ask first as above. Each release is still a combined one: whoever releases — Codex, Claude or another operator — picks up **every** row in the pending log that is marked ready (clone-checked, no owner hold, no unresolved test failure), whoever prepared it, and releases them together in one run of the standard release command: one stop and restart instead of several, from the latest `origin/19.1`, with the union of their modules. Before releasing, confirm each ready row's commits are on `origin/19.1` and work out the full module list for each row (including Learn and any other module its change touches); leave out only rows that are not ready, held, or whose commits are not on main, and say why in the log. After verifying, move every released row to the history with the time and versions, and mark any row that went out only in part. Rows that become ready later in the same window go out in a further release in that window. Every release stops all sites for several minutes, so when another row is about to become ready, wait for it and release them together.
- Outside those hours the owner may authorize a specific release in the current conversation. Record the approval time and scope in the deployment log. Only for that invocation, pass `OWNER_APPROVED_RELEASE="$(git rev-parse HEAD)"` to the standard release command for the approved modules and databases. Never persist this setting or reuse a previous approval.
- As soon as a change requires deployment, add it to the pending log on main, including any remaining checks. Update it when it becomes ready, is held, or is attempted. After verified release, move the entry to the history in the same log. Push log changes promptly even outside release hours. Preserve entries from other sessions. An empty log is not proof there are no unrecorded changes; reconcile it with the release and version records if they disagree.
- Run functional tests, upgrades for testing, browser walkthroughs and test service starts, stops and restarts on the same server using a separately named clone application service bound to a private port. Pin it to the test database, use its own writable module files and data directory, disable scheduled jobs, and limit resource use. Start, restart and stop only that named test service. Leave the shared application and PostgreSQL services running. Use the clone-only procedure for testing. The normal release command writes to shared application files even when given a single database.
- Claude sessions (owner decision, 7 December 2026): Claude tests on its own local copy on the owner's computer, which keeps Claude and Codex from competing for the server's test resources. For risky changes (styling or asset changes, upgrades that change existing data, changes that touch every client), Claude also runs a final check on its own separately named server clone service, with its own port and database name, before releasing. The local copy's base system can differ from the server's, so that final server check is required for those changes. Codex continues to use the server clone for all testing.
- Keep clone email, external integrations and scheduled jobs disabled. Use private clone storage for uploads and test data. A test account with broad server access can still reach live data, so verify the database target before each upgrade.
- This applies to all release routes and all changes to the shared service, including when only a clone database is selected.

## Single-service release preview

- Use one shared Odoo service. Never promise tenant isolation from a restart. Before any release show the owner the method, revision, shared files, selected databases, skipped databases, dependent modules, clone timing, estimated interruption for all sites, recovery plan and release time. Confirm scope and timing with the owner. An existing explicit decision for the exact combined release remains valid. A changed scope or risk needs a new decision.
- Read [the release preview procedure](docs/deploy/REVIEW.md). Preview before running the release and pass the matching RELEASE_PLAN for that invocation. Keep the window, combined queue and clone rules above. Explicitly approved database subsets are allowed only when the shared-file check passes. Never widen a rejected selection automatically.
- Put OWNER HOLD and the module names on the same pending row for held changes. Remove a hold only on an explicit owner decision. Keep unrelated ready rows queued.

## Active server scope and retention

- SSH target: `Payobook19v2`. The only deployment addons directory is `/odoo/odoo-server/addons`; preserve standard Odoo addons supplied by the server's own checkout.
- Active databases: `payobook`, `payobook_template`, `p0clone`, `rize`, `sudima`, `boustead`. Upgrade custom modules only where already installed, and verify combined custom-module content and installed versions across all six.
- **ABM is retired by owner instruction. Do not deploy to, recreate, upgrade or provision `abm` or `abm.payobook.com` unless the owner explicitly requests it.** Preserve its permanent database/filestore archive under `/odoo/archives/abm-20261020` and its retired hostname response.
- Rize is production. Keep Rize database backups for 15 days (owner, 16 December 2026), preserving the latest usable backup. Nonproduction database backups have seven-day retention, always preserving the latest usable backup. Permanent retirement archives and final backups never expire automatically.
- Temporary cleanup must preserve active processes, live addon targets, customer workbooks and unknown files. Never blanket-delete `/tmp`.

## Agent workspace cleanup

Codex and Claude must follow [agent cleanup](ops/AGENT_CLEANUP.md). On the owner's Mac use the installed worktrees command for new sparse task checkouts, or register your own new linked tree, renew during long tasks and finish it after merging and closing all files. Never register another session's tree. On Payobook19v2 register each new neutralised test clone with its own unit, database and port, marking only disposable test environments disposable. Stop and finish your own clone the moment its test ends and check it is gone (owner, 21 December 2026: no test copy is kept once its test is over; the daily job removes registered and unregistered test copies after 24 quiet hours). Test databases must be owned by `postgres`, never `odoo`, so the live service never runs their jobs. At session start also read the last `clone-cleanup | DAILY` line in `/opt/deploy-notes.md` on Payobook19v2 and tell the owner in plain words if any test copy is left.

## Payobook UI standard

All new or changed user-facing screens, forms and drawers must follow the existing premium Payobook UI. Reuse the shared Inter typography, colour tokens, icons, filter pattern, buttons and drawer components from established product screens. Design for clear everyday tasks, with intuitive navigation, useful empty/loading/error states and responsive layouts. Do not expose a raw legacy list or form as the finished customer experience. Verify the result on the clone in Chrome, including drawers.

Every configuration screen follows [the guided studio standard](docs/design/GUIDED_STUDIO_STANDARD.md).

### Administrator self-service

Every customer-specific setting or operational correction must be repeatable by an authorised administrator from the Payobook UI. Provide a front-end control if one is missing. Check the full task in Chrome on the isolated clone using the customer administrator's permissions, including the saved result. Report the screen, button names and any permissions needed so the administrator can repeat it. A database edit, shell command or test fixture alone does not verify the administrator workflow.

### Plain language and fewer screen changes (owner instruction, 2026-12-09)

- Write all customer-facing labels, questions, help, errors and examples in very easy English. Assume the reader is new to payroll software. Use familiar words and short sentences; explain unavoidable technical terms with a simple example.
- Keep related settings and their examples together. Prefer editing in place on one page over repeated steps, tabs or drawers. Let users compare staff groups side by side when useful.
- Show everyday choices first. Put less-used settings in clearly named expandable sections on the same page. Preserve Payobook's typography, colours and components.
- A guided setup must help the user, not force extra navigation. For overtime policy editing, the owner requested a single-page design instead of the eight-step prototype.
- Shared product screens must work for every tenant. Never hard-code a customer's name, unresolved client questions, rollout notes or project discussion into labels, help, banners or side panels. Show company-specific values only from that tenant's configured data. Keep implementation notes and client follow-up questions outside the product UI; use generic examples when they help explain a setting.

### Background Chrome for Payobook

- For authorised Payobook work, prefer the dedicated `chrome_payobook` MCP profile when available. Keep the owner's personal Chrome windows, tabs and clipboard free for other work. Use `chrome_testing` for isolated clone tests. Keep the two profiles separate.
- List existing pages first. Reuse a suitable task page, or open a background page with `background: true`. Target its `pageId` explicitly and keep `bringToFront: false`. Check the tenant, user role and date range in the UI. Recheck the saved status before retrying an operation that might already have finished.
- The work profile normally runs headless. If sign-in expires, finish the current work browser session first. Use the same Chrome MCP profile in visible mode for the owner to sign in, then close that session and resume headless. Never open one profile in two browser processes at once. Keep credentials out of chat and keep cookies in their original profile. Ask before switching to personal Chrome if the dedicated browser is unavailable.
- Close task-only tabs when finished. Preserve the dedicated work profile for reuse and leave other sessions alone. The browser and computer must be running for interactive checks. A server job may continue while the browser is disconnected.

### Chrome visual checks

For every UI change, Codex and Claude must complete all three checks on the isolated test environment before marking the change ready for release. Use the same revision and demo scenario throughout. Reuse an available dedicated Chrome test session. Keep personal windows and other tasks intact.

1. **Playwright functional tests in Chrome.** Exercise the main workflow with the intended permissions. Assert the displayed results after changing filters, countries, years or other context. Where applicable, edit, save, reopen and verify persistence. Cover empty, populated, loading and error states.
2. **Playwright visual measurements.** Check desktop, laptop, tablet and phone widths plus the reported viewport or panel width. Measure rendered typography, colours, spacing, alignment, contrast and overflow. Verify that the last item is reachable, including inside nested panels. Check default, hover, selected, disabled and keyboard focus states where applicable.
3. **Chrome MCP design review.** Walk through the task interactively and inspect the rendered pixels at each size. Compare with an established premium Payobook screen. Assess whether the primary action is easy to find, the selected context is clear and the most useful content is visible without unnecessary scrolling. Check whitespace, hierarchy, Inter typography, colour tokens, redundant controls, navigation, dialogs, drawers and transitions.

Apply these acceptance checks throughout the review.

- Open the screen on the clone with a populated demo record. Visit each changed tab or drawer. Also check the empty state when the change affects how data is shown.
- Read the text on screen. Look for raw JSON, HTML tags, broken characters, technical field names and duplicate values. Check that useful values still appear with clear labels.
- Inspect the rendered screen at desktop and phone widths. Check the reported width for screenshot defects. Look for clipped text, overlapping controls, uneven alignment, unexpected fonts and horizontal overflow. Scroll to the end of long sections.
- Measure the contrast of the rendered text against its actual background, including faded labels. Require 4.5:1 for normal text and 3:1 for large text. Check primary actions at rest, on hover and with keyboard focus. Check that focus is visible.
- Report each check separately with the demo scenario, widths, measured contrast, reference screen, findings and retest results. Fix defects and repeat affected checks. If a required tool is unavailable, report the missing check and keep the release pending until it passes or the owner explicitly approves an exception.
- Close the dedicated test browser after its last test. Remove every screenshot and PNG generated by this run. Preserve existing assets and unrelated files.

## Questions

Ask questions interactively in simple English. Include a short example when it helps explain the choice.
