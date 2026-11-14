# Local model comparison — 1 November 2026

## Decision

Use **`gemma4:e2b-it-q4_K_M` with thinking disabled** as the stable base for this laptop project. It is installed and configured as the application default. In the revised-prompt comparison it made fewer serious errors than Qwen4, with almost identical detail coverage and about half the warm short-request latency. This is the best fit among the seven candidates tested here, not a guarantee that every lecture summary is correct.

Ollama was updated to 0.40.13 for the newer model packages. The app now uses the tested source-grounding prompt, explicitly disables thinking, saves the generation profile and prompt revision, and gives chunk extraction a separate 1,000-token budget while limiting the final summary to 600 tokens. All **53 automated tests passed** after these changes. Existing models and the custom adapter were retained.

Restart the running Streamlit process to load the new configuration. From the project folder, run `.\venv\Scripts\python.exe -m streamlit run app.py`. The sidebar default is Gemma4 E2B, marked recommended. No new download or Kaggle run is needed for inference.

## What was actually measured

Target: Intel Core i5-12500H, 12 cores / 16 logical processors, 15.63 GiB physical RAM, Intel integrated graphics, CPU inference. This is a laptop deployment comparison, not a Kaggle GPU benchmark.

Seven distinct model candidates were run locally. The old `lecture-summarizer-custom` alias shares Gemma 3 weights and was not counted as another trained model. The real custom candidate is `lecture-gemma2-qlora:latest`, the merged Gemma 2 adapter.

The common screen has six cases. The original-prompt expanded comparison has twenty: one previously inspected recording transcript and nineteen assistant-authored diagnostic cases. Cases cover task ownership, corrected deadlines, unknown names, Hinglish, hypothetical assignments, numerical units, exceptions, privacy limitations, and quoted instructions. These are not twenty independent classroom lectures or a standardized benchmark.

Manual review scores fidelity from 0–2 and coverage from 0–3. A fidelity zero means a material invention, contradiction, or false rejection; a one means a smaller unsupported addition; a two means source-supported claims. Coverage checks the saved per-case rubric. These are assistant judgments, not blinded human ratings or real-world accuracy percentages.

All original runs used the same prompt, temperature 0, seed 42, 4,096-token context, and 600-token output limit. Thinking was disabled where supported. Model-native settings not explicitly overridden remain in effect and are saved in each model's metadata. Every request, output, input hash, model registry digest, runtime version, error, and token timing is retained under `outputs/model_selection_20261101/`.

## Common six-case screen

| Model | Fidelity /12 | Coverage /18 | Serious-error cases /6 | Warm median request |
|---|---:|---:|---:|---:|
| Custom Gemma 2 QLoRA | 6 | 11 | 2 | 19.6 s |
| Gemma 3 4B | 8 | 16 | 1 | 25.9 s |
| Llama 3.2 3B | 5 | 12 | 3 | 23.7 s |
| Phi-4 Mini | 5 | 11 | 2 | 24.8 s |
| Qwen3.5 4B Q4_K_M | 10 | 17 | 1 | 31.1 s |
| Gemma4 E2B IT Q4_K_M | 9 | 16 | 1 | 13.2 s |
| Qwen3.5 9B Q4_K_M | 10 | 17 | 1 | 45.9 s |

Warm medians exclude the first request, which includes loading and the longer recording transcript. These short-input timings are not full-lecture completion estimates. The four installed candidates were initially screened on Ollama 0.20.3; the new models used 0.40.13. Consequently, cross-version speed differences are not solely attributable to model weights. The newer finalists ran on the same runtime.

Qwen9 did not improve this screen over Qwen4, while its measured inference-process RSS reached about 6.6 GiB and available system RAM fell to roughly 250 MB. It was not advanced to the fourteen expanded cases. This is an operational decision supported by a small screen, not proof that 9B is universally worse.

## Original-prompt twenty-case comparison

| Model | Fidelity /40 | Coverage /60 | Serious-error cases /20 |
|---|---:|---:|---:|
| Gemma 3 4B | 28 | 55 | 2 |
| Qwen3.5 4B | 33 | 55 | 2 |
| Gemma4 E2B | 32 | 51 | 1 |

Concrete failures matter more than the totals:

- Every model misinterpreted the unclear technology explanation in the real recording. The custom model invented a definition of Qlara; larger/newer models also attached unsupported identities or definitions.
- Qwen4 falsely rejected a valid requirements discussion containing a hypothetical assignment as non-lecture content.
- Gemma3's tuple glossary contradicted the exception that a tuple can contain a mutable list.
- Llama reversed an algorithm tradeoff and described deferred topics as already taught.
- Phi claimed that a prototype accepted audio despite an explicit statement that audio support was future work.
- Gemma4 was fast, but omitted some stated limitations and occasionally added glossary definitions absent from the source.

Detailed judgments, including the smaller errors and omissions, are in `screen_reviews.json` and `final_reviews.json`.

## Revised-prompt finalist comparison

Both compact finalists received the same revised source-grounding prompt on all twenty cases. This prompt development used previously reviewed cases; it is not an independent estimate of accuracy.

| Model | Fidelity /40 | Coverage /60 | Fully source-supported outputs /20 | Serious-error cases /20 | Warm median | Peak inference RSS |
|---|---:|---:|---:|---:|---:|---:|
| Gemma4 E2B | 38 | 54 | 19 | 1 | 17.2 s | 4.98 GiB |
| Qwen3.5 4B | 31 | 55 | 14 | 3 | 33.6 s | 4.16 GiB |

The Gemma4 recording request, including loading and its longer input, took 38.5 seconds. These are interactive laptop measurements, not isolated repeated performance trials. All forty revised-prompt responses completed without API errors or token-limit truncation.

The revised prompt removed most unsupported glossary expansions from Gemma4. Its remaining major failure was the unclear real recording. It still omitted some limitations or deadline-absence statements, and three cases omitted the requested takeaway heading despite finishing normally. Qwen's rewrite fixed the hypothetical-assignment rejection but introduced a false rejection of a caching discussion and a wrong claim about Whisper. The rewrite is therefore selected specifically with Gemma4, not claimed to improve every model.

The selected profile is `gemma4:e2b-it-q4_K_M`, thinking off, temperature 0, seed 42, context 4096, final output 600, MAP output 1000. `selected_model.json` records the exact installed digest and prompt hash. The profile is used by the application and saved in new lecture metadata with the prompt revision. Existing history is not rewritten.

## Reasoning-mode probe

Reasoning is not a free quality upgrade. With a larger 2,000-token output budget, Gemma4 completed three difficult cases in 87.7, 47.3, and 58.4 seconds. It still misidentified Qlara and omitted Sam's task in the code case. Qwen4's first recording request exceeded the 300-second request timeout; its probe was stopped during the next request. There is no completed three-case Qwen thinking comparison and no score for its interrupted request.

The application now explicitly controls `think` for the tested newer families instead of inheriting the model default. Ollama documents that defaults may enable thinking: [thinking API controls](https://docs.ollama.com/capabilities/thinking).

## Actual application acceptance checks

Four fresh short inputs and one synthetic 1,111-word lecture were run through `summarize_transcript`, including real chunking, MAP calls, REDUCE, and output formatting. This is separate from the direct-summary diagnostics above. Exact prompts and per-call metadata are saved in the application-acceptance JSON files.

The short inputs checked an unfamiliar proposed tool, attendance counts versus fractions, a corrected task owner/deadline, and a non-lecture microphone check. Both models correctly rejected the microphone check and preserved the corrected owner. Qwen added an unsupported implementation explanation and unprovided percentage/glossary details. Gemma preserved the central facts but slightly broadened one statement about which implementation task had not been assigned. These are not perfect outputs.

The long lecture deliberately places a provisional Friday deadline early and its replacement, Monday at 10 AM, in the second chunk. Qwen's MAP step retained the correction, but its final summary omitted the deadline and invented a screenshot requirement. That run took 191.4 seconds with the original 600-token MAP limit; no Qwen call reached that limit.

Gemma's first long run hit the 600-token limit during its first MAP. The app rejected the incomplete extraction instead of displaying a partial summary. This exposed a pipeline configuration problem that short tests could not reveal. The fixed profile uses 1,000 tokens for MAP and 600 for REDUCE. A real rerun completed in **141.4 seconds**, with 705 and 221 MAP tokens and 599 final tokens, all with a normal stop reason.

The rerun retained Leela as implementer, Farhan as reviewer, Monday at 10 AM replacing Friday noon, the 100/50 initial balances, 80/70 successful transfer, and 100/50 restored balances after rollback. It described expected test outcomes without claiming measured success. Its layout exceeded the requested seven bullets and placed additional sections after the takeaway; factual coverage passed the central checks, but strict formatting compliance did not. The two timings use different MAP ceilings and loading histories, so they are operational observations, not a controlled speedup claim.

The regression test checks that multi-chunk requests use extraction budgets of 1,000 and a final budget of 600, with thinking disabled throughout. The final test log is `outputs/validation/model_selection_final_tests.log`.

## Newness and laptop suitability

Qwen3.5's small 0.8B/2B/4B/9B models were released on 2 March 2026; the official repository now also documents later Qwen3.6 and Qwen3.8 releases. [Official Qwen release history](https://github.com/QwenLM/Qwen3.8#news).

Gemma4 was released on 2 April 2026. [Google announcement](https://cloud.google.com/blog/products/ai-machine-learning/gemma-4-available-on-google-cloud).

The exact tested local packages are [Qwen3.5 4B, 3.3 GB](https://ollama.com/library/qwen3.5:4b-q4_K_M), [Gemma4 E2B IT, 4.6 GB](https://ollama.com/library/gemma4:e2b-it-q4_K_M), and [Qwen3.5 9B, 6.6 GB](https://ollama.com/library/qwen3.5:9b-q4_K_M). Download size is not runtime RAM use.

Newer [Qwen3.8's standard local package is 18 GB](https://ollama.com/library/qwen3.8); [Qwen3.6 packages start around 18 GB](https://ollama.com/library/qwen3.6). Those normal packages are unsuitable as the default for this 16 GB laptop alongside Windows, ASR, and the application. Extreme quantizations or remote GPU inference would be different experiments. Kaggle can help train/evaluate a model; it does not make its weights fit into this laptop for offline use.

## Limits and reproducibility

Memory samples are one-second snapshots of summed Ollama/llama-server RSS, not precise unique model memory. Shared pages may be counted twice, and other applications affect available RAM. The first post-update sampler missed the new `llama-server.exe` worker; those RSS figures are excluded from memory conclusions. Corrected sampler version 2 and Ollama's own allocation report are retained.

The rewritten prompt is a diagnostic iteration on cases already reviewed, not a held-out evaluation. Separate fresh application checks and a synthetic 1,111-word, two-chunk lecture exercise the real map/reduce path. Neither demonstrates reliability on an hour-long classroom recording. The pipeline still needs token-budget hierarchy validation for very long lectures.

No microphone/ASR accuracy claim follows from these text tests. The original recording audio is unavailable, so its recognition errors cannot be checked against audio. The transcript itself also mixes an unclear name with a teacher/student explanation. A model must not silently guess what the speaker meant. Correct terminology needs confirmation from the speaker or approved course material.

All lecture inference stayed on localhost. Downloads contacted model distribution services. Existing models, adapter files, and saved lecture history were retained.

## Evidence files and rerunning

- `outputs/model_selection_20261101/comparison_metrics.json`: aggregated manual judgments and measured latency/memory.
- `screen_reviews.json`, `final_reviews.json`, `grounded_v2_reviews.json`, `application_reviews.json`: every individual judgment and known failure.
- `sample_outputs.md`: readable, unedited examples, including the failed real recording.
- `selected_model.json`: installed model digest, profile, prompt revision and hash.
- `*_screen.json`, `*_final.json`, `*_grounded_v2_probe.json`, `*application_acceptance.json`: raw requests, outputs, and execution evidence.
- `outputs/backups/model_selection_20261101/`: pre-change configuration/prompt backups.

The selected digest is `b37049369adfe3d2b653af0ab301a062ca5cbe96ace6aa0d3f2559ee9b563fc2`. E2B is the model's official name; the installed metadata reports 4.6B total parameters, not a claim that the entire package contains only two billion weights. The package occupies about 4.6 GB on disk; runtime RSS was about 5 GiB in the diagnostic run.

The selection runner is resumable. To run the current prompt again, choose a new run label rather than reusing completed results:

```powershell
.\venv\Scripts\python.exe -B -m ml_pipeline.local_model_selection --stage probe --run-label new_run --models gemma4:e2b-it-q4_K_M
.\venv\Scripts\python.exe -B -m ml_pipeline.model_acceptance --model gemma4:e2b-it-q4_K_M --run-label new_run
```

Original-prompt results cannot be recreated by rerunning the current prompt: use the exact saved payloads or the backed-up prompt. These data are for development and verification; do not present the 20-case scores as standardized benchmark accuracy.
