#!/usr/bin/env python3
"""Private test environments only.

Owner decision, 21 December 2026: no test copy is kept once its test is over.
A registered clone goes 24 hours after its last use. An unregistered leftover
goes too, but ONLY when its name has an underscore and a test prefix
(codex_, claude_, cdx_, cs_, pw_, _test_): a customer site's name can never
contain an underscore (pb_tenants SLUG_RE), and the six live sites are refused
by name as well. Every run writes one line to /opt/deploy-notes.md saying what
was removed and what is left, so sessions can tell the owner.
"""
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
NOTES = Path('/opt/deploy-notes.md')
FILESTORE = Path('/odoo/.local/share/Odoo/filestore')
#: leftover test databases: an underscore name with a test prefix, never a tenant
TEST_DB = re.compile(r'(codex|claude|cdx|cs|pw|_test)_[a-z0-9_]{2,60}')
#: leftover test folders and files directly under /tmp
TEST_PATH = re.compile(r'(codex|claude|cdx|cs|pw)[-_][A-Za-z0-9._-]{1,80}')
#: a backup in a test folder is kept for a person to look at
BACKUP_SUFFIXES = ('.dump', '.sql', '.zip', '.gz', '.tar', '.bak')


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
                    # <db>/ab/<sha1>, or <db>/checklist/ab/<sha1> (the marks the
                    # standard attachment clean-up leaves)
                    blob = rel.parts[3:]
                    if blob and blob[0] == 'checklist':
                        blob = blob[1:]
                    if len(blob) != 2 or not re.fullmatch('[0-9a-f]{40}', name) or blob[0] != name[:2]:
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
    # owner, 21 Dec 2026: 24 hours after its last use, whatever its registration said
    return 'leased' if age < DAY else 'eligible'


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
    leftovers(records, report, apply)
    removed = [r['db'] for r in report if r['status'] == 'removed']
    left = [f"{r['db']} ({r['status']})" for r in report if r['status'] != 'removed']
    print(time.strftime('%Y-%m-%d %H:%M'), 'registered', len(records), 'removed', len(removed), 'left', len(left))
    if apply:
        note(removed, left)


def note(removed, left):
    """One line a session reads at start and passes to the owner."""
    line = '%s | clone-cleanup | DAILY | removed %d%s | %s\n' % (
        time.strftime('%Y-%m-%d %H:%M UTC', time.gmtime()), len(removed),
        (': ' + ', '.join(removed)) if removed else '',
        ('test copies left %d: ' % len(left) + '; '.join(left)) if left else '0 test copies left')
    with NOTES.open('a') as f:
        f.write(line)


def in_cmdline(word):
    """A running process names this database or path (a service, a test run)."""
    pattern = re.compile(rb'(^|[^A-Za-z0-9_])' + re.escape(os.fsencode(word)) + rb'([^A-Za-z0-9_]|$)')
    for task in Path('/proc').iterdir():
        if not task.name.isdigit() or task.name == str(os.getpid()):
            continue
        try:
            if any(pattern.search(arg) for arg in (task / 'cmdline').read_bytes().split(b'\0')):
                return True
        except (FileNotFoundError, ProcessLookupError, PermissionError):
            continue
    return False


def newest(path):
    """Latest change anywhere in a folder, without following links."""
    last = path.lstat().st_mtime
    for base, dirs, entries in os.walk(path):
        for name in dirs + entries:
            try:
                last = max(last, (Path(base) / name).lstat().st_mtime)
            except FileNotFoundError:
                continue
    return last


def has_backup(path):
    for base, _dirs, entries in os.walk(path):
        if any(e.lower().endswith(BACKUP_SUFFIXES) for e in entries):
            return True
    return False


def leftovers(records, report, apply):
    """Owner, 21 Dec 2026: an unregistered test copy is removed after 24 quiet hours.
    Databases: only test names (TEST_DB), never PROTECTED. Folders and files under
    /tmp: only test names (TEST_PATH), never a registered root, never in use."""
    now = time.time()
    state_file = STATE / 'leftovers.json'
    state = json.loads(state_file.read_text()) if state_file.exists() else {}
    seen = {}
    rows = sql("""SELECT datname, pg_get_userbyid(datdba) FROM pg_database
                  WHERE NOT datistemplate ORDER BY 1""")
    for line in rows.splitlines():
        db, owner = line.split('|')
        if db in records or db in PROTECTED or not TEST_DB.fullmatch(db):
            continue
        try:
            if owner != 'postgres' and apply:
                # the live service runs the scheduled jobs of every database the
                # odoo user owns: hand it to postgres so that stops tonight
                sql(f'ALTER DATABASE "{db}" OWNER TO postgres')
            writes = sql(f"""SELECT tup_inserted+tup_updated+tup_deleted FROM pg_stat_database
                             WHERE datname='{db}'""")
            mark = state.get('db:' + db)
            if not mark or mark['writes'] != writes:
                mark = dict(writes=writes, since=now)
            seen['db:' + db] = mark
            busy = sql(f"""SELECT count(*) FROM pg_stat_activity WHERE datname='{db}'
                           AND (usename <> 'odoo' OR state <> 'idle'
                                OR state_change > now() - interval '1 hour')""")
            if busy != '0' or in_cmdline(db):
                status = 'in use'
            elif now - mark['since'] < DAY:
                status = 'used in the last 24 hours'
            elif apply:
                sql(f'DROP DATABASE "{db}" WITH (FORCE)')
                store = FILESTORE / db
                if store.is_dir() and not store.is_symlink():
                    shutil.rmtree(store)
                del seen['db:' + db]
                status = 'removed'
            else:
                status = 'would be removed'
        except (ValueError, OSError, subprocess.SubprocessError) as error:
            status = 'review: ' + type(error).__name__
        report.append(dict(db=db, status=status))
    registered = {r['root'] for r in records.values()}
    mounts = [m.split()[4] for m in mountinfo()]
    for path in sorted(TMP.iterdir()):
        if not TEST_PATH.fullmatch(path.name) or str(path) in registered or path.is_symlink():
            continue
        is_dir = False
        try:
            is_dir = path.is_dir()
            if not is_dir and not path.is_file():
                continue
            wait = DAY if is_dir else 7 * DAY
            if any(m == str(path) or m.startswith(str(path) + '/') for m in mounts):
                status = 'review: mount'
            elif references(path) or in_cmdline(str(path)):
                status = 'in use'
            elif (has_backup(path) if is_dir else path.name.lower().endswith(BACKUP_SUFFIXES)):
                status = 'review: holds a backup file'
            elif now - (newest(path) if is_dir else path.lstat().st_mtime) < wait:
                continue                      # still fresh: not worth a line
            elif apply:
                shutil.rmtree(path) if is_dir else path.unlink()
                status = 'removed'
            else:
                status = 'would be removed'
        except OSError as error:
            status = 'review: ' + type(error).__name__
        if is_dir or status != 'removed':
            report.append(dict(db=str(path), status=status))
    # folders of the live file store whose test database is gone
    for store in sorted(FILESTORE.iterdir()) if FILESTORE.is_dir() else []:
        name = store.name
        if name in PROTECTED or store.is_symlink() or not store.is_dir():
            continue
        if sql(f"SELECT count(*) FROM pg_database WHERE datname='{name}'") != '0':
            continue
        if TEST_DB.fullmatch(name) and apply:
            shutil.rmtree(store)
            report.append(dict(db=str(store), status='removed'))
        else:
            report.append(dict(db=str(store), status='review: file store with no database'))
    if apply:
        save(state_file, seen)
    save(STATE / 'latest.json', dict(at=now, databases=report))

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
