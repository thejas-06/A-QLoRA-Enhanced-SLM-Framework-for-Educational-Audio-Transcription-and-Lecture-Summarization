"""Central configuration for the Smart Lecture Summarization System."""

import os
from dotenv import load_dotenv
from core.prompts import MAP_PROMPT_TEMPLATE, REDUCE_PROMPT_TEMPLATE


# ---------------------------------------------------------------------------
# Environment
# ---------------------------------------------------------------------------

def load_env() -> None:
    """Load environment variables from .env file."""
    load_dotenv()


# ---------------------------------------------------------------------------
# UI
# ---------------------------------------------------------------------------

APP_TITLE: str = "🎓 AI-Powered Academic Intelligence System"
APP_SUBTITLE: str = "Your AI-powered classroom assistant"

# ---------------------------------------------------------------------------
# Ollama / LLM
# ---------------------------------------------------------------------------

load_env()  # Evaluate environment-backed constants after loading .env.
OLLAMA_URL = os.getenv("OLLAMA_URL", "http://localhost:11434")
OLLAMA_MODEL: str = os.getenv("OLLAMA_MODEL", "gemma4:e2b-it-q4_K_M")
OLLAMA_MODELS = ("gemma4:e2b-it-q4_K_M", "qwen3.5:4b-q4_K_M", "gemma3:4b",
                 "lecture-gemma2-qlora", "llama3.2:3b", "phi4-mini:latest", "lecture-summarizer-custom")
LLM_CONTEXT_TOKENS: int = 4096
LLM_OUTPUT_TOKENS: int = 600
LLM_MAP_OUTPUT_TOKENS: int = 1000  # Preserve facts/tasks from a full 1,000-word chunk.
LLM_SEED: int = 42

# Timeout for each LLM call (seconds) — generous for CPU-only inference
LLM_REQUEST_TIMEOUT: int = 300

# ---------------------------------------------------------------------------
# Audio Recording
# ---------------------------------------------------------------------------

AUDIO_SAMPLE_RATE: int = 16000  # 16 kHz — what Whisper expects
AUDIO_CHANNELS: int = 1        # mono recording

# ---------------------------------------------------------------------------
# Transcription
# ---------------------------------------------------------------------------

WHISPER_MODEL_SIZE: str = "large-v3-turbo"
# Device and compute forced to CPU — no GPU on this machine
WHISPER_DEVICE: str = "cpu"
WHISPER_COMPUTE_TYPE: str = "int8"  # lowest RAM footprint on CPU
# English is explicit for this user's recordings; the UI can select auto-detection.
WHISPER_LANGUAGE: str | None = "en"
WHISPER_CPU_THREADS: int = 4
WHISPER_BEAM_SIZE: int = 3
WHISPER_WORD_TIMESTAMPS: bool = False  # Passage timestamps remain available.

# ---------------------------------------------------------------------------
# Chunking
# ---------------------------------------------------------------------------

CHUNK_SIZE_WORDS: int = 1000
CHUNK_OVERLAP_WORDS: int = 50

# ---------------------------------------------------------------------------
# Background Transcription
# ---------------------------------------------------------------------------

# How often (in seconds) to slice the audio buffer and transcribe a segment.
# Smaller = faster response on Stop (less audio waiting to be transcribed).
# Each ASR call is capped at this duration; latency must be measured on target hardware.
SEGMENT_DURATION_SEC: int = 30
MAX_BUFFER_SECONDS: int = 300
RECORDING_POLL_SECONDS: float = 0.2

# ---------------------------------------------------------------------------
# Prompt Templates
# ---------------------------------------------------------------------------

# Minimum words needed before we even attempt summarization
MIN_TRANSCRIPT_WORDS: int = 30



# Telegram config — read lazily via functions (not at import time)
# because load_env() must be called first
def get_telegram_token() -> str:
    return os.getenv("TELEGRAM_BOT_TOKEN", "")

def get_telegram_chat_id() -> str:
    return os.getenv("TELEGRAM_CHAT_ID", "")

# ---------------------------------------------------------------------------
# Paths
# ---------------------------------------------------------------------------

PROJECT_ROOT: str = os.path.dirname(os.path.abspath(__file__))
OUTPUTS_DIR: str = os.path.join(PROJECT_ROOT, "outputs")
MYSQL_DATABASE = os.getenv("MYSQL_DATABASE", "folio")


def mysql_options() -> dict:
    """Connection settings for the local application account."""
    return {
        "host": os.getenv("MYSQL_HOST", "127.0.0.1"),
        "port": int(os.getenv("MYSQL_PORT", "3306")),
        "user": os.getenv("MYSQL_USER", "folio_app"),
        "password": os.getenv("MYSQL_PASSWORD", ""),
        "charset": "utf8mb4",
        "connection_timeout": 5,
    }
