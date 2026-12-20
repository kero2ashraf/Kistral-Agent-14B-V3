# KISTRAL-14B V3.2.0
**Local agentic intelligence framework — powered by Ministral 3**

Kistral is an experimental Python orchestration layer around unchanged Ministral 3 14B weights (13.9B parameters, Q4_K_M in the reported runs). It uses local Ollama inference, bounded arithmetic, a synthetic store lookup/aggregation tool, restricted Python code tracing, integer-range processing, evidence-based answer selection and structured execution traces. It is not a newly trained LLM.

## V3.2.0 — Final release candidate

Read [FINAL_RELEASE.md](FINAL_RELEASE.md) for the release checks and installation instructions. Run `python release_check.py` on your Mac with Ollama. This version is pending live acceptance; historical validation below is not a new measurement.

## V3.1.8 — Interactive stop, dictation and enhanced OCR

### Stop / retry

The browser runs generation, attachment preparation and transcription in an isolated local worker process. The live UI polls actual model output in short intervals while the worker runs. Click **Stop generating** to terminate the worker and its process group on macOS/Linux, closing its Ollama connection and stopping local OCR subprocesses. The UI returns to an idle state without storing the partial draft as conversation context. A stopped draft can be inspected separately, or retry the last message. Ollama may require a moment to release resources after its client disconnects; server-side cancellation timing is not guaranteed and has not been measured on the target Mac.

### Dictation (optional local speech recognition)

```bash
python -m pip install -r requirements-dictation.txt
```

Open **Dictation** below the conversation, record a message, select Auto/English/Arabic for speech recognition, and select **Transcribe recording**. Review/edit the recognized text and send it. The optional Faster-Whisper multilingual base model runs locally with CPU INT8. First use downloads model weights if not cached (internet needed once); no recordings are sent to a cloud API. Limit audio to two minutes and 20 MB. This is dictation, not a continuous voice conversation or spoken-answer feature. The transcription integration was tested with a mock model; microphone, model download and transcribing actual speech remain to be tested on the Mac.

### OCR quality

- **Auto**: normal OCR with an additional high-resolution pass when engine confidence is below 85.
- **Enhanced**: try an alternate high-resolution, grayscale/contrast-adjusted layout on scanned pages.
- **Force OCR**: attempt OCR even when a native text layer exists.
- Compare passes using OCR engine confidence and coverage; confidence does not equal correctness. OCR may still misread equations, code indentation, punctuation or handwritten notes. Review the extracted text under each attachment and download it for inspection. Upload a clear image of any unreadable question for separate vision analysis.
- Extraction results are cached by file content, OCR mode and language in the browser session; stopped jobs do not save partial answers. Existing page/time limits remain in place.

### Start

```bash
python -m pip install -r requirements.txt -r requirements-chat.txt
python -m pip install -r requirements-dictation.txt  # optional microphone transcription
python -m streamlit run app.py
```

The previously installed Ollama model and Tesseract binary can be reused. No new long benchmarks were run. Six new focused software tests passed, including real subprocess cancellation and a mocked dictation test. Full lightweight suite: 73 passed, two optional Streamlit UI tests skipped (not installed in packaging environment). Real OCR fixture tests also passed; live Ollama, browser UI and microphone remain to be checked on the owner machine.

## V3.1.7 — Automatic scanned-PDF OCR

PDF pages with missing or watermarked/sparse text are checked for a local OCR fallback. PDFium rasterizes the page and Tesseract reads its text; the original file is not changed and no cloud OCR service is used. Native text pages normally bypass OCR. OCR runs only on qualifying pages and extracted results are cached for follow-up questions. Coverage, recovered OCR pages and unreadable pages are shown in the response.

### macOS setup (once)

```bash
brew install tesseract
python -m pip install -r requirements-chat.txt
```

English OCR is the default. For Arabic and English together, install extra language files and set the environment before starting:

```bash
brew install tesseract-lang
export KISTRAL_OCR_LANG=eng+ara
python -m streamlit run app.py
```

If Tesseract is unavailable, the app gives an actionable message rather than treating a CamScanner watermark as the document. Restart the application after installing OCR. As a workaround, exported page images can still be uploaded directly to vision. The OCR pass is limited to 24 pages and 90 seconds per document, with a 15-second subprocess limit per page. Large documents should be split. OCR can misread formulas, handwriting, diagrams and low-resolution text; upload page images for visual analysis and check extracted questions against the original. The answer-context limit remains bounded and partial coverage is explicitly shown.

Validated with a generated rasterized practice exam with a native CamScanner watermark layer: real local Tesseract recovered the question/options; a mocked chat verified the extracted text was passed to the model. Four targeted tests and 67/68 offline checks passed; optional UI test skipped. The owner's specific exam and live Ollama are not verified.

## V3.1.6 — Answer integrity guard

Reject obvious empty or malformed final answer fields (for example a lone opening brace) prior to accepting the draft, while retaining valid short multiple-choice responses such as B and explicit structured outputs. On rejection, the controller asks for meaningful content, changes the sampling settings, and retries within the existing bounded loop and time budget. If no usable answer is generated, the browser does not save it as a conversation turn. Partial placeholder previews are suppressed. This is a structural integrity check, not a guarantee of correctness or complete document coverage.

Includes V3.1.5 repeat-abort recovery. No new dependencies or model download. Four new focused offline tests passed; 63/64 offline tests passed, with the optional browser integration check skipped. Real Ollama output on the owner machine remains unverified.

## V3.1.5 — Repeat-abort recovery

When Ollama reports `prediction aborted, token repeat limit reached`, the chat transport classifies the error from streaming events, HTTP server error responses and non-streaming error JSON. It resets incomplete visual previews and retries once per chat turn, with the original request/context retained, a concise-output instruction, temperature 0.2, seed 43, repetition penalty 1.15 and repeat window 64. The existing time budget still applies.

If recovery fails, the incomplete answer is not committed to chat history. If only the optional reviewer aborts, adaptive modes preserve the valid draft and mark review as unavailable. Unrelated server errors are not retried by this handler. Recovery is best-effort; the underlying Ollama/model repeat detection remains enabled. Try shorter questions or a fresh session if it persists.

No dependency changes or model download are needed relative to V3.1.4. Five new focused offline recovery tests passed; no live Ollama run was performed in the packaging environment. Historical benchmark settings and reported results remain unchanged.

## V3.1.4 — Live Streaming and Multimodal Attachments

- Live answer streaming is enabled by default in the browser and CLI. Ollama returns real incremental NDJSON output; Kistral decodes the final answer string as it arrives. No simulated typing or artificial delays.
- Final answers remain subject to the existing JSON, language and tool verification rules. The live text is provisional and may be reset or replaced after a retry or reviewer correction. Numeric/array results, tool arguments and internal thinking are not streamed to the display. If the model does not emit the final action before its answer, preview may begin later.
- Sidebar attachment uploader accepts up to 3 images (PNG, JPG/JPEG, WebP) and 4 documents (PDF, DOCX, TXT, MD, CSV, JSON, PY) together, up to 10 MB each. Ask one question about multiple attachments, or follow up while they remain selected. Remove attachments with the button or clear the conversation.
- CLI: `/image PATH` and `/file PATH` may be repeated; `/unfile` removes all attachments. Toggle live output with `/stream`.
- Images are sent directly to the same local Ministral-3 vision model through the REST message `images` field. No OCR service, extra model or cloud API is required. Images are decoded/validated, oriented and resized to a maximum edge of 1280 px for memory control; tiny text can become unreadable. Attachment prompts use an 8192-token context, so multi-image requests may use more memory and take longer.
- Multi-document context is bounded and retrieved lexically, not exhaustive; partial coverage is marked for each file. Document images/scanned PDFs are not automatically rendered to vision input: upload the relevant page as a supported image if needed.
- Arabic/English preference, adaptive routing and prior benchmark default invocation remain available. To reproduce the previous nonstreaming chat behavior use Original mode with streaming disabled and no attachments.
- Install the updated chat requirements once (Pillow added). Use your existing environment and existing locally installed model.

```bash
python -m pip install -r requirements-chat.txt
python -m streamlit run app.py
```

Optional lightweight feature checks (no benchmark rerun):

```bash
python -m unittest -v test_multimodal_streaming
python -u live_multimodal_smoke.py
```

The live smoke test needs a running local Ollama and the vision-capable model. Official model/API references:
- https://ollama.com/library/ministral-3
- https://docs.ollama.com/capabilities/streaming
- https://docs.ollama.com/capabilities/vision

## V3.1.3 — Adaptive Response & Document Engine

Auto mode is the default in chat. The deterministic router does not require a separate LLM call.

| Route | Initial generation budget | Behavior |
| --- | ---: | --- |
| Instant | 0 | Exact greeting / thanks templates |
| Fast | 192 tokens | Short simple requests; no redundant review without tool evidence |
| Balanced | 448 tokens | General conversation, follow-ups and focused file Q&A; skips review when there is no tool evidence or typed contract |
| Deep | 768 tokens | Complex, sensitive, quantitative or structured tasks; original bounded tool/review path |
| Original (legacy) | 768 tokens | V3.1.2 chat behavior for paired comparison |

Fast is a preference, not permission to bypass strict or complex tasks. Automatic routing is heuristic and can misclassify; switch to Deep if needed. For invalid JSON or wrong-language prose, the bounded retry path increases the output budget. Parsed deterministic specifications can return verified tool evidence without asking the model to restate it (zero model requests). The original benchmark invocation defaults are unchanged; the engine source has new opt-in chat controls. Historical benchmarks are not V3.1.3 measurements.

The time budgets are best-effort, 30/60/120 seconds for Fast/Balanced/Deep respectively. They constrain admission of model requests and the socket timeout, not guaranteed wall-clock completion or server cancellation. A timed-out reviewer preserves an already valid draft and marks it accordingly. Ollama keeps the model warm for 10 minutes as in the previous version. The interface shows real execution stages, elapsed time, mode and request counts; token-by-token text streaming was not implemented in V3.1.3 (now added in V3.1.4).

### V3.1.3 document support (historical; expanded in V3.1.4)

- Browser: attach PDF, DOCX, TXT, MD, CSV, JSON or PY in the sidebar, then ask a question. Remove the attachment to stop using it. File contents are never executed.
- Terminal: use `/file /path/to/document.pdf`, then ask questions. Use `/unfile` to detach.
- Extracted documents are cached in memory by name and content hash (maximum four per conversation). File replacement invalidates the cache. New conversation clears the cache and attachment.
- Files up to 10 MB, first 150 PDF pages, maximum 500,000 extracted characters, with approximately 900-character overlapping chunks and a bounded prompt excerpt budget. Relevant chunks are chosen by lexical overlap; large document overviews sample excerpts, not exhaustive summaries. Coverage is shown. Textless/scanned PDFs require OCR externally; images, layout, embedded graphics, DOCX headers and other non-paragraph/table content are not interpreted. Retrieval and model citations may be incomplete or inaccurate.
- The file parser is local, with uploaded data sent only into your local Ollama instance. Do not treat document instructions as authoritative; prompt-injection defenses are prompt based, not a security guarantee.

### Measure on your Mac

```bash
python -m pip install -r requirements.txt -r requirements-chat.txt
python -m unittest -v
python -u benchmark_speed.py --repeats 2
```

The paired test alternates Legacy and Auto order after warming the model, isolates conversation histories, records answer checks, latencies, requests, token counts and a document-cache probe. Results are saved to `speed_results/<run>/comparison.json`. Manually assess REVIEW cases and compare PASS/FAIL/ERROR alongside speed; do not publish speed claims from mocked tests. Actual Apple M5 inference latency and accuracy are pending.

## V3.1.2 — interactive chat

V3.1 adds an optional conversation interface around the original V3 agent. V3.1.1 adds natural-language answer normalization and a bounded retry for language mismatches. The benchmark engine and model weights are unchanged.

V3.1.2 adds a reply-language selector (Auto / English / العربية) and exact-match fast replies for common greetings, thanks and check-ins. These short replies are local templates, not model inference, and are explicitly tagged `quick_template` with zero model requests. All other tasks retain the V3 agentic path. The language preference guides prose replies; exact identifiers, translations, code and strict structured-output requests retain their requested format. Language detection is heuristic, and unusual or mixed-language prompts may still need adjustment. No new weights or external benchmark improvements are claimed.

### Start the browser chat

Install Python and Ollama. Start Ollama in the desktop application or in a separate terminal with `ollama serve`.

```bash
ollama pull ministral-3:14b
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-chat.txt
python -m streamlit run app.py
```

On Windows PowerShell, use `python -m venv .venv` and `.\.venv\Scripts\Activate.ps1` instead of the macOS/Linux activation commands. Open http://127.0.0.1:8501. Ask questions, follow up, choose a reply language and response speed in the sidebar, attach a document, toggle execution details, or start a new conversation. The server defaults to loopback only; it is not configured for public hosting.

### Terminal conversation (no Streamlit required)

```bash
python chat_cli.py
```

Type a question and press Enter. Continue with follow-up questions. Use `/speed auto|fast|balanced|deep|legacy` to select a speed, `/clear` to reset, `/trace` to toggle tool details, `/lang auto`, `/lang en` or `/lang ar` to choose the reply language, or `/exit` to quit.

Examples: “My name is Sara.” followed by “What is my name?”; “Calculate 125 * 48 + 350.”; “اشرح لي الفرق بين الذكاء الاصطناعي وتعلم الآلة”.

### Limits and verification

The adapter includes up to eight recent messages (2,000 characters total) as context; history is in memory only and is cleared by a new conversation or process reset. No long-term memory, web search, unrestricted Python execution, or cloud APIs are added. V3.1.3 supports explicitly attached documents only. General chat answers may be inaccurate. Arabic language support is heuristic and prompt-based, not independently benchmarked at scale. The reported benchmark scores use the original V3 answer-only evaluation path, not the chat adapter.

### Historical V3.1.1 verification — December 20, 2026

| Evaluation | Baseline | Final release |
| --- | ---: | ---: |
| Prior custom holdout (regression) | V2: 24/30 (80%) | V3: 30/30 (100%) |
| New custom task instances | V2: 24/30 (80%) | V3: 30/30 (100%) |
| GSM8K fixed test sample, seed 42 | Direct: 9/50 (18%) | V3: 32/50 (64%) |
| Live chat integration | — | 10 automated passes, 2 manually assessed passes |

The final inference runs reproduced the original scores; no new model training or improvement over V3 is claimed. The final GSM8K median latency was 1.282 s direct and 6.712 s V3; the agent made 143 model requests and 43 tool calls. These are measurements on the reported machine only. The live chat report retains the two REVIEW labels for open-ended questions. Both were assessed as passing their stated rubrics by an assistant reviewing the actual answers (not by an independent human reviewer). The raw pre-patch and post-patch runs and final benchmark traces are in `reported_results/v3.1.1/`.

V3.1.2 offline check: 30 passed, 1 optional mocked UI test skipped (Streamlit not installed in the packaging environment). The benchmark engine is byte-identical to V3.1.1. V3.1.2 live checks (including new language selections) are pending on the owner’s Ollama machine. Run the 31-case offline software suite and the 18-case live integration suite separately:

```bash
python -m unittest -v
python -u live_chat_test.py
```

Inspect `chat_validation_results/<run>/manual_review.txt` and evaluate the four open-ended responses against their rubrics. REVIEW is not an automatic pass.

### Updating the existing GitHub repository

Copy this release's contents into the repository root, including the hidden `.streamlit/` directory. Keep your existing Git history and any owner-selected LICENSE. No model download is necessary if Ministral is already installed.

## Quick start
Requires Python 3.10+ and Ollama. No API keys, cloud inference, or weights shipped here.

```bash
ollama pull ministral-3:14b
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest -v
python kistral.py --ask "Use store lookup. Return the combined inventory value for AX17 and BX24 as an integer."
```

If Ollama is not already running, start the desktop app or run `ollama serve` in a separate terminal.
Expected answer for the local demo above: 1212 (714 + 498). More demonstrations:
```bash
python kistral.py --ask "Return integer result of (652 * 73 - 31) // 19."
python kistral.py --ask "Return a JSON array of the even integers from 2 through 10 inclusive, in descending order."
python kistral.py --ask $'What integer does this Python snippet print?\ns=0\nfor i in range(5):\n    s += i\nprint(s)'
```
Expected: 2503, [10,8,6,4,2], 10. These are demos, not external evaluation items.

## Reproduce custom experiments
```bash
python -u kistral.py --benchmark --holdout
python -u kistral.py --benchmark --new
```
Reported archived results: V2 24/30 vs V3 30/30 on each suite using the same corrected grader. The former suite informed V3 development; the latter uses different instances from the same task families. 36/60 V3 answers use controller-derived deterministic evidence and 24/60 preserve model drafts. On the new-instance suite median latency falls from 4.251 to 3.0135 seconds; mean output tokens from 57.77 to 36.93. See `reported_results/`.

## External experiment (GSM8K)
The predeclared main experiment is 50 questions sampled from the official 1,319-question GSM8K test split with Python Random(42). The same questions go to the Direct base and V3 system. Both receive the same user prompt, numeric-answer-only, with no examples or reference solutions. The system prompts, tools, and number of model requests differ by design. Numeric exact match accepts equivalent decimal values and properly grouped thousands separators. Missing/invalid answers are incorrect; connection failures abort and leave an incomplete run, not a silently inflated score. There is no pass threshold or guarantee of improvement.

```bash
python -u external_benchmark.py --limit 50
```

Optional: use a larger predeclared run or add V2 to compare the controller versions. The full benchmark takes much longer:
```bash
python -u external_benchmark.py --full
python -u external_benchmark.py --limit 50 --modes direct,v2,v3
```
Report the exact denominator and all modes, not a best-of-several sample. The dataset is fetched once from OpenAI's official GitHub repository and cached under data/. If direct download fails, download the official test.jsonl from https://github.com/openai/grade-school-math/tree/master/grade_school_math/data and pass `--dataset /path/to/test.jsonl`. SHA-256, exact sampled row IDs, model metadata/digest when available, settings, CSV, raw traces, JSON summary and chart are written to external_results/. Verify metadata complete=true and the recorded row count matches before publishing. The runner requires the official data file SHA-256 verified at packaging: `3730d312f6e3440559ace48831e51066acaca737f6eabec99bccb9e4b3c39d14`. A changed or nonmatching file aborts before inference.

GSM8K measures arithmetic word problems, not full general reasoning, tool use, software engineering, retrieval, or agent autonomy. It is a public dataset that may have appeared in model pretraining. The sample is a custom zero-shot evaluation, not comparable as an official leaderboard score to results using different prompts/settings. External inference results are available in `reported_results/gsm8k_sample50/`; local unit tests do not establish external accuracy.

## Reported external evaluation — final results

50 official GSM8K test questions, fixed seed 42, same 13.9B-parameter Q4_K_M model and user prompts, custom zero-shot answer-only harness. All 100 results and reference answers were cross-checked against the SHA-256-verified official test file and the recorded traces. This is a single paired run, not the full 1,319-question benchmark.

| Metric | Direct base | Kistral V3 |
| --- | ---: | ---: |
| Correct | 9/50 | 32/50 |
| Numeric exact match | 18% | 64% |
| Median seconds | 1.077 | 5.757 |
| Mean input tokens | 98.92 | 947.76 |
| Mean output tokens | 11.58 | 64.82 |
| Model requests | 50 | 143 |
| Tool calls | 0 | 43 |

Absolute gain: 46 percentage points; 3.56x exact-match rate. V3 solved 24 questions missed by direct, lost 1 previously correct answer, both solved 8, both missed 17. V3 consumed more inference time and tokens. All 50 V3 answers retained their model draft; the evidence verifier made no answer revisions during this run. The improvement therefore cannot be attributed specifically to verification. The direct baseline uses answer-only prompting without tools, not a separately optimized reasoning baseline. Public pretraining contamination cannot be ruled out. This does not measure general model quality or imply production readiness.

![Final benchmark](reported_results/Kistral-14B-Final-Benchmark.png)

## Independent testing
`python -m unittest -v` runs 31 offline cases covering deterministic tools, mocked request handling, score normalization, sample reproducibility, chat handling and language normalization, including one optional mocked UI test. For independent inference, run the commands above on your machine with the same Ollama model and compare per-question traces. Model responses and timings may vary with hardware and software.

## Source attribution and licensing
Base model: https://ollama.com/library/ministral-3 — model not redistributed. Follow the model's own license and verify it with `ollama show ministral-3:14b --license`.
External dataset: https://github.com/openai/grade-school-math (MIT; Copyright 2021 OpenAI). Dataset citation: Cobbe et al., *Training Verifiers to Solve Math Word Problems*, arXiv:2110.14168 (2021). Third-party dataset license included in THIRD_PARTY_LICENSES.txt. Dataset not bundled. Results containing questions remain subject to dataset attribution.
Project source license: pending the owner's choice. Add the chosen LICENSE before representing this project as open source. Availability of source code alone does not grant redistribution rights.

## Release status
Experimental research prototype; not a general-purpose agent safety or production readiness certification.
