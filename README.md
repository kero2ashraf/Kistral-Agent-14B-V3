# KISTRAL-14B V3
**Local agentic intelligence framework — powered by Ministral 3**

Kistral is an experimental Python orchestration layer around unchanged Ministral 3 14B weights (13.9B parameters, Q4_K_M in the reported runs). It uses local Ollama inference, bounded arithmetic, a synthetic store lookup/aggregation tool, restricted Python code tracing, integer-range processing, evidence-based answer selection and structured execution traces. It is not a newly trained LLM.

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
`python -m unittest -v` runs 12 offline tests of deterministic tools, request handling via mocks, score normalization and sample reproducibility. For independent inference, run the commands above on your machine with the same Ollama model and compare per-question traces. Model responses and timings may vary with hardware and software.

## Source attribution and licensing
Base model: https://ollama.com/library/ministral-3 — model not redistributed. Follow the model's own license and verify it with `ollama show ministral-3:14b --license`.
External dataset: https://github.com/openai/grade-school-math (MIT; Copyright 2021 OpenAI). Dataset citation: Cobbe et al., *Training Verifiers to Solve Math Word Problems*, arXiv:2110.14168 (2021). Third-party dataset license included in THIRD_PARTY_LICENSES.txt. Dataset not bundled. Results containing questions remain subject to dataset attribution.
Project source license: pending the owner's choice. Add the chosen LICENSE before representing this project as open source. Availability of source code alone does not grant redistribution rights.

## Release status
Experimental research prototype; not a general-purpose agent safety or production readiness certification.
