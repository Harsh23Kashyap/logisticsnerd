"""Download and verify the experimental Windows GGUF before importing it into Ollama."""
import hashlib
from pathlib import Path
import shutil
import subprocess

import httpx

TAG = 'ministral-3-8b-2512-gguf-lora-v1'
URL = f'https://github.com/somadisingh/logisticsnerd/releases/download/{TAG}/'
CACHE = Path(__file__).resolve().parents[1] / '.local-planning' / TAG
MODEL = 'logisticsnerd-ministral:v1'
FILE = 'ministral-lora-v1.gguf'
MANIFEST = '6bbe51cbe761da7c8a5344b69fc92ff5bb4f91e71e555d23630b3180d24b4a1c'


def digest(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest()


def download(client, name, expected):
    path = CACHE / name
    if path.exists() and digest(path) == expected:
        return path
    print(f'Downloading {name}', flush=True)
    temp = path.with_suffix(path.suffix + '.partial')
    with client.stream('GET', URL + name) as response:
        response.raise_for_status()
        with temp.open('wb') as out:
            for block in response.iter_bytes(1024 * 1024):
                out.write(block)
    if digest(temp) != expected:
        raise SystemExit(f'Checksum mismatch for {name}. Import cancelled.')
    temp.replace(path)
    return path


def main():
    if not shutil.which('ollama'):
        raise SystemExit('Install Ollama and reopen the terminal.')
    subprocess.run(['ollama', 'list'], check=True)
    CACHE.mkdir(parents=True, exist_ok=True)
    model = CACHE / FILE
    with httpx.Client(follow_redirects=True, timeout=120) as client:
        manifest = download(client, 'SHA256SUMS', MANIFEST)
        hashes = {name: sha for sha, name in (line.split() for line in manifest.read_text().splitlines())}
        download(client, 'Modelfile', hashes['Modelfile'])
        download(client, 'LICENSE-2.0.txt', hashes['LICENSE-2.0.txt'])
        if not model.exists() or digest(model) != hashes[FILE]:
            with model.open('wb') as out:
                for i in range(1, 5):
                    part = f'{FILE}.part{i}'
                    with download(client, part, hashes[part]).open('rb') as source:
                        shutil.copyfileobj(source, out)
            if digest(model) != hashes[FILE]:
                raise SystemExit('Combined GGUF failed verification. Import cancelled.')
    subprocess.run(['ollama', 'create', MODEL, '-f', 'Modelfile'], cwd=CACHE, check=True)
    subprocess.run(['ollama', 'show', MODEL], check=True)


if __name__ == '__main__':
    main()
