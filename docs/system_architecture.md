# Studio architecture

Folio serves one local operator. The browser and HTTP API use the same loopback origin. One worker runs Whisper and Ollama sequentially to limit peak memory use. The browser can continue browsing the library and polling job status while that worker is busy.

```mermaid
flowchart LR
    Browser["Browser recorder or audio file"] --> API["Tornado /api/v1"]
    API --> Audio["Local audio files"]
    API --> Worker["Single background worker"]
    Audio --> ASR["Whisper CPU INT8"]
    Worker --> ASR
    ASR -->|Timestamped transcript| DB[(MySQL)]
    DB -->|Saved passages| Notes["Ollama and source checks"]
    Worker --> Notes
    Notes -->|Notes and quoted evidence| DB
    API <--> DB
    API -->|Notes, transcript or PDF| Browser
```

## Processing a lecture

1. The server accepts the audio and returns a job ID. A second submission while a worker is busy receives HTTP 409. The latest job status is stored in the media directory so a refreshed browser can reconnect.
2. Whisper decodes English speech and produces passage timestamps. The repository saves the transcript, passages, audio-quality measurements and source hash together. Whisper releases its weights before the summary model runs.
3. The summarizer groups passages to fit the model context, checks quoted evidence against its source passage and assembles the study notes. A matching quotation locates evidence. Semantic accuracy still requires review.
4. A correction creates a new MySQL revision. Notes can be published to that revision only while its saved source hash matches. If generation fails, the transcript remains available for retry.

## Operational boundaries

The job receipt describes the most recent submission. After a restart, interrupted processing is reported as failed, and retained audio or a saved transcript can be used to retry. A damaged receipt can be discarded independently of the lecture library. Audio files live on disk, and MySQL stores their references. Reconstructing a library with playable recordings requires both.

Folio exposes local MySQL and Ollama connection status in Studio settings. The QLoRA training pipeline runs separately from inference. Telegram delivery requires configured credentials and an explicit send action.
