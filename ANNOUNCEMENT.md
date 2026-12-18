# KISTRAL-14B V3 | Local Agentic Intelligence

Can a local open-weight language model solve more tasks without changing its weights?

Introducing KISTRAL-14B V3, an experimental agentic framework built on Ministral 3 14B (13.9B parameters, Q4_K_M) and running locally through Ollama. Its controller coordinates bounded arithmetic tools, multi-step retrieval, restricted Python tracing, answer verification and structured execution logs.

External GSM8K evaluation (50 fixed questions from the official test split, identical user prompts):
- Direct model: 9/50 (18%).
- Kistral V3: 32/50 (64%).
- +46 percentage points, 3.56x exact-match rate.
- Median latency: 1.077 s vs 5.757 s; the agent uses additional inference and tokens.

Custom evaluation: 60/60 tasks passed across regression and new-instance suites, versus 48/60 for V2 under the corrected grader. On the custom new-instance suite, median latency decreased by 29.1% and average output tokens by 36.1% relative to V2. All 12 offline unit tests passed.

The model weights are unchanged. Custom tasks and the 50-question GSM8K sample use a project evaluation harness, not an official full leaderboard score. Results do not establish general LLM superiority.

Source code, run instructions, tests and recorded results: [insert GitHub repository URL after publishing]

KISTRAL — Reason. Execute. Verify.
