"""Install the signed-in user's Mac worktree audit and daily cleanup agent."""
import os
from pathlib import Path
import plistlib
import shutil
import subprocess
import sys

from worktree_cleanup import HOME, linked

repo = Path(sys.argv[1]).resolve()
linked(repo)
os.umask(0o077)
HOME.mkdir(parents=True, exist_ok=True)
label = 'com.payobook.worktrees'
agent = Path.home() / 'Library/LaunchAgents' / (label + '.plist')
agent.parent.mkdir(parents=True, exist_ok=True)
script = HOME / 'worktree_cleanup.py'
tmp = script.with_suffix('.new')
shutil.copyfile(Path(__file__).with_name(script.name), tmp)
tmp.replace(script)
wrapper = HOME / 'worktrees'
import shlex
wrapper.write_text('#!/bin/sh\nexport PATH=/usr/local/bin:/opt/homebrew/bin:/usr/bin:/bin:/usr/sbin:/sbin\nexec ' +
                   shlex.join([sys.executable, '-B', str(script), '--repo', str(repo)]) + ' "$@"\n')
wrapper.chmod(0o700)
for mode in ('daily', 'pressure'):
    name = label if mode == 'daily' else label + '-pressure'
    target = agent.with_name(name + '.plist')
    job = dict(Label=name, ProgramArguments=[str(wrapper), mode], ProcessType='Background',
               StandardOutPath=str(HOME / 'job.log'), StandardErrorPath=str(HOME / 'errors.log'),
               StartCalendarInterval={'Hour': 9, 'Minute': 0} if mode == 'daily' else {'Minute': 20})
    target.write_bytes(plistlib.dumps(job))
    domain = 'gui/' + str(os.getuid())
    subprocess.run(['launchctl', 'bootout', domain + '/' + name], capture_output=True)
    subprocess.run(['launchctl', 'bootstrap', domain, str(target)], check=True)
print(wrapper)
