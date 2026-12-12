#!/usr/bin/env python3
"""Install the upgrade page on the live box. Idempotent; run as root.

    sudo python3 install.py <folder with payobook.html rize.html pb-maintenance*.conf>

Copies the pages + snippet + map, adds the include to every enabled site block
that proxies to the application, adds the error_page line inside locations that
declare their own error_page (pb-wildcard), then `nginx -t`. On failure every
touched file is restored. On success nginx is reloaded (graceful, no downtime).
"""
import pathlib, re, shutil, subprocess, sys, time

src = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else '.')
ENABLED = pathlib.Path('/etc/nginx/sites-enabled')
INCLUDE = 'include /etc/nginx/snippets/pb-maintenance.conf;'
ERRLINE = 'error_page 502 503 504 /_pb_maintenance;'
GUARD = re.compile(r'(?m)^([ \t]*)location \^~ /web/database/ \{ return 404; \}[ \t]*\n')
OWN_404 = re.compile(r'(?m)^([ \t]*)error_page 404 /_pb_no_workspace;[ \t]*\n(?![ \t]*' + re.escape(ERRLINE) + ')')

stamp = time.strftime('%Y%m%d-%H%M%S')
backup = pathlib.Path('/root/nginx-backup-maintenance-' + stamp)
backup.mkdir(parents=True)
restore = []  # (live path, backup path or None if new)


def put(path, data):
    path = pathlib.Path(path)
    if path.exists():
        b = backup / path.name
        shutil.copy2(path, b)
        restore.append((path, b))
    else:
        restore.append((path, None))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(data)


pages = pathlib.Path('/var/www/pb-maintenance')
for name in ('payobook.html', 'rize.html'):
    put(pages / name, (src / name).read_text())
put('/etc/nginx/snippets/pb-maintenance.conf', (src / 'pb-maintenance.conf').read_text())
put('/etc/nginx/conf.d/pb-maintenance-map.conf', (src / 'pb-maintenance-map.conf').read_text())

changed = []
for link in sorted(ENABLED.iterdir()):
    real = link.resolve()
    text = real.read_text()
    if '127.0.0.1:8069' not in text:
        continue  # e.g. pb-default (redirects only), abm (retired, returns 410)
    new = text
    if INCLUDE not in new:
        new, n = GUARD.subn(lambda m: m.group(0) + '\n' + m.group(1) + INCLUDE + '\n', new)
        if not n:
            print('WARN no /web/database/ guard in', real, '- include NOT added')
    new = OWN_404.sub(lambda m: m.group(0) + m.group(1) + ERRLINE + '\n', new)
    if new != text:
        put(real, new)
        changed.append(str(real))

t = subprocess.run(['nginx', '-t'], capture_output=True, text=True)
if t.returncode != 0:
    for path, b in restore:
        if b is None:
            path.unlink(missing_ok=True)
        else:
            shutil.copy2(b, path)
    print(t.stderr)
    print('nginx -t FAILED - everything restored')
    sys.exit(1)
subprocess.run(['systemctl', 'reload', 'nginx'], check=True)
print('backup:', backup)
print('site files changed:', *changed, sep='\n  ')
