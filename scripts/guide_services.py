"""Start local services and stop them together when the workspace closes."""
from contextlib import ExitStack, contextmanager
import os
import platform
from pathlib import Path
import signal
import socket
import subprocess
import sys
from time import sleep
from urllib.request import urlopen


def stop(child):
    child.terminate()
    try:
        child.wait(timeout=5)
    except subprocess.TimeoutExpired:
        child.kill()
        child.wait()


@contextmanager
def workspace(env, port, model=None):
    with ExitStack() as stack:
        for number in (8001, port, model):
            if number is None:
                continue
            with socket.socket() as probe:
                probe.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                try:
                    probe.bind(('127.0.0.1', number))
                except OSError as exc:
                    raise SystemExit(f'Port {number} must be free. Stop the previous local service first.') from exc
        children = []
        services = [
            ([sys.executable, '-m', 'uvicorn', 'logistics_persistence.api:app', '--host', '127.0.0.1',
              '--port', '8001', '--no-access-log'], 'http://127.0.0.1:8001/api/purchasing/health'),
            (['node', 'node_modules/vite/bin/vite.js', '--host', '127.0.0.1', '--port', str(port),
              '--strictPort'], f'http://127.0.0.1:{port}/internal/local-guide'),
        ]
        if model:
            services.insert(0, (['bash', 'scripts/run-local-guide.sh'], f'http://127.0.0.1:{model}/api/tags'))
        for command, check in services:
            # The model does not need application credentials.
            process_env = env if command[0] != 'bash' else {
                key: value for key, value in env.items()
                if key in ('PATH', 'HOME', 'TMPDIR', 'LOGISTICS_GUIDE_OLLAMA_PORT',
                           'LOGISTICS_GUIDE_BACKEND', 'LOGISTICS_BENCH_OLLAMA', 'LOGISTICS_BENCH_MODELS')
            }
            child = subprocess.Popen(command, env=process_env)
            children.append(child)
            stack.callback(stop, child)
            for _ in range(300 if command[0] == 'bash' else 100):
                sleep(0.1)
                if child.poll() is not None:
                    raise RuntimeError('A local service could not start. Check the output above.')
                try:
                    with urlopen(check, timeout=1):
                        break
                except OSError:
                    continue
            else:
                raise RuntimeError(f'A local service did not become ready at {check}')
        yield children


def configure_backend(env, config):
    backend = env.get('LOGISTICS_GUIDE_BACKEND') or config.get('LOGISTICS_GUIDE_BACKEND')
    if not backend:
        cache = Path('.local-planning/local-ai')
        available = (platform.system() == 'Darwin' and platform.machine() == 'arm64'
                     and (cache / 'gemma-qlora/venv/bin/python').is_file()
                     and (cache / 'ministral-qlora/model/tokenizer_config.json').is_file()
                     and len(list((cache / 'ministral-qlora/model').glob('model*.safetensors'))) == 2)
        backend = 'mlx' if available else 'ollama'
    if backend not in ('mlx', 'ollama', 'ollama-lora'):
        raise SystemExit('Set LOGISTICS_GUIDE_BACKEND to mlx, ollama or ollama-lora.')
    env['LOGISTICS_GUIDE_BACKEND'] = backend
    print(f'Starting local guide with {backend}', flush=True)


def main():
    from dotenv import dotenv_values

    os.chdir(Path(__file__).resolve().parents[1])
    env = dict(os.environ)
    config = dotenv_values('.env.local')
    for key in ('LOGISTICS_DATABASE_URL', 'LOGISTICS_BUSINESS_KEY', 'LOGISTICS_ACTOR_REF', 'LOGISTICS_API_TOKEN'):
        if not env.get(key):
            if not config.get(key):
                raise SystemExit(f'Set {key} in .env.local first. See docs/purchasing/setup.md.')
            env[key] = config[key]
    try:
        model = int(env.get('LOGISTICS_GUIDE_OLLAMA_PORT') or config.get('LOGISTICS_GUIDE_OLLAMA_PORT') or 11438)
    except ValueError as exc:
        raise SystemExit('Set a numeric LOGISTICS_GUIDE_OLLAMA_PORT.') from exc
    if not 1024 <= model <= 65535 or model in (8001, 5173):
        raise SystemExit('Choose a separate model port between 1024 and 65535.')
    configure_backend(env, config)
    env['LOGISTICS_GUIDE_OLLAMA_PORT'] = str(model)
    signal.signal(signal.SIGTERM, lambda *_: sys.exit(0))
    try:
        with workspace(env, 5173, model) as children:
            print('Open http://127.0.0.1:5173/ and choose Ask LogisticsNerd. Press Ctrl+C to stop.', flush=True)
            while all(child.poll() is None for child in children):
                sleep(0.5)
            raise SystemExit('A service stopped. Restart the workspace to reconnect.')
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()
