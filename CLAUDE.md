# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## Testing and live releases

@AGENTS.md

On session start, follow “First action in every work session” in AGENTS.md. Read the latest deployment log and tell the owner about pending releases before beginning work. The shared Sydney release hours, weekend rule and one-release owner approval apply to the production checklist below. Use the isolated clone service for testing, including changes intended for just one database.

## 🚨 Live deploy contract — ONE production addons directory

**Every module deploys to `/odoo/odoo-server/addons` on the live server. Every
module, custom ones included. There is no second addons directory.**

`addons_path` in `/etc/odoo-server.conf` is now a single entry. `/odoo/custom/addons`
used to be a second entry and is gone: the name is occupied by a regular *file*
so `mkdir -p` and `rsync` into it fail loudly. Never recreate it. If a second
directory is ever genuinely needed, it must be added to `addons_path` in the
same change — never one without the other.

Why this is a rule and not a preference: the first `addons_path` entry WINS.
A module present in two paths loads from the first and the other copy is
ignored silently — no error, no log line. On 2026-08-26 that hid 31 versions of
`pb_formula_studio` (the entire Mapping/Journey programme) from all four
databases. The screens simply showed old behaviour.

### Fast path (owner-approved 2026-11-27)

First follow [the mandatory preview](docs/deploy/REVIEW.md). Use the matching RELEASE_PLAN with `tools/release.sh <looks|normal|risky> <modules> [upgrade]` — it runs
`ops/pb_release.sh` on the server and does every step below (lock, notes START/DONE,
backup check, stop, per-module copy, upgrade all active DBs, cron restore, asset
refresh, start, warm, hash + version check, per-step timings). Backups: last
night's nightly (must be <30h old with an OK file) replaces the per-release dump;
a fresh dump only for a truly dangerous change and only of the one DB changing
(`FRESH_DBS="rize"`). The manual checklist below is the reference for what the script does.

### Deploying (the whole checklist — files on disk are only half of it)

1. **Clean the staging directory first**: `sudo rm -rf /tmp/deployX && mkdir -p /tmp/deployX`.
   A reused staging dir carries a previous deploy's modules into this one.
2. `rsync -az --exclude=__pycache__ --exclude='*.pyc' <modules> server:/tmp/deployX/`
3. **Per module** on the server:
   `sudo rsync -a --delete /tmp/deployX/<m>/ /odoo/odoo-server/addons/<m>/`
   Scoped to one module the `--delete` is correct — it clears files deleted
   upstream. **NEVER** use `--delete` with `/odoo/odoo-server/addons/` itself as
   the destination: that deletes every other module on the box.
4. **Never deploy this repo's copies of standard Odoo addons.** `web`, `hr`,
   `crm`, `website`, `resource`, `spreadsheet`, `hr_*`, `website_*` are vendored
   here as *older* snapshots than the server's. The server's copies come from
   its own odoo git clone. Split them with:
   `git -C /odoo/odoo-server ls-files addons | cut -d/ -f2 | sort -u` — that is
   the standard set; everything else is ours.
5. **Check every active database**, not just one: `payobook`, `payobook_template`,
   `p0clone`, `rize`, `sudima`, `boustead`. Upgrade modules where already
   installed. **Never deploy to `abm` / abm.payobook.com (owner rule, 2026-10-22):
   it is archived and its database is gone from the server.** Do not restore,
   recreate or upgrade it unless the owner explicitly asks. Preserve
   `/odoo/archives/abm-20261020`. New files with an old
   `ir_module_module.latest_version` means none of that module's views, data or
   assets have loaded.
6. After JS/SCSS changes: `DELETE FROM ir_attachment WHERE url LIKE '/web/assets/%'`
   per database, then restart.

### Verifying (do not skip — this is how the silent failure was found)

- **Content**: hash each module tree on both sides, skipping `__pycache__`,
  `*.pyc` and `.DS_Store` (the repo has `.DS_Store` files the server won't).
  Every custom module must be byte-identical.
- **Version**: compare each manifest version to `ir_module_module.latest_version`
  in every database. Odoo prefixes the series, so DB `19.0.1.7.0` matches a
  manifest of `1.7.0` *or* `19.0.1.7.0` — normalise before comparing or ~30
  standard addons show up as false positives.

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

## Project Overview

This is an **Odoo 16 Community Edition** HR Payroll system with enhanced spreadsheet functionality. 

## Current Architecture (Post-Refactoring)

### 🏗️ **Module Structure**
```
📦 Multi-Country Payroll System
├── 🏛️ om_hr_payroll (Original base)
├── 🌏 pb_hr_payroll_base (Enhanced base framework)
├── 🇻🇳 pb_hr_payroll_vietnam
├── 🇮🇩 pb_hr_payroll_indonesia  
├── 🇮🇳 pb_hr_payroll_india
├── 🇸🇬 pb_hr_payroll_singapore
├── 🇹🇭 pb_hr_payroll_thailand
├── 🇰🇭 pb_hr_payroll_cambodia
├── 🇲🇾 pb_hr_payroll_malaysia
└── 📊 payroll_analytics_approval (Optional)
```


### 🔐 **Security Groups (Base Module)**
```python
# pb_hr_payroll_base security groups
- group_payroll_base_user
- group_payroll_base_officer  
- group_payroll_base_manager
- group_payroll_super_admin
- group_payroll_vietnam
- group_payroll_indonesia
- group_payroll_india
- group_payroll_singapore
- group_payroll_thailand
- group_payroll_cambodia
- group_payroll_malaysia
- group_payroll_analytics_user
- group_payroll_analytics_manager
- group_payroll_integration_user
```

### 🎨 **Design Principles Applied**
4. **Professional UI**: Consistent animations and styling across all dashboards
5. **Modular Architecture**: Base module handles shared functionality, country modules add specifics

### 📂 **Key Files and Their Purposes**

#### Base Module (pb_hr_payroll_base)
```
📁 pb_hr_payroll_base/
├── 🎯 views/payroll_menu_base.xml (Main menu structure)
├── 📋 views/payroll_setup_guide.xml (Universal setup guide)
├── 🔗 views/zoho_menu_integration.xml (Zoho integration menus)
├── 🏛️ models/payroll_dashboard_base.py (Core dashboard logic)
├── 🔐 security/payroll_base_security_enhanced.xml (All security groups)
└── 🎨 static/src/ (Shared CSS/JS assets)
```

#### Country Modules Pattern
```
📁 pb_hr_payroll_[country]/
├── 🎯 views/payroll_menu_structure.xml (Country-specific menus)
├── 📊 views/payroll_dashboard.xml (Country dashboard design)
├── 💰 data/hr_salary_rule_data.xml (Country tax rules)
├── 🏗️ data/hr_payroll_structure_data.xml (Payroll structures)
└── 🧙 wizards/ (Country-specific tools like SSF, CPF, etc.)
```

### 🚀 **Installation Order**
```bash
# 1. Install base modules first
pb_hr_payroll_base

# 2. Install country modules (any order)
pb_hr_payroll_vietnam
pb_hr_payroll_india  
pb_hr_payroll_indonesia
pb_hr_payroll_singapore
pb_hr_payroll_thailand
pb_hr_payroll_cambodia
pb_hr_payroll_malaysia

# 3. Optionally install analytics
payroll_analytics_approval
```

