#!/usr/bin/env python3
"""Audit linked worktrees. Only explicitly enrolled, idle scratch checkouts can expire."""
import argparse
import fcntl
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import time

DAY = 86400
GIB = 1024 ** 3
MAIN = 'refs/remotes/origin/19.1'
HOME = Path.home() / 'Library/Application Support/Payobook/Worktrees'


def run(*args, cwd=None):
    return subprocess.run(args, cwd=cwd, env=dict(os.environ, GIT_TERMINAL_PROMPT='0',
                          GIT_OPTIONAL_LOCKS='0', LC_ALL='C'), capture_output=True,
                          timeout=180, check=True, text=True).stdout


def git(path, *args):
    return run('git', '-C', path, *args)


def write(path, data):
    tmp = path.with_suffix('.new')
    tmp.write_text(json.dumps(data, indent=2) + '\n')
    tmp.replace(path)


def linked(repo):
    entries = git(repo, 'worktree', 'list', '--porcelain', '-z').strip('\0').split('\0\0')
    trees = {}
    for block in entries:
        attrs = dict((v.split(' ', 1) + [''])[:2] for v in block.split('\0'))
        trees[Path(attrs['worktree'])] = attrs
    if next(iter(trees)) != repo:
        raise ValueError('Use the primary checkout as --repo')
    return {path: row for path, row in trees.items() if path != repo}


def activity():
    files = run('lsof', '-nP', '-u', str(os.getuid()), '-Fn')
    opened = [s[1:] for s in files.splitlines() if s.startswith('n/')]
    if not opened:
        raise ValueError('Could not check open files')
    commands = run('ps', '-axo', 'pid=,command=')
    return opened, '\n'.join(line for line in commands.splitlines()
                            if line.split() and line.split()[0] != str(os.getpid()))


def busy(path, processes):
    opened, commands = processes
    p = str(path)
    return any(name == p or name.startswith(p + '/') for name in opened) or any(
        re.search(re.escape(alias) + r'(?=[/\s"\x27]|$)', commands)
        for alias in {p, p.removeprefix('/private')})


def identity(path):
    st = path.lstat()
    if path.resolve() != path or not path.is_dir() or st.st_uid != os.getuid():
        raise ValueError('Untrusted checkout path')
    return [st.st_dev, st.st_ino]


def usage(path):
    # Include writes to existing files, which leave directory timestamps unchanged.
    last, size = 0, 0
    device = path.stat().st_dev
    def fail(error):
        raise error
    for parent, dirs, files in os.walk(path, onerror=fail):
        for name in ['.'] + dirs + files:
            st = os.lstat(os.path.join(parent, name))
            if st.st_dev != device:
                raise ValueError('Mounted filesystem')
            last = max(last, st.st_mtime, st.st_ctime)
            if name not in dirs:
                size += st.st_blocks * 512
    return last, size


def inspect(repo, path, row, lease, processes, now, finish=False):
    branch = row.get('branch', 'detached')
    result = dict(path=str(path), head=row['HEAD'], branch=branch,
                  owner=lease.get('owner'), task=lease.get('task'), bytes=None)
    def hold(reason):
        return dict(result, status=reason)
    if 'prunable' in row or not path.exists():
        return hold('missing checkout, metadata only')
    if 'locked' in row or branch in ('refs/heads/19.1', 'refs/heads/19.0') or branch.startswith('refs/heads/parked/'):
        return hold('locked or protected branch')
    if repo in path.parents or path in repo.parents:
        return hold('nested checkout')
    inode = identity(path)
    meta = Path(git(path, 'rev-parse', '--absolute-git-dir').strip())
    if (meta.parent != repo / '.git/worktrees' or meta.resolve() != meta or
            (path / '.git').is_symlink() or Path((meta / 'gitdir').read_text().strip()) != path / '.git'):
        return hold('checkout identity mismatch')
    result['identity'] = [inode, identity(meta)]
    if lease and lease['identity'] != result['identity']:
        return hold('replaced checkout')
    last, result['bytes'] = usage(path)
    for f in ('HEAD', 'logs/HEAD', 'index'):
        if (meta / f).exists():
            last = max(last, (meta / f).stat().st_mtime)
    result['last_write'] = int(last)
    if busy(path, processes) or busy(meta, processes):
        return hold('process reference')
    if any((meta / f).exists() for f in ('MERGE_HEAD', 'REVERT_HEAD', 'CHERRY_PICK_HEAD',
            'rebase-merge', 'rebase-apply', 'sequencer', 'BISECT_LOG', 'modules')) or list(meta.glob('*.lock')):
        return hold('operation in progress')
    if git(path, 'rev-parse', 'HEAD').strip() != row['HEAD']:
        return hold('changing HEAD')
    try:
        git(repo, 'merge-base', '--is-ancestor', row['HEAD'], MAIN)
    except subprocess.CalledProcessError:
        return hold('outside main or ancestry check failed')
    if git(path, 'status', '--porcelain=v1', '-z', '--untracked-files=all', '--ignored',
           '--ignore-submodules=none'):
        return hold('changes, extra files or ignored files')
    # A sparse checkout can legitimately omit paths. Reject hidden on-disk changes.
    for item in git(path, 'ls-files', '-v', '--stage', '-z').split('\0'):
        if item and (item[0].islower() or item[2:8] == '160000' or
                     (item[0] == 'S' and os.path.lexists(path / item.split('\t', 1)[1]))):
            return hold('submodule or hidden tracked files')
    if not lease:
        return hold('clean, not enrolled')
    if lease['branch'] != branch:
        return hold('branch changed, renew registration')
    if lease['head'] != row['HEAD'] and not finish:
        return hold('merged checkout advanced')
    until = max(last, lease['renewed'], lease.get('last_busy', 0)) + 7 * DAY
    result['expires'] = int(until)
    return hold('eligible' if finish or now >= until else 'quiet period')


def check(repo, path, row, lease, processes, now, finish=False):
    try:
        return inspect(repo, path, row, lease, processes, now, finish)
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as error:
        return dict(path=str(path), status='inspection failed: ' + type(error).__name__)


def refresh(repo):
    git(repo, 'fetch', '--quiet', '--no-tags', 'origin', 'refs/heads/19.1:' + MAIN)


def sweep(repo, state, leases, apply=False, finish=None):
    refresh(repo)
    processes = activity()
    before = shutil.disk_usage(repo).free
    rows = []
    for path, row in linked(repo).items():
        if finish and path != finish:
            continue
        lease = leases.get(str(path), {})
        result = check(repo, path, row, lease, processes, time.time(), bool(finish))
        rows.append(result)
        if lease and result['status'] not in ('quiet period', 'eligible'):
            if result['status'] == 'merged checkout advanced':
                lease['head'] = result['head']
            lease['last_busy'] = time.time()
            write(state / 'leases.json', leases)
        if not apply or result['status'] != 'eligible':
            continue
        refresh(repo)
        current = linked(repo).get(path)
        if current != row or check(repo, path, current, lease, activity(), time.time(), bool(finish))['status'] != 'eligible':
            result['status'] = 'blocked at final check'
            continue
        try:
            git(repo, 'worktree', 'remove', str(path))
        except subprocess.CalledProcessError:
            result['status'] = 'Git refused removal'
            continue
        result['status'] = 'removed'
        with (state / 'removed.jsonl').open('a') as log:
            print(json.dumps(dict(result, removed=time.time())), file=log)
        del leases[str(path)]
        write(state / 'leases.json', leases)
    report = dict(at=time.time(), free_before=before, free_after=shutil.disk_usage(repo).free,
                  low_space=before < 25 * GIB, worktrees=rows)
    if not finish:
        write(state / 'latest.json', report)
        lines = [time.strftime('%Y-%m-%d %H:%M'), 'Free %.1f GiB' % (report['free_after'] / GIB)]
        if report['free_after'] < 25 * GIB:
            lines.append('Low space. Review inactive worktrees. Target 40 GiB free.')
        for item in rows:
            lines.append('%s  %s  %s' % (item['status'], item['path'],
                         ('%.2f GiB' % (item['bytes']/GIB)) if item.get('bytes') else ''))
        (state / 'latest.txt').write_text('\n'.join(lines) + '\n')
    else:
        if not rows or rows[0]['status'] != 'removed':
            raise ValueError(rows[0]['status'] if rows else 'not a linked checkout')
    print('Checked', len(rows), 'removed', sum(r['status']=='removed' for r in rows),
          'free GiB', round(report['free_after'] / GIB, 1))


def register(repo, state, leases, path, owner, task):
    row = linked(repo).get(path)
    if not row or not task or len(task) > 100 or not task.isprintable():
        raise ValueError('Supply a linked checkout and a short task name')
    old = leases.get(str(path), {})
    if old and old['owner'] != owner:
        raise ValueError('Another owner registered this checkout')
    # Registration is allowed before merge. Only a sweep or finish can remove it.
    entry = inspect(repo, path, row, old, ([], ''), time.time())
    if 'identity' not in entry or entry['status'] == 'replaced checkout':
        raise ValueError(entry['status'])
    if owner == 'approved' and entry['status'] != 'clean, not enrolled':
        raise ValueError('Only a clean, merged checkout can be adopted')
    leases[str(path)] = dict(identity=entry['identity'], owner=owner, task=task,
                             branch=entry['branch'], head=entry['head'], renewed=time.time())
    write(state / 'leases.json', leases)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True, type=Path)
    parser.add_argument('--state', type=Path, default=HOME)
    sub = parser.add_subparsers(dest='action', required=True)
    for action in ('register', 'finish', 'new'):
        command = sub.add_parser(action)
        command.add_argument('owner', choices=('codex', 'claude', 'approved') if action == 'register' else ('codex', 'claude'))
        if action != 'new':
            command.add_argument('path', type=Path)
        if action != 'finish':
            command.add_argument('task')
        if action == 'new':
            command.add_argument('modules', nargs='*')
    for action in ('audit', 'daily', 'pressure'):
        sub.add_parser(action)
    args = parser.parse_args()
    repo, state = args.repo.resolve(), args.state.resolve()
    os.umask(0o077)
    state.mkdir(parents=True, exist_ok=True)
    with (state / 'job.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        for filename in ('job.log', 'errors.log', 'removed.jsonl'):
            log = state / filename
            if log.exists() and log.stat().st_size > 1024 * 1024:
                log.replace(state / (filename + '.1'))
        latest = state / 'latest.json'
        if args.action == 'pressure':
            if shutil.disk_usage(repo).free >= 25 * GIB or (latest.exists() and time.time()-latest.stat().st_mtime < 12*3600):
                return
        leases = state / 'leases.json'
        entries = json.loads(leases.read_text()) if leases.exists() else {}
        if args.action == 'new':
            import tempfile
            if not args.modules and shutil.disk_usage(repo).free < 15 * GIB:
                raise ValueError('Low space. Specify the modules for a sparse checkout.')
            refresh(repo)
            path = Path(tempfile.mkdtemp(prefix=args.owner + '-', dir=state))
            git(repo, 'worktree', 'add', '--detach', '--no-checkout', path, MAIN)
            if args.modules:
                git(path, 'sparse-checkout', 'set', '--cone', '--', *args.modules)
            git(path, 'checkout', '--detach', 'HEAD')
            register(repo, state, entries, path, args.owner, args.task)
            print(path)
        elif args.action == 'register':
            if args.owner == 'approved':
                refresh(repo)
                if busy(args.path.resolve(), activity()):
                    raise ValueError('still in use')
            register(repo, state, entries, args.path.resolve(), args.owner, args.task)
        elif args.action == 'finish':
            path = args.path.resolve()
            if entries.get(str(path), {}).get('owner') != args.owner:
                raise ValueError('No matching owner')
            sweep(repo, state, entries, True, path)
        else:
            sweep(repo, state, entries, args.action == 'daily')
            sent = state / 'notified'
            if (sys.platform == 'darwin' and args.action != 'audit'
                    and shutil.disk_usage(repo).free < 25 * GIB
                    and (not sent.exists() or time.time()-sent.stat().st_mtime >= DAY)):
                run('osascript', '-e', 'display notification "Less than 25 GiB free. Review the worktree report." with title "Payobook storage"')
                sent.touch()


if __name__ == '__main__':
    main()
