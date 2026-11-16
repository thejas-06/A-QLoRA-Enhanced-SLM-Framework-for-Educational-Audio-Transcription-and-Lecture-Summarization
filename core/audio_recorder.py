"""Session-owned microphone capture with exclusive device ownership."""
import threading
import numpy as np
import sounddevice as sd
from config import AUDIO_CHANNELS, AUDIO_SAMPLE_RATE, MAX_BUFFER_SECONDS
from core.audio_buffer import AudioBlock, AudioBuffer

_device_lock = threading.Lock()


class AudioRecorder:
    """Own one stream and its timestamped, bounded queue."""

    def __init__(self, device: int | None = None) -> None:
        self.buffer = AudioBuffer(AUDIO_SAMPLE_RATE * MAX_BUFFER_SECONDS)
        self._stream = None
        self._owns_device = False
        self._started = False
        self._callback_error: str | None = None
        self._overflow_count = 0
        self._received_samples = 0
        self._first_overflow_sample: int | None = None
        self._device = device

    def start(self) -> None:
        """Acquire the microphone once for this session."""
        if self._started:
            raise RuntimeError("This recorder has already been started.")
        if not _device_lock.acquire(blocking=False):
            raise RuntimeError("Another lecture is already using the microphone.")
        self._owns_device = True
        try:
            self._stream = sd.InputStream(samplerate=AUDIO_SAMPLE_RATE, channels=AUDIO_CHANNELS,
                                          dtype="float32", callback=self._callback,
                                          latency="high", blocksize=0, device=self._device)
            self._stream.start()
            self._started = True
        except Exception as exc:
            self.stop()
            raise RuntimeError("Could not open the microphone. Check the input device.") from exc

    def _callback(self, indata: np.ndarray, frames: int, time_info: object, status: object) -> None:
        """Queue samples; report device overflow instead of concealing gaps."""
        if status and status.input_overflow:
            self._overflow_count += 1
            if self._first_overflow_sample is None:
                self._first_overflow_sample = self._received_samples
        elif status:
            self._callback_error = f"Audio device reported {status}; transcript may have gaps."
        self._received_samples += frames
        self.buffer.append(indata)
        if self.buffer.error:
            raise sd.CallbackStop

    def stop(self) -> None:
        """Stop accepting audio before waiting for stream cleanup."""
        self.buffer.close()
        try:
            if self._stream is not None:
                try:
                    self._stream.stop()
                finally:
                    self._stream.close()
        except Exception as exc:
            self._callback_error = f"Microphone cleanup failed: {exc}"
        finally:
            self._stream = None
            if self._owns_device:
                self._owns_device = False
                _device_lock.release()

    def pause(self) -> None:
        """Exclude subsequent audio while preserving prior speech."""
        self.buffer.set_paused(True)

    def resume(self) -> None:
        """Accept subsequent audio with its original timeline offset."""
        self.buffer.set_paused(False)

    def take(self, limit: int, final: bool = False) -> AudioBlock | None:
        """Return a bounded audio block for transcription."""
        return self.buffer.take(limit, final)

    @property
    def error(self) -> str | None:
        """Return any capture error requiring operator review."""
        return self.buffer.error or self._callback_error

    @property
    def diagnostics(self) -> dict:
        """Report device events separately from failed transcription ranges."""
        return {"input_overflow_count": self._overflow_count,
                "first_overflow_capture_seconds": (self._first_overflow_sample / AUDIO_SAMPLE_RATE
                    if self._first_overflow_sample is not None else None),
                "received_seconds": self._received_samples / AUDIO_SAMPLE_RATE}

    @property
    def warnings(self) -> list[str]:
        """Overflow proves sample loss, but not necessarily missing speech."""
        if not self._overflow_count:
            return []
        return [f"Microphone input overflow reported {self._overflow_count} time(s). "
                "Some audio samples were dropped; whether speech was lost is unknown. "
                "Review the transcript. Timestamps after a dropout may be approximate."]


def record_for_duration(seconds: int) -> np.ndarray:
    """Record a short terminal sample with guaranteed microphone cleanup."""
    recorder = AudioRecorder()
    recorder.start()
    try:
        sd.sleep(int(seconds * 1000))
    except KeyboardInterrupt:
        pass
    finally:
        recorder.stop()
    if recorder.error:
        raise RuntimeError(recorder.error)
    block = recorder.take(max(1, recorder.buffer.pending_samples), final=True)
    if block is None:
        raise RuntimeError("No audio was captured.")
    return block.audio
