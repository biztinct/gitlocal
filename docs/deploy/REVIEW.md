# Review a single-service release

Use the latest 19.1 checkout. Check active holds and all ready rows in PENDING.md. The operator tool runs from the checkout and stages its matching server checks on each release. No permanent server installation or Nginx change is needed.

1. For a setting already available in Payobook, use the authorised administrator screen. No software release is needed.
2. Run `python3 ops/release_plan.py modules SHA1 SHA2` with the actual implementation commits. This suggests modules with changed files outside tests. Review deletions, merges, manifests, Learn, dependencies and all pending rows separately. Test exactly the combined candidate files over current server code on the isolated clone. Check for unexpected upgrades and error logs.
3. Choose `looks` for reviewed compatible static assets only, `normal` for an ordinary restart or upgrade and `risky` for stored changes. A third argument of `-` requests restart without upgrading any module. Use this only after verifying no database change is needed. Use `+module` only for an approved installation on every selected database. For a tenant-only installation alongside shared upgrades, use `+module@database` in the upgrade list and the plain module name in the file list. The preview blocks an unknown or unselected database and any installation already used elsewhere. Joining requires its own database selection for its extra checks. A shared restart interrupts all active databases.
4. Supply the measured seconds for the combined module upgrade on one clone. Use the slowest representative result if there are several. The displayed range allows 30–90 seconds for transition and up to twice the clone time per database. It is a planning estimate. Compare with historical production times and disclose uncertainty, especially for large tenants. Restart-only uses the transition allowance. Static releases require no timing.
5. Preview with no live writes. For example, replace the sample timing and modules with the measured values.

```bash
DBS='rize' CLONE_SECONDS=55 bash tools/release.sh --preview normal demo_module
```

Omit DBS to target all active databases. Run `python3 ops/release_plan.py active` to see the list. Separate multiple databases with spaces and modules with commas. A subset cannot change files used by another installed database. A blocked plan has no approval to proceed. Never automatically change targets. Keep held modules out of combined runs.

6. Present the preview and backup, restore and timing choices. Record the owner's decision in the log. After pushing log changes refresh main and repeat the preview. Reconfirm any material differences. The plan digest detects stale inputs. It is not proof of human consent.
7. For the approved invocation repeat the exact arguments without --preview and supply `RELEASE_PLAN` from that preview only. Preserve the additional outside-hours approval requirement in AGENTS.md. The runner compares the plan again under lock. Check file hashes, all site responses, installed versions, skipped database versions, job counts and upgrade logs. Record actual timings, results and any partial deployment in PENDING.md. A file rollback cannot undo committed database changes.
