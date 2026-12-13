# Folio Lecture Studio

Folio turns English lecture audio into editable, timestamped transcripts and study notes on one laptop. Students can inspect a note’s quoted source, review assignments, and export a PDF. An instructor can correct a passage and generate a new revision while retaining the original.

The initial Git history was assembled on 9 December 2026 from an existing local project. The commits group the surviving files by feature. The earliest five commits use assigned dates from 8 to 16 November 2026. Other reconstructed dates reflect documented milestones. Exact intermediate working trees and original push times are unavailable.

## Run on the configured laptop

From the project root in PowerShell, start the studio and open [Folio](http://127.0.0.1:8765).

```powershell
.\venv\Scripts\python.exe -m studio.server
```

**New recording** captures microphone audio in the browser. **Import audio** accepts files up to 128 MiB. Keep the tab open until the upload finishes. Folio saves the transcript before generating notes, so you can retry generation from the library if Ollama goes offline. **Studio settings** shows the connected database and installed model profiles. The [health endpoint](http://127.0.0.1:8765/api/v1/health) reports MySQL and Ollama status independently.

The default summarizer is `gemma4:e2b-it-q4_K_M`. Select `lecture-gemma2-qlora` to run the separately trained Gemma 2 adapter. See the [local model comparison](docs/LOCAL_MODEL_COMPARISON_20261101.md) for the choice of default.

## Set up another Windows laptop

Install Python 3.11, MySQL Server 8 and Ollama. Make the MySQL Server `bin` directory available on PATH. From the project root, create the environment and set up Folio’s local database.

```powershell
py -3.11 -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m tools.setup_folio_mysql
```

Start Ollama if necessary with `ollama serve`. During connected setup, install the default summarizer, cache the pinned Gemma tokenizer for prompt sizing, and cache Whisper for offline transcription. Run the tokenizer setup before the regression suite as well. It verifies the local file against a SHA-256 digest.

```powershell
ollama pull gemma4:e2b-it-q4_K_M
.\venv\Scripts\python.exe -m ml_pipeline.cache_summary_tokenizer
.\venv\Scripts\python.exe -c "from faster_whisper import WhisperModel; WhisperModel('large-v3-turbo', device='cpu', compute_type='int8')"
```

Folio’s dedicated MySQL instance listens on `127.0.0.1:3307` and starts on demand. The schema is `folio`. Credentials are in the private `.env`, and MySQL data lives under `%LOCALAPPDATA%\FolioLectureStudio\mysql\data`. For a separately managed server, configure the connection keys in [.env.example](.env.example) in your own `.env`, and provision a utf8mb4 schema with SELECT, INSERT, UPDATE, DELETE, CREATE and REFERENCES privileges. The optional legacy importer also needs ALTER.

## Project map

| Path | Responsibility |
| --- | --- |
| [studio/](studio/) | Browser UI, versioned HTTP API and the single inference worker |
| [core/](core/) | Audio processing, Whisper, Ollama, evidence checks, revisions and MySQL transactions |
| [export/](export/) | PDF rendering and operator-confirmed Telegram delivery |
| [ml_pipeline/](ml_pipeline/) | QLoRA training and evaluation, datasets, model packaging and benchmarks |
| [tools/](tools/) | Local MySQL setup and import from older SQLite libraries |
| [tests/](tests/) | Regression suite and disposable database fixtures |
| [ui/](ui/) | Streamlit interface, including its optional live transcription preview |
| [docs/](docs/) | Architecture and selected evaluation reports |
| `outputs/` | Local audio, extraction checkpoints, tokenizer assets, model exports and validation results |

For the current data flow and recovery behavior, see [Studio architecture](docs/system_architecture.md). The alternate interfaces are `.\venv\Scripts\python.exe -m streamlit run app.py` and the terminal recorder `.\venv\Scripts\python.exe run_pipeline.py 30`.

## Demonstrate the QLoRA work

1. Open the [evidence notebook](ml_pipeline/qlora_evidence.ipynb) for the project demonstration.
2. Use the [training notebook](ml_pipeline/qlora_finetune.ipynb) to inspect the saved fine-tuning run and its settings.
3. Use the [adapter comparison notebook](ml_pipeline/kaggle_adapter_evaluation.ipynb) and [deployment guide](ml_pipeline/DEPLOYMENT.md) to compare the same base with the adapter disabled and enabled. Generalization claims require independent lectures with reviewed references.

The [ASR evaluation](docs/ASR_REPAIR_20261104.md) and [transcript revision checks](docs/TRANSCRIPT_REVISIONS_20261117.md) document measured results and their limits. The repository includes the source IDs and hashes used to screen evaluation cases. Original lecture audio, training pairs, model weights, and full execution artifacts are kept locally. To rerun the training or evidence notebooks, supply the corresponding datasets and model artifacts at the paths used in the notebooks. The saved metrics are available to inspect directly on GitHub.

## Verify and operate

```powershell
.\venv\Scripts\python.exe -m pip check
.\venv\Scripts\python.exe -B -m unittest discover -s tests
```

Database tests create and drop uniquely named schemas using `MYSQL_TEST_USER` and `MYSQL_TEST_PASSWORD`. Local setup provisions this account. A managed test server needs equivalent privileges on `folio_test_<uuid>` schemas. The suite uses simulated audio and model responses where indicated. Run the [benchmark](ml_pipeline/run_benchmark.py) with independent inputs to measure model behavior.

Back up the MySQL schema and retained media in `outputs/studio_audio/` and `outputs/recordings/` together. For a one-time migration from an older installation, stop its writers and run `.\venv\Scripts\python.exe -m tools.import_legacy_library path\to\lecture_history.db`. The importer reads the source file, verifies the copied lecture and detail fields, and rolls back row changes on a conflict.
