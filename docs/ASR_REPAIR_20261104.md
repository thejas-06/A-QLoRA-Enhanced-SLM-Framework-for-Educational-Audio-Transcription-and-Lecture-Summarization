# Audio transcription repair — 4 November 2026

The default remains **Whisper large-v3-turbo, CPU INT8**, paired with the already selected Gemma4 summarizer. This repair changes the capture/recognition pipeline rather than downloading another model. English is now explicit, as confirmed by the user.

## Findings

The supplied transcript contains a repetition run and a timestamp jump from 01:27 back to 01:01. The code accepted decoder timestamps without checking them against the audio window. Thus an invented tail beyond a 30-second window could overlap the next real window. The old recognizer used beam size 1, automatic language detection, and default previous-text conditioning. These are observed configuration weaknesses; the original audio is unavailable, so they do not prove exactly which mechanism caused every wrong word.

The microphone overflow notice reports dropped device samples, not a count of lost words. Existing queue concatenation was already outside the callback lock. More ASR threads or a bigger model would not restore dropped samples. On this CPU-only machine, inference and microphone capture also competed while recording.

## Implemented flow

```mermaid
flowchart TD
    Mic[Selected microphone] --> Callback[Copy samples into bounded deque]
    Callback --> Writer[Background disk writer]
    Writer --> Disk[Local WAV parts and offset manifest]
    Disk --> Stop[After Stop: read bounded audio windows]
    Stop --> Split[Prefer quiet boundaries; preserve pause gaps]
    Split --> ASR[One Whisper worker; four CPU threads]
    ASR --> Check[Check timestamps and repetition]
    Check --> Review[Transcript review and audio playback]
    Review --> Notes[Release Whisper, then run Gemma4]
```

Capture and disk writing run concurrently. In the recommended mode, Whisper starts only after the microphone stops, preventing that ASR job from competing with capture. Live transcription remains an explicit optional mode. This deliberately trades live preview for capture reliability; it is not a claim of simultaneous real-time ASR on every lecture.

The existing deque bounds queued samples to 300 seconds (about 19.2 MB of mono float32 samples, plus object overhead). The disk consumer drains at most 30 seconds per part. The subsequent speech-window iterator retains roughly a current window and the next part, rather than loading an entire microphone recording into RAM. It prefers the middle of a quiet run of at least 200 ms within the last five seconds of a window. If none exists, the 30-second boundary remains. Every sample is retained exactly once; pause gaps are not joined. This does not guarantee that continuous speech never crosses a boundary.

## Recognition and safeguards

- English by default; language selection also applies to uploads.
- Beam size 5, temperature 0, previous-text conditioning disabled.
- VAD, word alignment, and hallucination/silence handling enabled.
- Optional course vocabulary hints, supplied by the user rather than automatically guessing technology names.
- Finite, nonnegative, chronological timestamp checks against actual sample duration. Tiny edge rounding is bounded; materially impossible passages are rejected, not assigned fabricated timestamps.
- Repetition checks operate within a rolling 30-second interval. A frequent four-word phrase triggers review; the app does not silently deduplicate speech. Intentional rapid repetition can also be flagged.
- Failed windows retain their actual audio ranges as errors. Available partial transcripts require acknowledgment before generating notes; rejected text is not silently fed to the summarizer.
- A microphone selector and an accurate default-device health label replace the assumption that the first enumerated device is the chosen input.

## Audio retention and UI

The recording page defaults to retaining original captured audio locally, with an explicit checkbox. Recordings are stored in `outputs/recordings/<session-id>/` as WAV parts plus a sample-offset manifest, about 230 MB per hour. Unchecking retention uses a temporary disk spool that is removed after processing. Uploaded files retain their existing temporary-file deletion behavior.

Saved microphone audio can be played from **Listen to saved audio**, including during error review and from saved lecture history. Lecture metadata retains the archive location and ASR settings. An entirely rejected transcript still exposes the errors and audio playback. Stop now shows processing progress while the queued audio is transcribed.

Existing historical transcripts were not rewritten. This repair cannot recover the user's original recording if it was not saved by the earlier application.

## Verification

The complete suite passed 60 tests after the capture, archive, playback, and UI changes. Six focused ASR tests then passed after tightening edge timestamps and adding a long-upload recurrence regression (61 unique tests across the suite and focused run). Checks cover sample conservation, pause gaps, bounded windows, capture-before-decode ordering, archive round trips, retention opt-out, playable review audio, impossible timestamps, backward passages, repetition loops, and ordinary phrase recurrence in long uploads.

A real cached-Whisper check used the existing 19.65-second Windows synthetic speech sample followed by 15 seconds of silence. Both old and repaired configurations produced the same four content sentences. The repaired path emitted no words in the silent tail and returned bounded timestamps. Model loading took 7.36 seconds; the old pass took 15.99 seconds and the repaired pass 8.65 seconds. The repaired pass ran second, so this is **not evidence of a 2x speedup**. This single clean synthetic example does not measure the user's accent, microphone, classroom noise, or real word error rate.

No microphone was activated for testing, no new model was downloaded, and no lecture audio was sent to a remote inference service.

Evidence: `outputs/validation/asr_repair_real_smoke.json`, `outputs/validation/asr_repair_final_tests.log`, and `tests/test_transcriber.py`. Pre-change files are under `outputs/backups/asr_repair_20261104/`.

## Model decision and next real recording

Keep large-v3-turbo for this laptop. The official model card describes turbo as a pruned large-v3 decoder, reducing 32 decoder layers to four for speed with a quality tradeoff. Full large-v3 can be evaluated later on the **same saved real audio** if errors remain, but it is not a remedy for sample loss or bad window bookkeeping. [Official model card](https://huggingface.co/openai/whisper-large-v3-turbo).

The faster-whisper implementation documents that disabling previous-text conditioning reduces failure loops such as repetition and timestamp drift. [Official implementation](https://github.com/SYSTRAN/faster-whisper/blob/master/faster_whisper/transcribe.py). PortAudio's callback must finish promptly, and high latency is the more robust device option; the app retains high latency and host-selected block sizes. [sounddevice stream documentation](https://python-sounddevice.readthedocs.io/en/latest/api/streams.html).

Restart Streamlit. Select English and the actual microphone. Leave live transcription unchecked and audio retention checked. For this project presentation, enter expected vocabulary such as `QLoRA, LoRA, Whisper, SLM, LLM, quantization, low-rank adaptation, knowledge distillation`. Use those hints only when those terms belong in the lecture. Record a short sample, stop, then listen to its saved audio while checking the transcript. This will distinguish capture problems from recognition errors and supply the real evidence missing from the previous run.
