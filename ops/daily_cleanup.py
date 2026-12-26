"""Expire known backup artifacts only after checking the current recovery set."""
import argparse
import fcntl
import json
from pathlib import Path
import re
import shutil
import subprocess
import time

from storage_maintenance import active_paths, stamp
from nightly_backup import dated_copies


def verify(config):
    for db in config['databases']:
        day, path, ok = dated_copies(Path(config['backup_root']) / db)[0]
        dump = path / 'db.dump'
        if (not ok or time.time() - (path / 'OK').stat().st_mtime > 30*3600
                or not (path / 'filestore').is_dir()
                or json.loads((path / 'OK').read_text())['dump_bytes'] != dump.stat().st_size):
            raise ValueError('Missing or stale recovery set for ' + db)
        subprocess.run(['pg_restore', '-l', str(dump)], check=True,
                       stdout=subprocess.DEVNULL, timeout=60)


def candidates(root, dbs):
    for folder in root.iterdir():
        if folder.is_symlink() or not folder.is_dir() or folder.name.startswith(('abm', '.')):
            continue
        if re.fullmatch(r'pbrel-\d{8}-\d{6}-\d+', folder.name) and not any(folder.iterdir()):
            yield folder, None
        for item in folder.iterdir():
            if item.is_symlink():
                continue
            for db in dbs:
                if item.is_file() and item.suffix == '.dump' and (
                        re.fullmatch(r'(golive-)?' + re.escape(db) + r'(-[\w-]+)?\.dump', item.name)
                        or folder.name.startswith(db + '-')):
                    yield item, db
                elif item.is_dir():
                    if item.name == 'filestore-' + db or (
                            item.name == 'filestore' and folder.name.startswith(db + '-')):
                        yield item, db
                    elif item.name == 'apply' and db == 'rize':
                        for child in item.glob('rize-before-*.dump'):
                            if child.is_file() and not child.is_symlink():
                                yield child, db
                    elif item.name == db:
                        for child in item.iterdir():
                            if child.name in ('filestore', 'db.dump', db + '.dump') and not child.is_symlink():
                                yield child, db


def staging(tmp):
    for done in tmp.glob('pbrel-*/done'):
        run = done.parent
        if (not re.fullmatch(r'pbrel-\d{8}-\d{6}-\d+', run.name)
                or run.is_symlink() or run.stat().st_uid != 0
                or done.is_symlink() or not done.is_file()
                or time.time() - done.stat().st_mtime < 7*86400):
            continue
        for base in (run / 'old', run.with_name(run.name + '-stage')):
            if base.is_symlink() or not base.is_dir() or base.stat().st_uid != 0:
                continue
            for module in base.iterdir():
                if not module.is_symlink() and (module / '__manifest__.py').is_file():
                    yield module, None
        for log in run.glob('*.log'):
            if log.is_file() and not log.is_symlink():
                yield log, None


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--apply', action='store_true')
    args = parser.parse_args()
    cfg = json.loads(Path('/etc/payobook/nightly-backup.json').read_text())
    verify(cfg)
    with open('/tmp/payobook-studio-deploy.lock', 'a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        now = time.time()
        protected = active_paths()
        busy = {parent for p in protected for parent in (p, *p.parents)}
        paths = []
        for root in (Path('/odoo/backups'), Path('/odoo/archives')):
            if root.is_dir() and not root.is_symlink():
                paths.extend(candidates(root, cfg['databases']))
        paths.extend(staging(Path('/tmp')))
        for path, db in paths:
            days = cfg['keep_days'].get(db, cfg['keep_days']['default'])
            before = stamp(path)
            if max(before[2:4]) / 1e9 >= now - days * 86400:
                continue
            if path in busy or any(p in protected and Path('/tmp') in p.parents for p in path.parents):
                continue
            if path.is_symlink() or path.resolve() != path or stamp(path) != before:
                continue
            print(json.dumps(dict(path=str(path), db=db, apply=args.apply)), flush=True)
            if args.apply:
                if path.is_file():
                    path.unlink()
                elif path.parent == Path('/odoo/backups'):
                    path.rmdir()
                else:
                    shutil.rmtree(path)


if __name__ == '__main__':
    main()
