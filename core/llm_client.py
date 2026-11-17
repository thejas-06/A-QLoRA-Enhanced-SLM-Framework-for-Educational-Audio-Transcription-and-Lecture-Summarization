"""Ollama client with explicit model selection and reproducible run metadata."""
from dataclasses import dataclass
from typing import Any
import requests
from config import (OLLAMA_URL, OLLAMA_MODEL, LLM_REQUEST_TIMEOUT,
                    LLM_CONTEXT_TOKENS, LLM_OUTPUT_TOKENS, LLM_SEED)


@dataclass(frozen=True)
class LLMResult:
    """Generated text and server-reported execution metadata."""
    text: str
    metadata: dict[str, Any]


def generation_profile(model: str) -> dict[str, Any]:
    """Match the measured local profile; do not inherit a model's thinking default."""
    profile = {"options": {"temperature": 0, "seed": LLM_SEED,
                           "num_ctx": LLM_CONTEXT_TOKENS, "num_predict": LLM_OUTPUT_TOKENS}}
    if model.split(":", 1)[0] in ("qwen3.5", "gemma4"):
        profile["think"] = False
    return profile


def list_models() -> list[dict]:
    """Read installed models, distinguishing an absent model from an offline server."""
    try:
        response = requests.get(f"{OLLAMA_URL}/api/tags", timeout=5)
        response.raise_for_status()
        models = response.json()["models"]
        if not isinstance(models, list) or not all(isinstance(m, dict) and "name" in m for m in models):
            raise ValueError("Malformed installed-model list")
        return models
    except (requests.RequestException, ValueError, KeyError, TypeError) as exc:
        raise RuntimeError("Cannot read Ollama models. Start Ollama and check its address.") from exc


def unload_model(model: str) -> None:
    """Request release of LLM weights before the next recording session."""
    try:
        requests.post(f"{OLLAMA_URL}/api/generate", json={"model": model, "keep_alive": 0},
                      timeout=5).raise_for_status()
    except requests.RequestException:
        pass  # An unavailable server cannot be unloaded; inference errors are reported separately.


def check_ollama_health(model: str | None = None) -> bool:
    """Check server availability and optionally the selected model."""
    try:
        models = list_models()
        target = model if model and ":" in model else f"{model}:latest"
        return model is None or any(item.get("name") == target for item in models)
    except RuntimeError:
        return False


def query_llm_result(prompt: str, model: str | None = None,
                     options: dict | None = None, *, schema: dict | None = None,
                     budget=None) -> LLMResult:
    """Generate without UI coupling and retain exact options and token timings."""
    selected = model or OLLAMA_MODEL
    profile = generation_profile(selected)
    generation = profile["options"]
    generation.update(options or {})
    if budget:
        generation['num_ctx'] = budget.context
    budget_usage = budget.require(prompt, generation['num_predict']) if budget else None
    payload = {"model": selected, "prompt": prompt, "stream": False, **profile}
    if schema is not None:
        payload['format'] = schema
    try:
        response = requests.post(f"{OLLAMA_URL}/api/generate", json=payload,
                                 timeout=LLM_REQUEST_TIMEOUT)
        response.raise_for_status()
        data = response.json()
    except requests.Timeout as exc:
        raise RuntimeError("Ollama timed out. Your transcript is retained; retry when ready.") from exc
    except requests.ConnectionError as exc:
        raise RuntimeError("Cannot connect to Ollama. Start it with 'ollama serve'.") from exc
    except requests.HTTPError as exc:
        raise RuntimeError(f"Ollama rejected model '{selected}' (HTTP {response.status_code}). "
                           "Check that the selected model is installed.") from exc
    except (requests.RequestException, ValueError) as exc:
        raise RuntimeError("Ollama returned an invalid response.") from exc
    if not isinstance(data, dict) or not isinstance(data.get("response"), str):
        raise RuntimeError("Ollama response did not contain generated text.")
    text = data["response"].strip()
    if not text:
        raise RuntimeError("Ollama returned empty text.")
    keys = ("model", "created_at", "done_reason", "total_duration", "load_duration",
            "prompt_eval_count", "prompt_eval_duration", "eval_count", "eval_duration")
    metadata = {key: data.get(key) for key in keys}
    metadata.update(requested_model=selected, options=generation)
    if budget_usage:
        metadata['token_budget'] = budget_usage
        actual = metadata.get('prompt_eval_count')
        if isinstance(actual, int) and actual + generation['num_predict'] > budget.context:
            raise RuntimeError('The model used more prompt tokens than reserved. Result rejected; reduce the request size.')
    if "think" in profile:
        metadata["think"] = profile["think"]
    return LLMResult(text, metadata)


def query_llm(prompt: str, model: str | None = None, options: dict | None = None, *, budget=None) -> str:
    """Return a complete response, rejecting output cut off by its token limit."""
    result = query_llm_result(prompt, model, options=options, budget=budget)
    if result.metadata.get("done_reason") == "length":
        raise RuntimeError("The summary reached its output limit and is incomplete. "
                           "Use a shorter transcript or increase LLM_OUTPUT_TOKENS.")
    return result.text
