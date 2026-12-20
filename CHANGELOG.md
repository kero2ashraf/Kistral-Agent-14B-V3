# V3.2.0 (release candidate)

- Deep detail routing, longer output budget, length-stop recovery, no unsupported review without evidence.
- Bounded string slicing and exact code-output verification.
- Unified offline/live release acceptance runner.

## V3.1.8 — Stop generation, dictation and OCR quality

- Background worker with live progress and process-group stop; stopped output is not saved to dialogue.
- Optional local microphone dictation via Faster-Whisper base, editable before send.
- Auto confidence-based OCR retry, enhanced and forced modes, source text preview/download, OCR confidence and retry last message.
- Six new targeted offline checks passed; 73 passed and two optional UI tests skipped. Actual live Ollama/browser and microphone checks remain pending.

## V3.1.7 — Local scanned-PDF OCR

- Detect sparse or watermark-only PDF text and rasterize qualifying pages with PDFium.
- Run bounded local Tesseract OCR, cache recovered text, and expose OCR/page coverage.
- Return actionable errors when OCR is missing or no useful text is recoverable.
- Native text extraction, streaming, vision attachment, answer guard and repeat recovery preserved.
- Four focused tests passed including real OCR on a synthetic rasterized exam with watermark layer; 67 offline tests passed, one optional UI test skipped.

## V3.1.6 — Answer integrity guard

- Reject empty, placeholder and obvious malformed final answers before final validation.
- Retry with clearer guidance and adjusted sampling, without saving failed conversation turns.
- Preserve valid short MCQ choices and structured responses.
- Retain V3.1.5 repeat-abort recovery.
- Four focused tests passed; offline suite 63 passed, one optional Streamlit test skipped; real local inference pending.

## V3.1.5 — Repeat-abort recovery

- Classify repeat-limit errors in streaming and HTTP responses.
- Clear partial draft and retry once, with controlled sampling changes and the same time budget.
- Preserve a completed draft if optional review fails due to repetition; never save aborted primary output.
- Five focused recovery checks passed; 59 offline tests passed and one optional Streamlit test skipped. Live Ollama recovery remains unverified.

## V3.1.4 — Live Streaming and Multimodal Attachments

- Stream real Ollama NDJSON final-answer previews; retain final JSON validation and tool/review controls.
- Add multi-image vision requests to the same Ministral model plus multi-document upload, caching and per-file coverage.
- Browser and CLI support attachment management and live-stream controls.
- Nine targeted new offline feature checks passed; full lightweight software regression: 54 passed, 1 optional Streamlit test skipped. Live vision and UI validation remain pending on the owner machine.

## V3.1.3 — Adaptive Response and Document Engine

- Introduce deterministic adaptive routing and adjustable generation budgets.
- Skip unnecessary review for untyped prose without tool results; preserve agentic verification for typed, complex, and tool-evidence tasks.
- Return deterministic executable specifications directly when available.
- Add chat-only time budgeting, retries, request telemetry and live stage updates.
- Add local attachment extraction, bounded lexical retrieval and per-session content cache.
- Add speed controls in browser/CLI and paired live timing harness.
- Offline suite: 45 passed, one optional Streamlit test skipped. Actual live Ollama and M5 measurements pending. Historical reports retained unchanged.

# V3.1.2 — Reply language and quick chat

- Auto / English / Arabic reply-language selector in Streamlit and /lang commands in the terminal.
- Exact short greetings, thanks and check-ins can use local templates without model or tool requests. Other requests use the unchanged agentic engine.
- Prose language guidance and bounded retry checks preserve typed outputs, translations, code and exact identifiers.
- Eight additional offline tests; 30 passed and one optional mocked UI test skipped in packaging environment.
- Added six live checks; live V3.1.2 results pending.
- Historical V3 and V3.1.1 results retained, not relabeled as new benchmark runs.

# V3.1.1 — Chat stabilization and regression verification

- Normalize nested natural-language response formats and retry detected language mismatches.
- Add four offline language and response-format tests, for 23 total cases including the optional mocked UI test.
- Preserve V3 evaluation engine and original weights.
- Final reported runs reproduce 30/30 on each custom suite and 32/50 vs 9/50 on the fixed GSM8K sample.
- Live conversation: 10 automatic passes and 2 open-ended answers assessed against rubrics. Raw REVIEW labels retained.
- Update chat version labels and package raw final run results.

# V3.1 — Chat interface

- Streamlit browser chat and interactive terminal mode.
- Session-only conversation context, bounded history and input size.
- Optional execution details and local Ollama connection status.
- Natural-language responses and prompt-based Arabic support.
- Six offline chat tests and one mocked UI smoke test added, 19 total. No changes to V3 benchmark engine or weights.
- V3 historical scores retained; live V3.1 chat quality was not yet measured at the time of that release.
