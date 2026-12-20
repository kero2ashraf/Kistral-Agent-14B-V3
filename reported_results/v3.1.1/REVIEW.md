# Final results audit

The raw files in this directory are supplied by the project owner and retained unchanged. The post-patch live run is chat_validation_results/20261219-222906; 20261219-222316 is the earlier pre-patch run.

- Regression and new-instance results: 120 recorded traces checked against the shipped task generators and grader, and compared with CSV outcomes.
- External: all 100 recorded paired results checked against the previously audited V3 reference questions, expected answers, predictions and scores; sample indices match seed 42, and summary statistics were recomputed. The official dataset was not downloaded again for this audit.
- Post-patch chat: SHA-256 of kistral.py, chat_core.py and live_chat_test.py match the recorded run metadata.
- Original V3 engine and external evaluation script are byte-identical to the prior release.
- Local package audit: 22 offline tests passed; one UI smoke test was skipped because Streamlit was unavailable in this checking environment. The owner reported live Streamlit working on their Mac.

## Open-ended answer assessment (assistant review)

11_english_chat: PASS by stated rubric. The English answer distinguishes ML from deep learning and identifies multilayer neural networks. The large-data and compute requirements are general tendencies, not universal requirements.

12_arabic_chat: PASS by stated rubric. The Arabic answer correctly identifies deep learning as a specialized branch of ML using multilayer artificial neural networks. The brain-inspired phrasing is a simplification.

The raw results remain 10 PASS, 0 FAIL, 0 ERROR, 2 REVIEW; this review is qualitative, by an assistant, not an automated or independent human rating. This is not a comprehensive multilingual quality assessment.
