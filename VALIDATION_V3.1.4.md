# V3.1.4 validation

Nine new targeted offline tests passed (incremental stream before done, JSON escape/Unicode handling, no raw tool/reasoning preview, interrupted streaming, request payload, image preprocessing/cache, multiple attachments, controller bypass protection and limits). Full fast software suite: 55 discovered, 54 passed, one skipped (Streamlit unavailable in packaging environment). No new long benchmarks were run. Python compilation succeeded.

Tests use mocked Ollama transport and generated fixtures. Real vision quality, first visible token latency and the Streamlit interface remain to be checked on the target Mac. Use the optional live_multimodal_smoke.py or upload an image/document interactively. Prior benchmark results are historical and unchanged.
