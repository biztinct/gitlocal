"""Read-only inventory and release checks. Run locally for staging, remotely for live state."""
import ast
import hashlib
import json
from pathlib import Path
import re
import subprocess
import sys

ACTIVE = 'payobook payobook_template p0clone rize sudima boustead'.split()
LIVE = Path('/odoo/odoo-server/addons')


def targets(value):
    names = value.split()
    if not names or len(set(names)) != len(names) or set(names) - set(ACTIVE):
        raise ValueError('Select distinct active databases separated by spaces')
    if value != ' '.join(names):
        raise ValueError('Use single spaces between database names')
    return names


def files(root):
    if not root.is_dir():
        return {}
    return {str(p.relative_to(root)): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in sorted(root.rglob('*')) if p.is_file() and '__pycache__' not in p.parts
            and p.name != '.DS_Store' and p.suffix != '.pyc'}


def inventory(modules):
    if not modules or not all(re.fullmatch('[a-z][a-z0-9_]*', m) for m in modules):
        raise ValueError('Invalid module list')
    seeds = ','.join("'%s'" % m for m in modules)
    query = f"""WITH RECURSIVE affected(name) AS (
        SELECT name FROM ir_module_module WHERE name IN ({seeds})
        UNION
        SELECT m.name FROM ir_module_module m
        JOIN ir_module_module_dependency d ON m.id=d.module_id
        JOIN affected a ON a.name=d.name WHERE m.state='installed'
    ) SELECT name,state,coalesce(latest_version,'') FROM ir_module_module
      WHERE name IN (SELECT name FROM affected)"""
    dbs = {}
    for db in ACTIVE:
        result = subprocess.check_output(
            ['sudo', '-u', 'odoo', 'psql', '-XAt', '-v', 'ON_ERROR_STOP=1', '-d', db, '-c', query],
            text=True)
        dbs[db] = {m: [state, version] for m, state, version in
                   (row.split('|') for row in result.splitlines())}
    return {'dbs': dbs, 'files': {m: files(LIVE / m) for m in modules}}


def plan(stage, live, commit, tier, sync, up, scope, seconds):
    selected = targets(scope)
    modules = sync.split(',')
    actions = {}
    install_on = {}
    problems = []
    for entry in [] if up == '-' else up.split(','):
        action, scoped, db = entry.partition('@')
        name = action.lstrip('+')
        if name not in modules or action not in (name, '+' + name):
            problems.append(f'Invalid module action: {entry}')
        if scoped:
            if not action.startswith('+') or db not in selected:
                problems.append(f'Select an active database for the installation: {entry}')
            # Joining has separate pre-install and log checks for the whole selection.
            if name == 'pb_joining':
                problems.append('Use a separate database selection for a Joining installation.')
            install_on[name] = db
        actions[name] = action
    if len(set(modules)) != len(modules) or (up != '-' and len(actions) != len(up.split(','))):
        problems.append('Duplicate module or conflicting actions')
    if tier == 'looks' and set(selected) != set(ACTIVE):
        problems.append('Asset refresh uses shared files. Preview all databases.')
    staged = {}
    print('Revision', commit, '| tier', tier, '| database targets', ', '.join(selected))
    print(f'Shared files on all {len(ACTIVE)} databases. Upgrade list:', up)
    if tier == 'looks':
        print('Asset refresh, no planned stop. Check existing browser sessions.')
    else:
        print(f'Single service restart affects ALL {len(ACTIVE)} databases.')
        if seconds.isdigit() and 0 < int(seconds) <= 86400:
            duration = int(seconds) * len(selected) if actions else 0
            print('Estimated interruption for all sites: %d–%d seconds (clone per target + transition allowance, not a limit)'
                  % (duration + 30, duration * 2 + 90))
        else:
            print('Downtime unknown. Supply CLONE_SECONDS from a timed isolated upgrade.')
            problems.append('Missing clone timing')
    for m in modules:
        staged[m] = files(stage / m)
        version = ast.literal_eval((stage / m / '__manifest__.py').read_text())['version']
        before = live['files'][m]
        changed = [f for f in set(before) | set(staged[m]) if before.get(f) != staged[m].get(f)]
        print(m, '→', version, '|', len(changed), 'changed files')
        if tier == 'looks' and any(not f.startswith('static/') or
                                  Path(f).suffix not in {'.js', '.css', '.scss', '.xml', '.svg', '.png'}
                                  for f in changed):
            problems.append(m + ': non-asset files in looks release')
        for db in ACTIVE:
            state, current = live['dbs'][db].get(m, ['absent', ''])
            action = 'skip'
            if state not in ('installed', 'uninstalled', 'uninstallable', 'absent'):
                problems.append(f'{db} {m}: unresolved state {state}')
            if m in install_on and db != install_on[m]:
                if state == 'installed':
                    problems.append(f'{db} also uses {m}. Cannot isolate this installation.')
            elif state == 'installed':
                if db not in selected and (changed or current != version):
                    problems.append(f'{db} also uses {m}. Cannot isolate shared changes.')
                elif db in selected and m in actions:
                    action = 'upgrade'
                elif current != version:
                    problems.append(f'{db} {m}: version change needs an upgrade')
            elif db in selected and actions.get(m, '').startswith('+'):
                action = 'install'
            print(' ', db, state, current, '→', action)
    if actions:
        for m, action in actions.items():
            if action == m and not any(live['dbs'][db].get(m, [''])[0] == 'installed'
                                       for db in selected):
                problems.append(m + ': no selected database has this module installed')
        for db in selected:
            extra = sorted(set(live['dbs'][db]) - set(modules))
            print(db, 'installed dependants that Odoo may also update:', ', '.join(extra) or 'none')
    for problem in problems:
        print('BLOCKED:', problem)
    if problems:
        return None
    payload = [commit, tier, sync, up, selected, seconds, staged, live]
    return hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()


if __name__ == '__main__':
    mode, *args = sys.argv[1:]
    if mode == 'modules':
        found = set()
        for rev in args:
            sha = subprocess.check_output(['git', 'rev-parse', '--verify', '--end-of-options',
                                           rev + '^{commit}'], text=True).strip()
            paths = subprocess.check_output(['git', 'diff-tree', '--root', '--no-commit-id',
                                             '-r', '--name-only', '-z', sha], text=True)
            for path in paths.split('\0'):
                parts = Path(path).parts
                start = int(parts[:1] == ('addons',))
                if len(parts) <= start + 1 or parts[start + 1] == 'tests':
                    continue
                if Path(*parts[:start + 1], '__manifest__.py').is_file():
                    found.add(parts[start])
        print(','.join(sorted(found)))
    elif mode == 'inventory':
        print(json.dumps(inventory(args)))
    elif mode == 'snapshot':
        live = inventory(args[1:])
        selected = targets(args[0])
        print(json.dumps({db: data for db, data in live['dbs'].items()
                          if db not in selected}, sort_keys=True))
    elif mode == 'active':
        print(' '.join(ACTIVE))
    elif mode == 'targets':
        targets(args[0])
    elif mode in ('preview', 'verify'):
        root, commit, tier, sync, up, scope, seconds, expected = args
        live = json.load(sys.stdin) if mode == 'preview' else inventory(sync.split(','))
        token = plan(Path(root), live, commit, tier, sync, up, scope, seconds)
        if not token or (expected and expected != token) or (mode == 'verify' and not expected):
            sys.exit('No matching approved plan. Review a fresh preview.')
        print('RELEASE_PLAN=' + token)
    else:
        sys.exit('Unknown mode')
