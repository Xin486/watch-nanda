"""Prepare the selected database and site before starting one collector."""
import os
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[2]
sys.path[:0] = [str(ROOT / 'backend'), str(ROOT / 'scripts')]


def prepare_database():
    from sqlalchemy import inspect, text
    from sqlalchemy.exc import OperationalError
    from models.database import engine
    from core.ssh_credentials import cipher, key_path
    from migrate_agent import migrate

    # Only connect to the configured database. A missing external database
    # must surface as a startup failure, without provisioning an alternative.
    for attempt in range(30):
        try:
            with engine.connect() as db:
                db.execute(text('SELECT 1'))
            break
        except OperationalError:
            if attempt == 29:
                raise RuntimeError('无法连接指定 MySQL，请核对地址、库名和凭据') from None
            time.sleep(2)
    with engine.connect() as db:
        inspector = inspect(db)
        if inspector.has_table('servers') and any(
                c['name'] == 'ssh_password_encrypted' for c in inspector.get_columns('servers')):
            sample = db.execute(text('SELECT ssh_password_encrypted FROM servers '
                                     'WHERE ssh_password_encrypted IS NOT NULL AND '
                                     "ssh_password_encrypted <> '' LIMIT 1")).scalar()
            if sample:
                from cryptography.fernet import InvalidToken
                try:
                    cipher().decrypt(sample.encode())
                except (OSError, ValueError, InvalidToken):
                    raise RuntimeError('已有节点凭据，请先恢复与数据库配套的 SSH 加密密钥和权限') from None
    if key_path().exists():
        cipher()
    migrate()
    engine.dispose()


def prepare():
    os.umask(0o077)
    os.environ['DB_PASSWORD'] = Path('/run/secrets/db_password').read_text().rstrip('\r\n')
    from setup_security import tls
    from manage_ssh import initialize_key
    from render_nginx import render
    from core.platform_config import hermes_path, hermes_settings, write_json

    host = os.environ['WATCH_NANDA_HTTPS_HOST']
    nginx = render(host, os.environ['ADMIN_NETWORKS'].split(','), port=8443,
                   static_dir='/usr/share/nginx/html', tls_dir='/serving')
    prepare_database()
    tls(host)
    initialize_key()
    (Path.home() / '.ssh').chmod(0o700)
    if os.environ.get('HERMES_CONTAINER') == '1':
        path = hermes_path()
        if not path.exists():
            write_json(path, hermes_settings())
        # The backend owns the writable mount. Only the isolated bridge UID
        # can read the 0600 config through its read-only mount.
        os.chown(path.parent, 0, 10001)
        path.parent.chmod(0o710)
        os.chown(path, 10001, 10001)
        path.chmod(0o600)
    serving = Path('/serving')
    for name, data in [('nginx.conf', nginx.encode()),
                       ('server.key', Path(os.environ['WATCH_NANDA_TLS_KEY']).read_bytes()),
                       ('server.crt', Path(os.environ['WATCH_NANDA_TLS_CERT']).read_bytes())]:
        target = serving / name
        tmp = target.with_suffix('.new')
        tmp.write_bytes(data)
        tmp.replace(target)


if __name__ == '__main__':
    try:
        prepare()
    except Exception as error:
        print('监控容器初始化失败：', str(error) if isinstance(error, RuntimeError)
              else type(error).__name__, file=sys.stderr)
        raise SystemExit(1)
    os.execv(sys.executable, [sys.executable, '-m', 'uvicorn', 'main:app',
                              '--host', '127.0.0.1', '--port', '7980', '--workers', '1',
                              '--no-server-header'])
