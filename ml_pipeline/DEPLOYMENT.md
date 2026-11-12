**Deploy the actual Gemma 2 lecture adapter**

The saved adapter was trained on `google/gemma-2-2b-it`. The old Ollama custom registration uses Gemma 3 weights without that adapter. The corrected Modelfiles require full merged Gemma 2 weights; they deliberately no longer combine the adapter with Gemma 3.

1. In Kaggle, create a notebook, enable a GPU accelerator and internet for setup, and import `kaggle_adapter_evaluation.ipynb`.
2. Upload `outputs/kaggle/lecture_adapter_bundle.zip` as a private Dataset and attach it to the notebook. The bundle contains adapter weights/configuration, source-level training hashes, the smoke case, prompt, and metric implementation.
3. Accept access to the Gemma 2 model through Hugging Face and add the account token as a Kaggle Secret named `HF_TOKEN`. Never paste a token into a notebook cell or commit it.
4. Leave `EVALUATION_FILE = None` for the initial smoke run. For a quality experiment, provide independent cases with `id`, `source_id`, `text`, and reviewed `reference`. Existing training lectures are not held-out cases.
5. Run all cells. The notebook uses one GPU, resolves the base revision, checks adapter compatibility, runs the base with the adapter disabled and enabled, and saves complete predictions. It optionally reloads FP16 base weights and merges the adapter for export.
6. Download `evaluation_results.json`, `merged_preview.txt`, and `custom-gemma-merged.zip` from `/kaggle/working/lecture_adapter/`.
7. Extract the merged archive into this project's `ml_pipeline` directory so that `ml_pipeline/custom-gemma-merged/config.json` exists.
8. Start Ollama, then run from the project root:

```powershell
ollama create lecture-gemma2-qlora -f ml_pipeline/Modelfile --quantize q4_K_M
ollama show lecture-gemma2-qlora --modelfile
.\venv\Scripts\python.exe -m ml_pipeline.run_benchmark --dataset ml_pipeline/evaluation_cases.example.jsonl --models lecture-gemma2-qlora --output outputs/merged_local_smoke.json
```

The installed CLI supports `--quantize` and also lists `--experimental` for experimental Safetensors creation. If import explicitly requires that flag, use it and retain the creation log. If the model architecture is rejected, stop and use a verified Gemma 2 GGUF conversion workflow; do not substitute Gemma 3 or claim the adapter deployed.

Compare the local prediction with the notebook's exported-model preview. Exact wording need not match after quantization, but inspect factuality, formatting, and completeness. Record the exported weights' hashes, the Ollama model digest, and the quantization before a quality benchmark. Set `OLLAMA_MODEL=lecture-gemma2-qlora` in the local `.env` only after successful validation.

This notebook is an evaluation/export handoff, not a new training run. The user returned a completed Tesla T4 smoke run and merged export on 31 October 2026. The original training export did not pin a base revision; the new manifest records that limitation and the revision actually resolved for this evaluation.

**Local deployment verified, 31 October 2026.** All three requested downloads are present under `outputs/kaggle/custom-gemma/`. The complete ZIP passed CRC checks and was extracted to `ml_pipeline/custom-gemma-merged/`. All indexed weight shards are present. Ollama imported the merged adapter as `lecture-gemma2-qlora:latest` (Gemma 2, 2.6B, Q4_K_M). The app offers it as an optional candidate; Gemma 3 remains the default pending quality evaluation.

Two importer compatibility fixes were required. Ollama 0.20.3 rejected string-valued `additional_special_tokens`; the extracted tokenizer JSON files now use the corresponding token objects from `added_tokens_decoder`. Original files are retained in `outputs/validation/original_tokenizer_metadata/`, and the notebook export cell applies the same normalization for future exports. The ZIP and weights are unchanged. The importer also selected a raw prompt template, so both Modelfiles now explicitly use [Ollama's Gemma 2 turn format](https://ollama.com/library/gemma2/blobs/109037bec39c) and turn stop sequences. An idle server restart released conversion memory before inference.

The corrected local smoke run completed in 25.281 seconds. Its claims were supported by the synthetic input, but it omitted the optimizer/table-scan condition and the requested terms section. The Kaggle merged preview also distorted the optimizer condition and added examples absent from the source. These are smoke diagnostics, not evidence of improvement. Next, compare base, adapter, and deployed model on unseen real lectures with human checks for factuality, coverage, format, and latency.

Evidence: `outputs/validation/gemma2_local_smoke_template_fixed.json` contains the successful generation, model digest, prompt, options, and timings. `gemma2_export_hashes.json` records exported-file SHA-256 hashes; `gemma2_ollama_show.json` records runtime configuration. The initial failed smoke is retained separately as `gemma2_local_smoke.json`.

References: [PEFT model API](https://huggingface.co/docs/peft/v0.17.0/en/package_reference/peft_model), [Gemma 2 implementation](https://huggingface.co/docs/transformers/v4.57.1/en/model_doc/gemma2), [Ollama model import](https://docs.ollama.com/import).

**If the large ZIP will not download.** Keep the existing Kaggle output. Copy the contents of `ml_pipeline/kaggle_split_download_cell.py` into a new Kaggle cell and run only that cell. It creates numbered 256 MiB parts and `manifest.json` under `/kaggle/working/model_download_parts`, preserving the original archive. Download every part and the manifest into one local folder. Do not unzip individual parts. A rerun should use a new destination directory rather than overwrite an earlier transfer.

Reassemble from the project root (replace the input folder):

```powershell
.\venv\Scripts\python.exe -m ml_pipeline.transfer_archive join "C:\path\to\downloaded-parts" "ml_pipeline\custom-gemma-merged.zip"
```

The command checks every part and the entire archive against SHA-256 hashes before publishing the output. A missing or damaged part produces an error naming that part. Only after successful verification should the archive be extracted and imported.
