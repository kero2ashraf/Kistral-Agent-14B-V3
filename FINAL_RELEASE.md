# Kistral-14B V3.2.0 — final release candidate

This archive includes the existing V3.1.8 chat, attachments, streaming, OCR, Stop, dictation, adaptive speed and agent tools, plus the final answer-integrity and latency changes. No new model weights are distributed. The older benchmark results are historical, not measurements of this version.

## On your Mac (Apple Silicon, 16 GB)
Open Terminal inside the newly extracted folder. Keep Ollama running. Install Homebrew prerequisites if missing:

```bash
brew install tesseract tesseract-lang
python3.11 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt -r requirements-chat.txt -r requirements-dictation.txt
ollama list
python release_check.py
```

If the model is absent: `ollama pull ministral-3:14b`. Whisper may download its own base model on first use. Use `python -m streamlit run app.py` to open the application. Never share microphone audio or private files in release logs.

## Manual acceptance before publishing
1. Auto mode: ask a short question, then a difficult follow-up; verify language and appropriate mode.
2. Deep mode: ask “Explain neural networks in detail”; inspect complete output and progressive text updates. No fixed hardware latency is promised.
3. Ask for a long answer, press Stop while it is visibly streaming, verify partial answer isn't saved, then retry.
4. Upload your original M110 exam PDF, choose Enhanced OCR if needed. Inspect extracted text and compare punctuation/code and every question with the original PDF. Confirm answers manually; the actual exam was not available in the validation environment.
5. Upload an image and a text PDF; verify response is grounded in both, and a follow-up reuses attachments.
6. Dictation: record an English and Arabic phrase, transcribe, edit and send. First use can need model weights; recognition accuracy varies. Check no transcript is sent automatically.
7. Start a new conversation; confirm history and attachments reset.
8. After all the above pass, run `python release_check.py --ui-checked`. If desired supply a WAV with “Kistral local intelligence” using `--dictation-wav path.wav`. The generated JSON report must show PASS; do not treat skipped, FAILED or PENDING items as passed. The speech check uses synthetic macOS speech by default; manual microphone test is separate.

## Changes in V3.2.0
- Deep primary output budget 1,152 tokens; bounded recovery up to 2,048. Explicit “in detail” routes to Deep.
- Adaptive chat omits unsupported independent review when there is no tool trace and no typed contract. Evidence-backed and legacy review paths remain.
- Ollama length-stop is rejected for both transport modes even if the JSON happens to close. Obvious dangling headings in longer prose are rejected; the bounded retry may recover, otherwise the UI does not save an incomplete turn. These checks cannot detect every semantic omission.
- Bounded string indexing/slicing/len tool; direct execution only for narrowly recognized explicit standalone Python output questions. Example: print(s[4:10]) for s="Get ready!!!" gives ready!. OCR questions with garbled code still need inspection.
- Existing model and historical benchmark entry point remain, with new opt-in string tool and current chat adapter. No measured acceleration claim.

## Validation in build environment
82 tests discovered: 80 passed, 2 skipped because Streamlit is unavailable. The suite includes real Tesseract OCR on synthetic PDF, real worker process/cancellation, deterministic restricted Python and mocked model streaming/recovery/network responses. Whisper inference, actual browser UI, real M5 inference, original exam OCR, and Ollama-side cancellation are not verified here. Status: candidate pending local acceptance. See VALIDATION_V3.2.0.txt for the raw suite and release_check_results.json for offline gate status.
