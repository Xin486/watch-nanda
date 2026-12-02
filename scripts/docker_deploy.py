"""Configure a Linux Compose site once, then build and wait for its services."""
import argparse
import getpass
import ipaddress
import os
from pathlib import Path
import platform
import re
import secrets
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]


def host(value):
    try:
        return str(ipaddress.ip_address(value))
    except ValueError:
        if not re.fullmatch(r'(?=.{1,253}$)(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?', value):
            raise argparse.ArgumentTypeError('请输入 IP 或域名')
        return value


def port(value):
    number = int(value)
    if not 1 <= number <= 65535:
        raise argparse.ArgumentTypeError('端口范围为 1–65535')
    return number


def database_name(value):
    if not re.fullmatch(r'[A-Za-z0-9_.-]+', value):
        raise argparse.ArgumentTypeError('请输入字母、数字、点、短横线或下划线')
    return value


def private_file(path, data):
    # Publish only complete values. A retry can reuse secrets written before
    # the final .env was published, without ever replacing an existing file.
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(data.encode())
            stream.flush()
            os.fsync(stream.fileno())
            os.link(temporary, path)
        finally:
            temporary.unlink()


def prepare(root, args, arch):
    files = ['compose.yaml']
    if not args.external_db:
        files.append('deploy/docker/mysql.yaml')
    if args.with_hermes:
        files.append('deploy/docker/hermes.yaml')
    if arch not in ('x86_64', 'aarch64'):
        raise ValueError('Agent 构建支持 x86_64 和 aarch64')
    db_host = args.external_db or 'db'
    # SQLAlchemy requires brackets around IPv6 literals in URL authority.
    settings = {
        'COMPOSE_PATH_SEPARATOR': ':',
        'COMPOSE_FILE': ':'.join(files),
        'SITE_HOST': args.host,
        'HTTPS_PORT': args.port,
        'ADMIN_NETWORKS': ','.join(str(n) for n in args.admin_network),
        'DB_HOST': '[' + db_host + ']' if ':' in db_host else db_host,
        'DB_NAME': args.db_name,
        'DB_USER': args.db_user,
        'DB_PORT': args.db_port,
        'AGENT_BUILD_IMAGE': 'quay.io/pypa/manylinux2014_' + arch,
    }
    if not args.external_db and (args.db_port != 3306 or args.db_user == 'root'):
        raise ValueError('内置 MySQL 使用 3306 和独立业务用户')
    config = root / '.env'
    content = ''.join(f'{key}={value}\n' for key, value in settings.items())
    state = root / '.runtime/docker'
    state.mkdir(parents=True, mode=0o700, exist_ok=True)
    import fcntl
    with (state / 'configure.lock').open('a') as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if config.exists():
            if config.read_text() != content:
                raise ValueError('根目录已有不同的 .env，请核对该站点配置后执行 docker compose up -d --build --wait')
            return
        password_file = state / 'db-password'
        if not password_file.exists():
            password = getpass.getpass('已有 MySQL 的业务用户密码：') if args.external_db else secrets.token_urlsafe(36)
            if not password:
                raise ValueError('MySQL 密码不能为空')
            private_file(password_file, password + '\n')
        if not args.external_db and not (state / 'mysql-root-password').exists():
            private_file(state / 'mysql-root-password', secrets.token_urlsafe(36) + '\n')
        for directory in ('runtime', 'security', 'ssh'):
            (state / directory).mkdir(mode=0o700, exist_ok=True)
        private_file(config, content)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--host', required=True, type=host)
    parser.add_argument('--admin-network', required=True, action='append',
                        type=lambda value: ipaddress.ip_network(value, strict=False))
    parser.add_argument('--port', type=port, default=3000)
    parser.add_argument('--external-db', type=host, metavar='HOST')
    parser.add_argument('--db-name', type=database_name, default='monitor_db')
    parser.add_argument('--db-user', type=database_name, default='monitor')
    parser.add_argument('--db-port', type=port, default=3306)
    parser.add_argument('--with-hermes', action='store_true')
    parser.add_argument('--configure-only', action='store_true', help='只准备配置，便于恢复原站文件或预检')
    args = parser.parse_args()
    os.umask(0o077)
    os.chdir(ROOT)
    prepare(ROOT, args, platform.machine())
    if not args.configure_only:
        subprocess.run(['docker', 'compose', 'up', '--build', '-d', '--wait'], check=True)
        authority = '[' + args.host + ']' if ':' in args.host else args.host
        print(f'https://{authority}:{args.port}  本站 CA 在 .runtime/docker/security/tls/ca.crt')


if __name__ == '__main__':
    try:
        main()
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        sys.exit(str(error))
