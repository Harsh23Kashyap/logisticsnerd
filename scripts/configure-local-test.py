"""Write a private local test configuration without shell-specific quoting."""
import os
import secrets
from getpass import getpass
from pathlib import Path
from urllib.parse import quote

from psycopg import connect, Error

path = Path(__file__).resolve().parents[1] / '.env.local'
if path.exists() or any(k.startswith('LOGISTICS_') for k in os.environ):
    raise SystemExit('Use a fresh clone and a shell without LOGISTICS_ overrides.')
user = input('Local PostgreSQL user [postgres]: ').strip() or 'postgres'
password = getpass('Local PostgreSQL password: ')
dsn = f'postgresql://{quote(user, safe="")}:{quote(password, safe="")}@127.0.0.1:5432/logistics_ai_test'
try:
    with connect(dsn, connect_timeout=5) as conn:
        if conn.execute("SELECT to_regnamespace('logistics')").fetchone()[0]:
            raise SystemExit('This database already has a logistics schema. Use your existing setup.')
except Error:
    raise SystemExit('Check PostgreSQL on port 5432, the test database and your login.') from None

with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'w') as file:
    file.write(f'LOGISTICS_DATABASE_URL={dsn}\nLOGISTICS_API_TOKEN={secrets.token_hex(32)}\n'
               'LOGISTICS_BUSINESS_KEY=local-ai-test\nLOGISTICS_ACTOR_REF=tester\n'
               'LOGISTICS_GUIDE_BACKEND=ollama\nLOGISTICS_GUIDE_OLLAMA_PORT=11434\n')
print('Created .env.local. Run migrations next.')
