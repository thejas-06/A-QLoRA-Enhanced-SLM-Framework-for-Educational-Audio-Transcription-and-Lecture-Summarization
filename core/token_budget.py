"""Offline prompt budgeting with a pinned tokenizer and conservative fallback."""
from functools import lru_cache
from pathlib import Path
import hashlib
import math
from config import PROJECT_ROOT, OLLAMA_MODEL, LLM_CONTEXT_TOKENS

TOKENIZER_SHA = 'cc8d3a0ce36466ccc1278bf987df5f71db1719b9ca6b4118264f45cb627bfe0f'
TEMPLATE_RESERVE = 256


@lru_cache(maxsize=4)
def _load_tokenizer(model):
    if model.split(':')[0] != 'gemma4':
        return None
    path = Path(PROJECT_ROOT) / 'outputs/tokenizers/gemma4/tokenizer.json'
    if not path.is_file():
        return None
    if hashlib.sha256(path.read_bytes()).hexdigest() != TOKENIZER_SHA:
        raise RuntimeError('Summary tokenizer checksum changed. Run the tokenizer setup before generating notes.')
    from tokenizers import Tokenizer
    return Tokenizer.from_file(str(path))


class TokenBudget:
    def __init__(self, model=None, context=LLM_CONTEXT_TOKENS):
        self.model = model or OLLAMA_MODEL
        self.context = context
        self.tokenizer = _load_tokenizer(self.model)
        self.method = 'gemma4-pinned-tokenizer+10%-margin' if self.tokenizer else 'utf8-byte-upper-estimate'

    def count(self, text):
        if self.tokenizer:
            return math.ceil(len(self.tokenizer.encode(text, add_special_tokens=False).ids) * 1.1)
        return len(text.encode('utf-8'))

    def usage(self, prompt, output_tokens):
        return {'method': self.method, 'input_tokens_budgeted': self.count(prompt) + TEMPLATE_RESERVE,
                'output_tokens_reserved': output_tokens, 'context_tokens': self.context}

    def fits(self, prompt, output_tokens):
        return self.count(prompt) + TEMPLATE_RESERVE + output_tokens <= self.context

    def require(self, prompt, output_tokens):
        if type(output_tokens) is not int or output_tokens <= 0:
            raise RuntimeError('A positive output-token limit is required for a bounded request.')
        usage = self.usage(prompt, output_tokens)
        if usage['input_tokens_budgeted'] + output_tokens > self.context:
            raise RuntimeError('This model request exceeds its context budget. No truncated notes were accepted.')
        return usage

    def groups(self, items, prompt_for, output_tokens):
        """Greedy bounded groups; never silently drop an oversized item."""
        result, current = [], []
        for item in items:
            if not self.fits(prompt_for([item]), output_tokens):
                raise RuntimeError('A single note exceeds the context budget; shorten its source passage and retry.')
            if current and not self.fits(prompt_for(current + [item]), output_tokens):
                result.append(current)
                current = []
            current.append(item)
        if current:
            result.append(current)
        return result
