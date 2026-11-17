"""Phase 1 terminal entry point — record, transcribe, and summarize a lecture."""

import sys

from config import load_env, OLLAMA_MODEL, WHISPER_MODEL_SIZE
from core.llm_client import check_ollama_health, unload_model
from core.audio_recorder import record_for_duration
from core.transcriber import transcribe_audio, release_model
from core.summarizer import summarize_transcript

# Default recording duration for terminal testing
DEFAULT_DURATION_SECONDS: int = 30


def _parse_duration() -> int:
    """Read an optional duration from command-line args."""
    if len(sys.argv) > 1:
        try:
            duration = int(sys.argv[1])
            if duration < 5:
                print("⚠️  Minimum duration is 5 seconds. Using 5.")
                return 5
            return duration
        except ValueError:
            print(f"⚠️  Invalid duration '{sys.argv[1]}'. Using default {DEFAULT_DURATION_SECONDS}s.")
    return DEFAULT_DURATION_SECONDS


def main() -> None:
    """Run the full lecture summarization pipeline from the terminal."""
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    load_env()

    print("=" * 60)
    print("🎓 Smart Lecture Summarization — Phase 1 Pipeline")
    print("=" * 60)

    # Step 0 — Pre-flight: check Ollama
    print("\n🔍 Checking Ollama connection...")
    if not check_ollama_health():
        print(
            "\n❌ Cannot reach Ollama at localhost:11434.\n"
            "   Please make sure Ollama is running:\n"
            "   1. Check the system tray for the Ollama icon\n"
            "   2. Or open CMD and run: ollama serve\n"
            "   3. Verify with: ollama ps"
        )
        sys.exit(1)
    print("✅ Ollama is running and reachable.\n")

    # Step 1 — Record audio
    duration = _parse_duration()
    print(f"🎙️  Recording for {duration} seconds... Speak now!\n")

    try:
        audio = record_for_duration(duration)
    except RuntimeError as exc:
        print(f"\n❌ Recording error: {exc}")
        sys.exit(1)

    print(f"✅ Recording complete. Captured {len(audio) / 16000:.1f}s of audio.\n")

    # Step 2 — Transcribe
    print(f"📝 Transcribing audio with cached faster-whisper ({WHISPER_MODEL_SIZE})...")

    try:
        transcript = transcribe_audio(audio)
    except RuntimeError as exc:
        print(f"\n❌ Transcription error: {exc}")
        sys.exit(1)

    word_count = len(transcript.split())
    print(f"✅ Transcription complete. {word_count} words.\n")
    print("-" * 60)
    print("📄 TRANSCRIPT:")
    print("-" * 60)
    print(transcript)
    print("-" * 60)

    # Step 3 — Summarize using Map-Reduce
    print(f"\n🤖 Summarizing with {OLLAMA_MODEL} via Ollama (Map-Reduce)...")
    print("   This will take a few minutes on CPU. Please wait.\n")

    try:
        release_model()
        summary = summarize_transcript(transcript)
    except RuntimeError as exc:
        print(f"\n❌ Summarization error: {exc}")
        sys.exit(1)

    finally:
        unload_model(OLLAMA_MODEL)

    # Step 4 — Display result
    print("\n" + "=" * 60)
    print("📋 LECTURE SUMMARY")
    print("=" * 60)
    print(summary)
    print("=" * 60)
    print("\n✅ Pipeline complete. Phase 1 test successful!")


if __name__ == "__main__":
    main()
