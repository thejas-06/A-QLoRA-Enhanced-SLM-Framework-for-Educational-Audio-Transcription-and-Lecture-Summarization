"""Provision an independent MySQL instance under the current Windows user profile."""
import json
import os
from pathlib import Path
import secrets
import shutil
import socket
import subprocess
import tempfile

import mysql.connector
from dotenv import dotenv_values, set_key
from config import PROJECT_ROOT
from core.local_mysql import start_instance


def main():
    directory = Path(os.environ['LOCALAPPDATA']) / 'FolioLectureStudio' / 'mysql'
    port = 3307
    env_file = Path(PROJECT_ROOT) / '.env'
    existing = dotenv_values(env_file)
    if existing.get('FOLIO_MYSQL_INSTANCE') == str(directory):
        start_instance(directory, port)
        print('Configured Folio MySQL instance is running.')
        return
    defaults = {'MYSQL_HOST': '127.0.0.1', 'MYSQL_PORT': '3306', 'MYSQL_DATABASE': 'folio',
                'MYSQL_USER': 'folio_app', 'MYSQL_PASSWORD': ''}
    if any(existing.get(k) and existing[k] != v for k, v in defaults.items()):
        raise SystemExit('This project already has MySQL settings. Use the configured server.')
    directory.mkdir(parents=True, exist_ok=True)
    data = directory / 'data'
    pending = directory / 'pending-setup.json'
    if data.exists() and not pending.exists():
        raise SystemExit('An unrecognized data directory already exists. Setup stopped.')
    if not pending.exists():
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', port)) == 0:
                raise SystemExit('Port 3307 is already in use.')
        with pending.open('x', encoding='utf-8') as handle:
            json.dump({k: secrets.token_hex(32) for k in ('app', 'test')}, handle)
    passwords = json.loads(pending.read_text(encoding='utf-8'))
    server = shutil.which('mysqld')
    if not server:
        raise SystemExit('MySQL Server must be installed and on PATH.')
    if not (data / 'auto.cnf').exists():
        subprocess.run([server, '--no-defaults', '--initialize',
                        '--basedir=' + str(Path(server).parent.parent), '--datadir=' + str(data),
                        '--log-error=' + str(directory / 'initialize.log')], check=True)
    bootstrap = directory / 'first-start.sql'
    bootstrap.write_text("\n".join([
        'CREATE DATABASE IF NOT EXISTS folio CHARACTER SET utf8mb4;',
        f"CREATE USER IF NOT EXISTS 'folio_app'@'127.0.0.1' IDENTIFIED BY '{passwords['app']}';",
        "GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, REFERENCES, ALTER ON folio.* TO 'folio_app'@'127.0.0.1';",
        f"CREATE USER IF NOT EXISTS 'folio_test'@'127.0.0.1' IDENTIFIED BY '{passwords['test']}';",
        "GRANT ALL ON `folio\\_test\\_%`.* TO 'folio_test'@'127.0.0.1';",
    ]) + "\n", encoding='utf-8')
    try:
        start_instance(directory, port, init_file=bootstrap)
        for key, user, schema in [('app', 'folio_app', 'folio'), ('test', 'folio_test', None)]:
            with mysql.connector.connect(host='127.0.0.1', port=port, user=user,
                                         password=passwords[key], database=schema) as connection:
                with connection.cursor() as cursor:
                    cursor.execute('SELECT @@datadir')
                    if Path(cursor.fetchone()[0]).resolve() != data.resolve():
                        raise RuntimeError('Port 3307 belongs to a different data directory.')
        values = dict(MYSQL_HOST='127.0.0.1', MYSQL_PORT=str(port), MYSQL_DATABASE='folio',
                      MYSQL_USER='folio_app', MYSQL_PASSWORD=passwords['app'],
                      MYSQL_TEST_USER='folio_test', MYSQL_TEST_PASSWORD=passwords['test'],
                      FOLIO_MYSQL_INSTANCE=str(directory))
        with tempfile.NamedTemporaryFile(dir=env_file.parent, prefix='.env.', delete=False) as handle:
            updated = Path(handle.name)
        try:
            if env_file.exists():
                shutil.copyfile(env_file, updated)
            for name, value in values.items():
                set_key(str(updated), name, value)
            updated.replace(env_file)
        finally:
            updated.unlink(missing_ok=True)
        pending.unlink()
    finally:
        bootstrap.unlink(missing_ok=True)
    print(f'Folio MySQL is configured on 127.0.0.1:{port}, schema folio.')


if __name__ == '__main__':
    main()
