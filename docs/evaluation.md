# Evaluation and model configuration

## Optional Gemini setup

1. In [Google AI Studio](https://aistudio.google.com/apikey), use a free-tier project without billing. Check current model availability and quota first. Use synthetic data only.
2. Edit the generated .env without replacing the existing secrets. Set USE_MODEL=gemini and GEMINI_API_KEY to your local key. Leave GEMINI_MODEL at gemini-3.1-flash-lite. Never add .env to Git.
3. Restart local.py or rebuild with docker compose up --build --wait. Ask a VPN policy question. The footer identifies Gemini, cached policy, handbook fallback or an unsupported question.
4. Run python -m evaluation.run --gemini from the active virtual environment, or docker compose exec web python -m evaluation.run --gemini. Allow several minutes. This spaces the 20 expected generation requests 13 seconds apart by default (MODEL_INTERVAL in seconds). Quotas vary. Authentication and configuration errors stop the run. Network and service failures count as unsuccessful live cases. A checkpoint is written after each completed case. Completed runs write evaluation/latest.json. Fallback never counts as a live generation pass. The existing fragment checks are strict and may flag correct paraphrases for manual review.

[Gemini](../app/gemini.py) receives a redacted policy question and one matched section. For combined requests it receives a generic policy query. The app computes the balance comparison locally. The model generates prose and returns a supporting quote. The server checks quote membership, overlap, new digits and sensitive patterns. These heuristics cannot establish semantic entailment. An invalid response falls back to the original passage. Unsupported answers abstain. The model cannot call tools.

### Gemini benchmark with retries and caching

[Cold run](../evaluation/cold.json) and [warm replay](../evaluation/warm.json) used the same 40 synthetic scenarios. Each includes 20 local cases. The other 20 involve policy generation.

| Measure | Empty cache at start | Same prompts replayed |
|---|---:|---:|
| Meaning and required facts, excluding fallback | 40/40 | 40/40 |
| Literal checks | 38/40 | 38/40 |
| Hit@4 | 20/20 | 20/20 |
| Generated / cache / fallback | 17 / 3 / 0 | 0 / 20 / 0 |
| Provider attempts / reported tokens | 21 / 3,831 | 0 / 0 |
| Policy median | 2,221.15 ms | 38.75 ms |
| All-case median / p95 | 108.95 / 7,509.9 ms | 37.6 / 93.9 ms |

- **Resilience.** Up to three attempts only on transient provider errors. Delays start at 1 and 2 seconds plus up to 500 ms of jitter. Numeric Retry-After takes precedence when longer. Waits over five seconds stop retries and use the source. Two network errors and two HTTP 503s triggered four additional attempts across three recovered requests. No ticket writes are retried. Tail latency is the trade-off.
- **Cache.** In-process LRU with 128 entries and 30-minute expiry. A fingerprint covers model, prompt, redacted query and section content. Only validated generated policy prose enters the cache. Each combined question still reads the current MCP balance and computes sufficiency. Q04 and Q24–26 reused one policy answer. Replaying identical questions measures best-case reuse, not typical traffic.
- **Evaluation.** [Semantic checks](../evaluation/meaning.py) use local BGE cosine similarity against short reference answers with a heuristic 0.65 threshold. Fact patterns, citation ID, route and privacy checks remain mandatory. Local workflows retain exact checks. Q02 and Q19 pass meaning but miss literal wording. This rubric is specific to the synthetic questions. It can miss contradictions and does not prove full entailment.
- **Voice.** [6/6 synthetic clips](../evaluation/resilient-voice.json) passed routing or section checks. One fresh generation, two cached replies and three local cases. The voice test does not measure physical playback.
- **Reproduce.** Restart the app for an empty cache. Run python -m evaluation.run --gemini twice with RESULT_FILE set to cold.json then warm.json and MODEL_INTERVAL set to 10 then 0 seconds respectively. Run python -m evaluation.report to summarize. Use --strict to make literal misses fail the process. Both scores are recorded. Run python -m evaluation.voice .local --gemini for voice. The original 32 automated tests include mocked transient failures, cache invalidation and negative semantic controls.

### Historical Gemini results before caching and automatic retries

The [completed text run](../evaluation/gemini-results.json) scored **32/40** under the original exact-fragment and live-generation checks. The 20 local cases all passed. Of 20 generation requests, 14 returned Gemini answers and six returned the retrieved passage after HTTP 503 (Q18, Q24–26, Q30–31). The 14 successful calls reported 3,162 total tokens. Retrieval Hit@4 was 20/20. Across all 40 scenarios the median was 443.7 ms and p95 was 4,619.4 ms, excluding intentional rate-limit spacing.

Two generated answers failed only the literal check. Q02 used lowercase “reconnect” and Q19 prohibited copying files to personal cloud storage without using the exact phrase “Do not copy”. Both match the handbook on manual review. The strict score is preserved. A previous partial run stopped at Q19 on a network error and is excluded. Separate [retry responses](../evaluation/gemini-retries.json) do not affect this score. Q26 and Q31 recovered on retry. Q18, Q24, Q25 and Q30 still returned HTTP 503.

All six [synthetic voice cases](../evaluation/gemini-voice-results.json) passed, including three live generations. The check covers transcription and response routing, not physical playback. Reproduce with python -m evaluation.voice .local --gemini after creating the clips. Run python -m evaluation.retry for a separate one-pass retry of transient text failures.

The historical results below are for the local workflow. [The no-key regression](../evaluation/fallback-results.json) exercised 20 local and 20 fallback answers. The expanded unit suite includes mocked API responses.

## Historical local baseline

Run with the application up. Inside Compose use these commands. On Windows use the equivalent Python commands with the virtual environment. The live suite creates one synthetic ticket per run and overwrites its results file in the execution environment.

```sh
docker compose exec web python -m pytest -q
docker compose exec web python -m evaluation.run
```

For Windows synthetic speech checks run `./evaluation/samples.ps1` in PowerShell and then `python -m evaluation.voice .local` using the virtual environment. For linting run `python -m ruff check app evaluation tests local.py download.py`.

| Check | Observed result |
|---|---:|
| [Automated tests](../tests/test_agent.py) | 17 passed |
| [HTTP scenarios](../evaluation/cases.json), including the ten above | 40/40 |
| Expected section ranked first | 19/20 |
| Expected section in top four | 20/20 |
| Selected citation matched labelled ID | 20/20 |
| Employee-only checks / combined checks | 5/5 and 4/4 |
| Injection refusals / cross-employee refusals | 5/5 and 2/2 |
| Out-of-scope / unsupported | 3/3 and 3/3 |
| Specified sensitive string absent from returned JSON | 4/4 |
| Confirm and cancel workflows with replay checks | 2/2 |
| Text scenario median / nearest-rank p95 | 42.9 ms / 144.7 ms |
| [Synthetic audio routes or section IDs](../evaluation/voice-results.json) | 6/6 |
| Audio endpoint range, excluding playback | 465–977 ms |

These are regression results on synthetic examples used during development. They do not estimate performance on unseen employee conversations. Categories overlap. [The runner](../evaluation/run.py) checks the route, expected answer fragment, applicable source ID, specified PII exclusions and reported tool absence on refusals. Ticket checks include replay rejection and a status lookup after creation. Each retrieval case labels one section, so Hit@4 and Recall@4 coincide. A citation match does not independently prove every claim is supported.

Timing covers one sequential Windows localhost run with CPU inference, including HTTP and follow-up requests within each scenario. Browser rendering and speech playback are excluded. Six Microsoft David synthetic WAV clips tested the voice endpoint. A separate headless Edge check used simulated microphone input and observed speech synthesis start. No paid model API calls were made. Local compute, downloads and device speech costs were not priced.
