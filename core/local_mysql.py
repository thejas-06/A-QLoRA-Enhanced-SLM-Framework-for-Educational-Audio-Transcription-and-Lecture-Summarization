"""Start the optional, user-owned Windows MySQL instance used by this laptop."""
import os
from pathlib import Path
import shutil
import socket
import subprocess
import time


def start_instance(directory, port, init_file=None):
    directory = Path(directory).resolve()
    data = directory / 'data'
    if not (data / 'auto.cnf').is_file():
        raise RuntimeError('Folio MySQL has no initialized data directory.')
    server = shutil.which('mysqld')
    if not server:
        raise RuntimeError('Add the installed MySQL Server bin directory to PATH.')
    args = [server, '--no-defaults', '--basedir=' + str(Path(server).parent.parent),
            '--datadir=' + str(data), '--bind-address=127.0.0.1', f'--port={port}',
            '--mysqlx=OFF', '--skip-log-bin', '--innodb-buffer-pool-size=64M',
            '--max-connections=40', '--performance-schema=OFF',
            '--log-error=' + str(directory / 'server.log')]
    if init_file:
        args.append('--init-file=' + str(init_file))
    with socket.socket() as probe:
        if probe.connect_ex(('127.0.0.1', port)) == 0:
            return
    proc = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL, creationflags=subprocess.CREATE_NO_WINDOW)
    for _ in range(150):
        with socket.socket() as probe:
            if probe.connect_ex(('127.0.0.1', port)) == 0:
                return
        if proc.poll() is not None:
            break
        time.sleep(.2)
    raise RuntimeError(f'Folio MySQL did not start. Check {directory / "server.log"}.')


def start_if_configured():
    directory = os.getenv('FOLIO_MYSQL_INSTANCE')
    if directory and os.getenv('MYSQL_HOST', '127.0.0.1') == '127.0.0.1':
        start_instance(directory, int(os.getenv('MYSQL_PORT', '3306')))
