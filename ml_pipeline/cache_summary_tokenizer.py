"""One-time connected setup; runtime never downloads a tokenizer or model."""
from pathlib import Path
import hashlib
import requests
from tokenizers import Tokenizer

REVISION = '291f4c095bb92d9293c405100babf9a6e5afaa52'
SHA256 = 'cc8d3a0ce36466ccc1278bf987df5f71db1719b9ca6b4118264f45cb627bfe0f'

if __name__ == '__main__':
    path = Path('outputs/tokenizers/gemma4/tokenizer.json')
    path.parent.mkdir(parents=True, exist_ok=True)
    if not path.exists():
        response = requests.get(f'https://huggingface.co/google/gemma-4-E2B-it/resolve/{REVISION}/tokenizer.json', timeout=120)
        response.raise_for_status()
        if hashlib.sha256(response.content).hexdigest() != SHA256:
            raise RuntimeError('Unexpected tokenizer digest; refusing to install.')
        temporary = path.with_suffix('.tmp')
        temporary.write_bytes(response.content)
        Tokenizer.from_file(str(temporary))
        temporary.replace(path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != SHA256:
        raise RuntimeError('Cached tokenizer does not match the pinned revision.')
    print('Pinned Gemma4 tokenizer cached:', path)
