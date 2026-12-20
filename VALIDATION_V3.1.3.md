# V3.1.3 validation

- Offline software suite: 46 discovered, 45 passed, 1 skipped (Streamlit not installed in the packaging environment).
- Python source compilation succeeded.
- Mocked paired simple-answer test: legacy 2 model calls vs Auto 1; initial generation cap 768 vs 192. This is a software-path check, not a measured latency or model-quality improvement.
- Deterministic inventory specification: zero inference requests, verified tool result preserved.
- Tests cover retry escalation, tool review, review timeout fallback, language constraints, document cache invalidation, extraction and partial retrieval.
- Live local Ollama inference and browser UI are not validated here. Run the included suite and paired benchmark on the target Mac before publishing performance or quality claims.
- Existing V3 benchmark default invocation remains unchanged; historical reported results are retained, not rerun.
