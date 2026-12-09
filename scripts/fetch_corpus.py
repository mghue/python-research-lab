"""Download a versioned, attributed corpus; no API credentials needed."""
import hashlib
import json
import urllib.request
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

ROOT = Path(__file__).resolve().parents[1]
TAG = 'v3.13.0'
TUTORIAL = ['appetite', 'interpreter', 'introduction', 'controlflow', 'datastructures',
            'modules', 'inputoutput', 'errors', 'classes', 'stdlib', 'stdlib2',
            'venv', 'whatnow', 'interactive', 'floatingpoint']
LIBRARY = ['asyncio', 'asyncio-task', 'asyncio-sync', 'asyncio-queue', 'concurrent.futures',
           'threading', 'multiprocessing', 'sqlite3', 'csv', 'json', 'pathlib', 'typing',
           'dataclasses', 'collections', 'itertools', 'functools', 'contextlib', 'unittest',
           'logging', 'argparse', 'ast', 'exceptions', 'subprocess', 'venv', 'os']
PATHS = [f'tutorial/{x}.rst' for x in TUTORIAL] + [f'library/{x}.rst' for x in LIBRARY]

def fetch(path):
    url = f'https://raw.githubusercontent.com/python/cpython/{TAG}/Doc/{path}'
    body = urllib.request.urlopen(url, timeout=60).read()
    local = path.replace('/', '__')
    (ROOT / 'data/corpus' / local).write_bytes(body)
    return {'id': local, 'path': path, 'url': url,
            'source_url': f'https://github.com/python/cpython/blob/{TAG}/Doc/{path}',
            'sha256': hashlib.sha256(body).hexdigest(), 'bytes': len(body)}

if __name__ == '__main__':
    (ROOT / 'data/corpus').mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(max_workers=6) as pool:
        entries = list(pool.map(fetch, PATHS))
    license_text = urllib.request.urlopen(
        f'https://raw.githubusercontent.com/python/cpython/{TAG}/LICENSE', timeout=60).read()
    (ROOT / 'data/CPYTHON_LICENSE.txt').write_bytes(license_text)
    (ROOT / 'data/manifest.json').write_text(json.dumps(
        {'repository': 'python/cpython', 'tag': TAG, 'documents': entries}, indent=2))
    print(f'Downloaded {len(entries)} documents, {sum(e["bytes"] for e in entries):,} bytes')
