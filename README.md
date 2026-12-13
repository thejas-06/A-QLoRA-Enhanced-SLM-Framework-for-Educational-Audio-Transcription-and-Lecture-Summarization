# Folio Lecture Studio

**A QLoRA-Enhanced SLM Framework for Educational Audio Transcription and Lecture Summarization**

Folio is a local-first workspace for turning English lecture recordings into timestamped transcripts and structured study notes. It combines Whisper speech recognition, local language models served by Ollama, and a separate QLoRA experiment for adapting Gemma 2 to lecture summarization.

## What Folio does

- Record a lecture in the browser or import an audio file up to 128 MiB.
- Review timestamped passages, open the supporting excerpts for generated notes, and inspect topic notes and assignments.
- Correct transcript text and regenerate notes in a new revision while retaining the original transcript.
- Download a transcript or PDF. Optionally share notes through Telegram with explicit confirmation.

Folio serves the browser UI and its API from the same local address. One background worker runs transcription and note generation in sequence to limit peak memory use. MySQL stores transcripts, revisions, and note metadata. Audio files stay on disk when retention is enabled. If note generation fails after transcription, the saved transcript can be used to retry. A source excerpt helps readers check a claim. It can still contain a transcription error or be misinterpreted by the model. [Architecture and recovery behavior](docs/system_architecture.md)

## Run locally on Windows

Install Python 3.11, MySQL Server 8, and Ollama. Make the MySQL Server `bin` directory available on PATH. Run the following from the project root in PowerShell.

### 1. Create the environment and configure storage

```powershell
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m tools.setup_folio_mysql
```

The setup command configures a dedicated MySQL instance at `127.0.0.1:3307`, creates the `folio` schema, and saves credentials in a local `.env`. The data directory is `%LOCALAPPDATA%\FolioLectureStudio\mysql\data`. To use an existing MySQL server instead, configure the `MYSQL_*` settings in your own `.env` and provision a schema with `utf8mb4` encoding. The application account needs SELECT, INSERT, UPDATE, DELETE, CREATE, and REFERENCES. The optional SQLite importer also needs ALTER. [Environment variable template](.env.example)

### 2. Prepare the models

Start Ollama with `ollama serve` if it is stopped. With internet access, install the default summarizer, cache the checksum-verified Gemma tokenizer for prompt sizing, and cache Whisper for local transcription.

```powershell
ollama pull gemma4:e2b-it-q4_K_M
.\venv\Scripts\python.exe -m ml_pipeline.cache_summary_tokenizer
.\venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
```

### 3. Start Folio

```powershell
.\venv\Scripts\python.exe -m studio.server
```

Open [Folio Studio](http://127.0.0.1:8765). Choose **New recording** or **Import audio**, and keep the browser tab open until the upload finishes. **Studio settings** lists the available model profiles. The [API health endpoint](http://127.0.0.1:8765/api/v1/health) reports MySQL and Ollama status separately.

## QLoRA experiment

The experimental adapter was trained on `google/gemma-2-2b-it`. The saved run used **49 training pairs from 35 source IDs** and updated **20,766,720 trainable parameters**, about **0.79%** of the parameter count reported by the trainer. Its same-base smoke comparison used a synthetic lecture about database indexes. The adapter missed details the base retained, and this case is too small to establish a quality improvement. The application defaults to **Gemma 4 E2B** based on the local model comparison. The experimental adapter is selectable as `lecture-gemma2-qlora` after importing the matching merged Gemma 2 export. [QLoRA evidence notebook](ml_pipeline/qlora_evidence.ipynb) · [Local model comparison](docs/LOCAL_MODEL_COMPARISON_20261101.md)

| Resource | Purpose |
| --- | --- |
| [Training notebook](ml_pipeline/qlora_finetune.ipynb) | Fine-tuning configuration and saved run output |
| [Adapter evaluation notebook](ml_pipeline/kaggle_adapter_evaluation.ipynb) | Compare the same base model with the adapter disabled and enabled, then optionally export merged weights |
| [Deployment guide](ml_pipeline/DEPLOYMENT.md) | Prepare the Kaggle evaluation inputs and import the merged model into Ollama |
| [Evaluation cases](ml_pipeline/evaluation_cases.example.jsonl) | Synthetic smoke input for the local benchmark |

The repository includes training source IDs and hashes for exact-text and source-overlap checks. Original recordings, training pairs, model weights, and full execution artifacts are stored locally. Reproducing the saved notebook runs requires supplying their datasets and model artifacts separately. A quality comparison should use independent lectures with reviewed references.

## Verify and benchmark

Run the MySQL and tokenizer setup steps before the regression suite.

```powershell
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -B -m unittest discover -s tests
```

The database tests use disposable schemas and the `MYSQL_TEST_USER` and `MYSQL_TEST_PASSWORD` credentials created by local setup. A separately managed test server must allow its test account to create, use, and drop uniquely named `folio_test_<uuid>` schemas. The suite covers application behavior and uses simulated audio or model responses where applicable. [ASR evaluation notes](docs/ASR_REPAIR_20261104.md) · [Transcript revision evaluation](docs/TRANSCRIPT_REVISIONS_20261117.md)

With Ollama running and the default model installed, run the synthetic smoke case using a fresh output path.

```powershell
.\venv\Scripts\python.exe -m ml_pipeline.run_benchmark --dataset ml_pipeline/evaluation_cases.example.jsonl --models gemma4:e2b-it-q4_K_M --output outputs/benchmark-smoke.json
```

## Repository layout

| Path | Responsibility |
| --- | --- |
| [studio/](studio/) | Browser interface, versioned Tornado API, and background job coordination |
| [core/](core/) | Audio processing, Whisper and Ollama integration, source checks, revision tracking, and MySQL storage |
| [export/](export/) | PDF rendering and operator-confirmed Telegram delivery |
| [ml_pipeline/](ml_pipeline/) | QLoRA notebooks, model packaging, and evaluation |
| [tools/](tools/) | Local MySQL setup and optional SQLite migration |
| [tests/](tests/) | Regression tests and database fixtures |
| [ui/](ui/) | Alternate Streamlit interface with optional live transcription preview |
| [docs/](docs/) | Architecture and evaluation notes |

The alternate entry points are `.\venv\Scripts\python.exe -m streamlit run app.py` and `.\venv\Scripts\python.exe run_pipeline.py 30`. Back up MySQL together with the retained audio under `outputs/studio_audio/` and `outputs/recordings/`. For a one-time SQLite import, stop the services writing to the library and run `.\venv\Scripts\python.exe -m tools.import_legacy_library path\to\lecture_history.db`.

## History

The initial Git history was assembled on 9 December 2026 from an existing local project. The commits group the surviving files by feature. The earliest five commits use assigned dates from 8 to 16 November 2026. Other reconstructed dates reflect documented milestones. Exact intermediate working trees and original push times are unavailable.
