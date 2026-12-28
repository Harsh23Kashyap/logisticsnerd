"""Start disposable local services for the browser walkthrough. No existing workspace is used."""
from contextlib import ExitStack
import atexit
import os
from pathlib import Path
import secrets
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen

import fasteners
import pgserver
from pgserver.postgres_server import PostgresServer

from guide_services import configure_backend, workspace

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from logistics_persistence import core
from logistics_persistence.db import connect
from logistics_persistence.migrate import initialize_database


def main():
    os.chdir(ROOT)
    with tempfile.TemporaryDirectory(prefix='guide-', dir='/tmp') as temp, ExitStack() as stack:
        PostgresServer._lock = fasteners.InterProcessLock(str(Path(temp) / 'pg.lock'))
        database = pgserver.get_server(Path(temp) / 'data', cleanup_mode='stop')
        stack.callback(atexit.unregister, database._cleanup)
        stack.callback(database._cleanup)
        url = database.get_uri()
        initialize_database(url, 'guide-test')
        with connect(url, 'guide-test') as conn:
            core.bind_reference(conn, 'actor', 'tester', {'name': 'Tester', 'can_approve_purchases': True},
                                'test-approver')
        token = secrets.token_hex(32)
        env = dict(os.environ, LOGISTICS_DATABASE_URL=url, LOGISTICS_API_TOKEN=token,
                   LOGISTICS_ACTOR_REF='tester', LOGISTICS_BUSINESS_KEY='guide-test',
                   LOGISTICS_GUIDE_OLLAMA_PORT=os.environ.get('LOGISTICS_GUIDE_OLLAMA_PORT', ''),
                   LOGISTICS_GUIDE_BUILTIN='true')
        model = None
        if '--with-model' in sys.argv:
            configure_backend(env, {})
            model = int(env['LOGISTICS_GUIDE_OLLAMA_PORT'] or 11439)
            env['LOGISTICS_GUIDE_OLLAMA_PORT'] = str(model)
        children = stack.enter_context(workspace(env, 5187, model))
        # Verify the direct and proxied API both use the disposable workspace.
        with urlopen(Request('http://127.0.0.1:8001/api/business/catalog',
                             headers={'Authorization': 'Bearer ' + token}), timeout=3):
            with urlopen('http://127.0.0.1:5187/api/business/catalog', timeout=3):
                pass
            if any(process.poll() is not None for process in children):
                raise RuntimeError('A test service exited.')
        script = 'test-hosted-guide' if '--hosted' in sys.argv else 'test-guide-browser'
        if '--audit' in sys.argv:
            script = 'audit-ministral-browser'
        subprocess.run(['node', f'scripts/{script}.mjs'], check=True, env=env)


if __name__ == '__main__':
    main()
