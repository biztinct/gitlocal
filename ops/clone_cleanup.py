#!/usr/bin/env python3
"""Private test environments only. Never infer permission to drop a database from its name."""
import argparse
import contextlib
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import stat
import subprocess
import time

STATE = Path('/var/lib/payobook-clone-cleanup')
TMP = Path('/tmp')
LIVE = Path('/odoo/odoo-server/addons')
DAY = 86400
PROTECTED = {'payobook', 'payobook_template', 'p0clone', 'rize', 'sudima', 'boustead', 'abm'}
LOCKS = [Path('/tmp/payobook-studio-deploy.lock'), Path('/run/payobook-maintenance.lock')]


def run(*args):
    return subprocess.run(args, check=True, capture_output=True, text=True, timeout=120).stdout.strip()


def sql(query, db='postgres'):
    return run('sudo', '-u', 'postgres', 'psql', '-XAt', '-v', 'ON_ERROR_STOP=1', '-d', db, '-c', query)


def names(db):
    if db in PROTECTED or not re.fullmatch(r'(codex|claude)_[a-z0-9][a-z0-9_]{2,44}', db):
        raise ValueError('not a managed test name')
    unit = db.replace('_', '-')
    if db in ('codex_template', 'claude_template'):
        raise ValueError('reserved name')
    return TMP / unit, unit


def database(db):
    names(db)
    row = sql(f"""SELECT oid, pg_get_userbyid(datdba),
        (SELECT count(*) FROM pg_stat_activity WHERE datname='{db}'),
        (SELECT count(*) FROM pg_prepared_xacts WHERE database='{db}')
        FROM pg_database WHERE datname='{db}' AND NOT datistemplate""")
    if not row:
        raise ValueError('database missing')
    oid, owner, clients, prepared = row.split('|')
    if owner != 'postgres':
        raise ValueError('unexpected database owner')
    return int(oid), int(clients) + int(prepared)


def activity(db):
    # Read-only registry checks do not write tuples. A stats reset restarts the quiet period.
    names(db)
    return sql(f"""SELECT tup_inserted,tup_updated,tup_deleted,stats_reset
                   FROM pg_stat_database WHERE datname='{db}'""")


def mountinfo():
    return Path('/proc/self/mountinfo').read_text().splitlines()


def files(root, db):
    """Record original files. Never remove a new upload, nested mount or symlink."""
    top = root.lstat()
    if root.is_symlink() or root.resolve() != root or not root.is_dir() or os.path.ismount(root):
        raise ValueError('unsafe test path')
    def fail(err):
        raise err
    for mount in mountinfo():
        if mount.split()[4].startswith(str(root) + '/'):
            raise ValueError('nested mount')
    h = hashlib.sha256()
    last = max(top.st_mtime, top.st_ctime)
    size = 0
    for base, dirs, entries in os.walk(root, onerror=fail):
        dirs.sort()
        for name in sorted(dirs + entries):
            path = Path(base) / name
            info = path.lstat()
            rel = path.relative_to(root)
            if info.st_dev != top.st_dev or not (stat.S_ISREG(info.st_mode) or stat.S_ISDIR(info.st_mode)):
                raise ValueError('link or special file')
            if rel.parts[0] not in ('addons', 'data') and str(rel) not in (
                    'clone.log', 'upgrade.log', 'restore.log', 'neutralize.log'):
                raise ValueError('unexpected files in test root')
            if rel.parts[0] == 'addons' and len(rel.parts) >= 2:
                if not (root / 'addons' / rel.parts[1] / '__manifest__.py').is_file():
                    raise ValueError('unrecognised addon')
            if rel.parts[0] == 'data' and len(rel.parts) > 1:
                if rel.parts[1] not in ('filestore', 'sessions', 'addons'):
                    raise ValueError('unexpected data')
                if rel.parts[1] == 'filestore' and len(rel.parts) >= 3 and rel.parts[2] != db:
                    raise ValueError('other filestore')
                if stat.S_ISREG(info.st_mode) and rel.parts[1] == 'filestore':
                    if len(rel.parts) != 5 or not re.fullmatch('[0-9a-f]{40}', name) or rel.parts[3] != name[:2]:
                        raise ValueError('unrecognised filestore content')
                if path.suffix.lower() in ('.xls', '.xlsx', '.csv', '.pdf', '.dump', '.zip', '.sql'):
                    raise ValueError('unexpected user file')
            # Nightly hard-link creation changes ctime even when contents are untouched.
            last = max(last, info.st_mtime, info.st_ctime if info.st_nlink == 1 else 0)
            if stat.S_ISREG(info.st_mode):
                size += info.st_blocks * 512
                if (str(rel) == 'clone.log'
                        or (rel.parts[:2] == ('data', 'sessions') and re.fullmatch(r'[a-zA-Z0-9_-]{32,128}', name))
                        or ('__pycache__' in rel.parts and path.suffix == '.pyc')):
                    continue
                h.update(repr((str(rel), info.st_ino, info.st_size, info.st_mtime_ns)).encode())
    return [top.st_dev, top.st_ino], h.hexdigest(), last, size


def references(root):
    for task in Path('/proc').iterdir():
        if not task.name.isdigit() or task.name == str(os.getpid()):
            continue
        try:
            if os.fsencode(root) in (task / 'cmdline').read_bytes():
                return True
            for f in [task / 'cwd', *(task / 'fd').iterdir()]:
                try:
                    name = os.readlink(f)
                except FileNotFoundError:
                    continue
                if name == str(root) or name.startswith(str(root) + '/'):
                    return True
        except (FileNotFoundError, ProcessLookupError):
            continue
    for base in (LIVE, Path('/odoo/.local/share/Odoo/filestore')):
        for path in base.iterdir():
            if path.is_symlink() and (path.resolve() == root or root in path.resolve().parents):
                return True
    return False


def check_service(unit, port):
    for suffix in ('', '-upgrade'):
        status = run('systemctl', 'show', unit + suffix + '.service', '-p', 'ActiveState', '--value')
        if status != 'inactive':
            return True
    return bool(run('ss', '-Hlt', 'sport = :' + str(port)))


def check(record, now, finish=False):
    db = record['db']
    root, unit = names(db)
    if str(root) != record['root'] or unit != record['unit']:
        return 'identity mismatch'
    oid, clients = database(db)
    if oid != record['oid']:
        return 'database replaced'
    if clients or check_service(unit, record['port']) or references(root):
        return 'in use'
    if sql("SELECT count(*) FROM ir_cron WHERE active", db) != '0':
        return 'scheduled jobs enabled'
    if sql("SELECT count(*) FROM ir_mail_server WHERE active", db) != '0':
        return 'outgoing mail enabled'
    identity, tree, last, size = files(root, db)
    if identity != record['identity']:
        return 'directory replaced'
    if tree != record['tree']:
        return 'changed files, review'
    age = now - max(last, record['renewed'], record.get('last_busy', 0))
    if finish:
        return 'eligible'
    if activity(db) != record['writes']:
        return 'recent database activity'
    if age < 2 * DAY:
        return 'leased'
    if age < 7 * DAY:
        return 'idle 48h, review'
    return 'eligible' if record['disposable'] else 'idle 7d, review'


def enroll(db, port, task, disposable):
    root, unit = names(db)
    if not 1024 <= port <= 65535 or not task.isprintable() or not 1 <= len(task) <= 100:
        raise ValueError('check port and task')
    oid, _ = database(db)
    if sql("SELECT count(*) FROM ir_cron WHERE active", db) != '0':
        raise ValueError('disable scheduled jobs first')
    if sql("SELECT count(*) FROM ir_mail_server WHERE active", db) != '0':
        raise ValueError('disable mail first')
    identity, tree, last, size = files(root, db)
    return dict(db=db, owner=db.split('_')[0], task=task, unit=unit, root=str(root),
                oid=oid, port=port, identity=identity, tree=tree, renewed=time.time(),
                disposable=disposable, bytes=size, writes=activity(db))


def save(path, value):
    tmp = path.with_suffix('.new')
    tmp.write_text(json.dumps(value, indent=2) + '\n')
    tmp.replace(path)


def retire(record, finish):
    """Recheck under both locks. Standard dropdb refuses a connected database."""
    db = record['db']
    root, unit = names(db)
    if check(record, time.time(), finish) != 'eligible':
        raise ValueError('blocked at final check')
    run('sudo', '-u', 'postgres', 'dropdb', db)
    # Do not touch a path that changed while the database was being dropped.
    if files(root, db)[:2] != (record['identity'], record['tree']) or references(root):
        raise ValueError('database removed, directory changed or busy, review')
    shutil.rmtree(root)
    with (STATE / 'removed.jsonl').open('a') as log:
        print(json.dumps(dict(record, removed=time.time())), file=log)


def sweep(records, apply, finish=None):
    report = []
    for db, record in list(records.items()):
        if finish and finish != db:
            continue
        try:
            if db != record['db']:
                raise ValueError('invalid registration')
            status = check(record, time.time(), bool(finish))
            if status == 'recent database activity':
                record['writes'] = activity(db)
            if status in ('in use', 'scheduled jobs enabled', 'outgoing mail enabled', 'recent database activity'):
                record['last_busy'] = time.time()
                save(STATE / 'registry.json', records)
            if status == 'eligible' and apply:
                retire(record, bool(finish))
                del records[db]
                save(STATE / 'registry.json', records)
                status = 'removed'
        except (ValueError, OSError, KeyError, subprocess.SubprocessError) as error:
            status = 'review: ' + (str(error) if isinstance(error, ValueError) else type(error).__name__)
        report.append(dict(db=db, status=status))
    if finish:
        print(report)
        if not report or report[0]['status'] != ('removed' if apply else 'eligible'):
            raise ValueError('review this environment first')
        return
    # Discovery is report-only. No inferred database/path pair is ever registered.
    orphans = sql("""SELECT datname,pg_database_size(datname),
        (SELECT count(*) FROM pg_stat_activity s WHERE s.datname=d.datname)
        FROM pg_database d WHERE datname ~ '^(codex_|claude_|cdx_|cs_|pw_|_test_)'""")
    for line in orphans.splitlines():
        name, size, clients = line.split('|')
        if name not in records:
            report.append(dict(db=name, status='unregistered, review', clients=int(clients), bytes=int(size)))
    registered = {r['root'] for r in records.values()}
    paths = [str(p) for p in TMP.iterdir() if re.match('^(codex-|claude-|cs-|pw_|cdx-)', p.name)
             and str(p) not in registered and not p.is_symlink() and p.is_dir()]
    save(STATE / 'latest.json', dict(at=time.time(), databases=report, unregistered_directories=paths))
    print(time.strftime('%Y-%m-%d %H:%M'), 'registered', len(records), 'database checks', len(report),
          'review directories', len(paths))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action', required=True)
    for name in ('register', 'renew', 'finish', 'daily', 'audit'):
        command = sub.add_parser(name)
        if name in ('register', 'renew', 'finish'):
            command.add_argument('db')
        if name == 'register':
            command.add_argument('port', type=int)
            command.add_argument('task')
            command.add_argument('--disposable', action='store_true')
        if name == 'renew':
            command.add_argument('--accept-reviewed-files', action='store_true')
        if name == 'finish':
            command.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    if os.geteuid() != 0 or not shutil.rmtree.avoids_symlink_attacks:
        raise ValueError('requires a system installation with safe directory removal')
    os.umask(0o077)
    STATE.mkdir(mode=0o700, exist_ok=True)
    if STATE.resolve() != STATE or STATE.stat().st_uid != 0 or STATE.stat().st_mode & 0o077:
        raise ValueError('unsafe registry')
    with contextlib.ExitStack() as stack:
        for path in LOCKS + [STATE / 'lock']:
            fd = os.open(path, os.O_RDWR | os.O_NOFOLLOW | (os.O_CREAT if path.parent == STATE else 0), 0o600)
            stack.callback(os.close, fd)
            if os.fstat(fd).st_uid or not stat.S_ISREG(os.fstat(fd).st_mode):
                raise ValueError('unsafe lock')
            try:
                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                if args.action in ('daily', 'audit'):
                    print('Skipped while deployment or maintenance is running')
                    return
                raise
        registry = STATE / 'registry.json'
        records = json.loads(registry.read_text()) if registry.exists() else {}
        if args.action == 'register':
            if args.db in records:
                raise ValueError('already registered')
            records[args.db] = enroll(args.db, args.port, args.task, args.disposable)
            save(registry, records)
        elif args.action == 'renew':
            record = records[args.db]
            if args.accept_reviewed_files:
                if check(record, time.time(), True) != 'changed files, review':
                    raise ValueError('only inactive, unchanged identities can be reviewed')
                record['tree'] = files(names(args.db)[0], args.db)[1]
            record['renewed'] = time.time()
            save(registry, records)
        elif args.action == 'finish':
            sweep(records, args.apply, args.db)
        else:
            sweep(records, args.action == 'daily')


if __name__ == '__main__':
    main()
