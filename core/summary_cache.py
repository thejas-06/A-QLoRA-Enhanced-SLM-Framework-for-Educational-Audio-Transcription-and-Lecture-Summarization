"""Resume validated extraction calls, keyed by installed weights and exact request."""
import hashlib
import json
from pathlib import Path
from config import OUTPUTS_DIR
from core.llm_client import list_models


class SummaryCache:
    def __init__(self, model, version, root=None, digest=None):
        self.root = Path(root or Path(OUTPUTS_DIR) / 'summary_checkpoints')
        name = model if ':' in model else model + ':latest'
        self.digest = digest or next((m.get('digest') for m in list_models() if m['name'] == name), None)
        self.model, self.version = name, version

    def key(self, prompt, schema, options):
        if not self.digest:
            return None
        payload = [self.model, self.digest, self.version, prompt, schema, options]
        return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False).encode()).hexdigest()

    def get(self, key):
        if key is None:
            return None
        try:
            data = json.loads((self.root / f'{key}.json').read_text(encoding='utf-8'))
            return data if isinstance(data, dict) and 'data' in data and 'metadata' in data else None
        except (OSError, ValueError):
            return None

    def put(self, key, data, metadata):
        if key is None:
            return
        self.root.mkdir(parents=True, exist_ok=True)
        path = self.root / f'{key}.json'
        # Unique temporary path also permits concurrent independent UI sessions.
        from uuid import uuid4
        temp = self.root / f'{key}.{uuid4().hex}.tmp'
        try:
            temp.write_text(json.dumps({'data': data, 'metadata': metadata}, ensure_ascii=False), encoding='utf-8')
            temp.replace(path)
        finally:
            temp.unlink(missing_ok=True)
