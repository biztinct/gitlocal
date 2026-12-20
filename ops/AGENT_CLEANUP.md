# Cleaning agent workspaces

For Codex and Claude, one registration per task. Use short task names without customer details. The registries are private to the machine. Existing unregistered files, branches, databases and worktrees are never adopted by a scan.

## Mac

Install from the reviewed commit with `python3 -B ops/install_worktree_cleanup.py /absolute/path/to/primary-checkout`. Run as the signed-in Mac user. The installer creates two LaunchAgents. The 09:00 local job checks all linked checkouts and applies the seven-day policy. At minute 20 each hour a pressure check runs an additional audit only if free space is below 25 GiB and the previous report is over 12 hours old. The low-space notification is limited to once a day. Look in `~/Library/Application Support/Payobook/Worktrees` for latest.txt, latest.json, leases.json, removed.jsonl and job logs. Logs roll at 1 MiB. Do not put secrets in task names.

Use the installed command outside the checkout being finished. Substitute claude for codex as appropriate.

```sh
tool="$HOME/Library/Application Support/Payobook/Worktrees/worktrees"
tree=$("$tool" new codex example-task ops tools)
# Or register an existing checkout you created for this task. Repeat to renew.
"$tool" register codex "$tree" example-task
"$tool" audit
# When finished and pushed to main, after closing all files and leaving the worktree
"$tool" finish codex "$tree"
```

The new command creates a detached checkout of origin/19.1. Specify directories for a sparse copy. Below 15 GiB free a full copy is refused. Finish is for the creating session at task completion, and skips the waiting period only. Existing temporary checkouts enrolled by explicit owner decision with the approved role must wait seven days. A fetch failure, operation in progress, branch change, local or ignored file, submodule, open file, process reference, or changed identity blocks automatic removal. An active checkout restarts the quiet period when seen. The job uses Git worktree remove without force. Branches stay. No automatic removal of the primary checkout, nested checkouts, parked branches or unregistered trees.

For a long pause lock the checkout with `git worktree lock --reason "continuing work" PATH` and unlock it when ready. If a scan fails, inspect errors.log and verify Git authentication and access to the repository from launchd. To suspend the agents, boot out `com.payobook.worktrees` and `com.payobook.worktrees-pressure` under the user's GUI domain and move their plists out of ~/Library/LaunchAgents. Keep the registry and receipts.

## Private test environments on the server

The system cron file is `/etc/cron.d/payobook-clone-cleanup`. It runs daily at 22:35 UTC with low CPU and I/O priority. Read `/var/lib/payobook-clone-cleanup/latest.json`, registry.json and removed.jsonl as root. The journal tag is payobook-clones. Move the cron file out of cron.d to suspend it. All operations skip or refuse while a deployment or maintenance holds the lock.

Use a new postgres-owned test database named codex_example, a private /tmp/codex-example directory, the matching codex-example transient unit and a private loopback port. The same mapping applies to claude_example. Provision and neutralise the clone separately. Disable scheduled jobs, outgoing mail and external integrations. Register it before test uploads. The standard Claude launcher registers its new clone. Do not reuse another task's environment.

```sh
tool=/odoo/ops/clone_cleanup.py
sudo "$tool" register codex_example 8181 example-task --disposable
sudo "$tool" renew codex_example
sudo "$tool" audit
# At completion stop only this task's private unit and close its connections first
sudo "$tool" finish codex_example
sudo "$tool" finish codex_example --apply
```

**Owner decision, 21 December 2026: no test copy is kept once its test is over.** Finish your own clone the moment its test ends and check it is gone. The daily job removes any registered clone 24 hours after its last use, disposable or not. A running service, open port, database clients, scheduled jobs, outgoing mail, changed identity, changed inventory, symlinks, mount points, unexpected files or live references block removal. The job never stops a service or forces a database drop. Database activity and lease renewals restart the wait. Unregistered leftovers are removed too, by name, after 24 quiet hours (files directly under /tmp after seven days):

- databases named `codex_`, `claude_`, `cdx_`, `cs_`, `pw_` or `_test_` followed by more text. A customer site's name can never contain an underscore, and the six live sites are refused by name. A leftover owned by the `odoo` user is first handed to `postgres`, so the live service stops running its scheduled jobs that night. Idle live-service connections older than an hour do not block the drop;
- folders and files under /tmp named `codex-`, `claude-`, `cdx-`, `cs-` or `pw-`/`pw_`, unless a process uses them, they are a mount, or they hold a backup file (`.dump`, `.sql`, `.zip`, `.gz`, `.tar`, `.bak`), which stays for a person to look at;
- live file store folders whose test database is gone. Other file store folders with no database are only reported.

Every daily run writes one line to `/opt/deploy-notes.md`: `clone-cleanup | DAILY | removed N … | 0 test copies left`, or the names left and why. Make every test database owned by `postgres` and named with an underscore and your prefix.

If generated assets changed the inventory, inspect the files first. Only after verifying the content is disposable, the creating operator may run `sudo /odoo/ops/clone_cleanup.py renew codex_example --accept-reviewed-files` for that stopped clone. This renews its lease and records the reviewed inventory. Preserve any uploads, customer files and unknown material. Investigate any partial removal recorded in the report before reusing a name. Never apply a blanket cleanup to /tmp.

## Validation

Run `python3 -B -m unittest discover -s ops/tests -p 'test_*cleanup.py'`. For an installation, also verify the LaunchAgent in its GUI context and run an isolated end-to-end test on a fresh disposable server database, including a blocked open session and an unknown file. Verify both schedules and inspect both reports.
