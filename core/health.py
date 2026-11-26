"""Centralized system health checks.

Single place to verify all external dependencies are available.
Returns an immutable SystemStatus snapshot.
"""

from __future__ import annotations

from dataclasses import dataclass

from config import MYSQL_DATABASE, OLLAMA_MODEL


@dataclass(frozen=True)
class ComponentStatus:
    """Health of a single system component."""
    name: str
    ok: bool
    detail: str


@dataclass(frozen=True)
class SystemStatus:
    """Immutable snapshot of all system components."""
    components: tuple[ComponentStatus, ...]

    @property
    def all_ok(self) -> bool:
        return all(c.ok for c in self.components)


def check_all(model: str = OLLAMA_MODEL) -> SystemStatus:
    """Run all health checks and return a snapshot."""
    return SystemStatus(
        components=(
            _check_ollama(model),
            _check_whisper(),
            _check_microphone(),
            _check_database(),
        )
    )


def _check_ollama(model: str = OLLAMA_MODEL) -> ComponentStatus:
    """Verify Ollama is running and the model is available."""
    try:
        from core.llm_client import check_ollama_health
        ok = check_ollama_health(model)
        detail = f"{model} ready" if ok else f"Ollama offline or {model} not installed"
        return ComponentStatus("Ollama LLM", ok, detail)
    except Exception as exc:
        return ComponentStatus("Ollama LLM", False, str(exc))


def _check_whisper() -> ComponentStatus:
    """Verify faster-whisper is importable (model loads lazily on first use)."""
    try:
        import faster_whisper  # noqa: F401
        return ComponentStatus("Whisper ASR", True, "faster-whisper installed")
    except ImportError:
        return ComponentStatus("Whisper ASR", False, "faster-whisper not installed")


def _check_microphone() -> ComponentStatus:
    """Verify at least one audio input device is available."""
    try:
        import sounddevice as sd
        devices = sd.query_devices()
        input_devices = [d for d in devices if d["max_input_channels"] > 0]
        if input_devices:
            name = sd.query_devices(kind="input")["name"]
            return ComponentStatus("Microphone", True, f"{name}")
        return ComponentStatus("Microphone", False, "No input device found")
    except Exception as exc:
        return ComponentStatus("Microphone", False, str(exc))


def _check_database() -> ComponentStatus:
    """Check access to the configured MySQL lecture table."""
    try:
        from core.database import transaction
        with transaction(MYSQL_DATABASE) as cursor:
            cursor.execute("SELECT id FROM lectures LIMIT 1")
            cursor.fetchall()
        return ComponentStatus("Database", True, "MySQL connected")
    except Exception as exc:
        return ComponentStatus("Database", False, str(exc))
