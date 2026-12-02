"""Start the pinned bridge after applying the site's monitored-node role."""
import os
import hashlib
from pathlib import Path
import shutil
import sys

from hermes_bridge import resolve_command


def prepare_runtime():
    os.umask(0o077)
    home = Path(os.environ['HERMES_HOME'])
    checkout = Path.home() / 'hermes-agent'
    key = hashlib.sha256(str(checkout).encode()).hexdigest()[:16]
    installed = Path.home() / 'state/installs' / key
    if not installed.is_dir():
        raise RuntimeError('镜像内缺少官方 Hermes 运行时')
    links = home / 'installs'
    links.mkdir(mode=0o700, exist_ok=True)
    link = links / key
    if not link.exists():
        link.symlink_to(installed, target_is_directory=True)
    if link.resolve() != installed.resolve():
        raise RuntimeError('助手数据目录内的同名运行时与镜像冲突')
    for filename, template in [('.env', '.env.example'), ('config.yaml', 'cli-config.yaml.example')]:
        if not (home / filename).exists() and (checkout / template).is_file():
            shutil.copyfile(checkout / template, home / filename)
    resolve_command()


if __name__ == '__main__':
    prepare_runtime()
    soul = Path(os.environ['HERMES_HOME']) / 'SOUL.md'
    original = soul.read_text() if soul.exists() else ''
    start = '<!-- watch-nanda-monitor-role:start -->'
    end = '<!-- watch-nanda-monitor-role:end -->'
    role = start + '\n' + Path(__file__).with_name('hermes-monitor-role.md').read_text() + '\n' + end
    if start in original and end in original:
        updated = original[:original.index(start)] + role + original[original.index(end) + len(end):]
    else:
        updated = original.rstrip() + '\n\n' + role + '\n'
    if updated != original:
        pending = soul.with_suffix('.tmp')
        pending.write_text(updated)
        pending.replace(soul)
    os.execv(sys.executable, [sys.executable, '-m', 'uvicorn', 'hermes_bridge:app',
                              '--host', '127.0.0.1', '--port', '7981', '--workers', '1',
                              '--no-access-log', '--no-server-header'])
