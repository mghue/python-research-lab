# Final evaluation and verification report

Complete fixed set: 12 questions × routed/Cloudflare-only/NVIDIA-only generation = 36 scored answers. All four RAGAS metrics below were computed from live responses; no source-hit metric or fixture score is substituted. Raw evidence: docs/results/final-evaluation.json.

The corpus is 40 CPython v3.13.0 documents, 2803 chunks (800 characters, 120 overlap), Chroma cosine retrieval k=6, and local ONNX all-MiniLM-L6-v2 embeddings. All modes use the same questions, references, retrieval settings and NVIDIA Nemotron 3.5 Lightning judge. Embeddings used by answer relevance are local. The raw fingerprint records exact model IDs, code hash, corpus/index hashes and question hash.

## Actual RAGAS means

| Generation policy | n | Faithfulness | Answer relevance | Context precision | Context recall |
|---|---:|---:|---:|---:|---:|
| routed | 12 | 0.9864 | 0.8356 | 0.8858 | 0.9375 |
| cloudflare | 12 | 0.9708 | 0.8776 | 0.8659 | 0.9792 |
| nvidia | 12 | 0.9634 | 0.8010 | 0.9048 | 0.9792 |

## Matched-question local timing

These are measured local engine latencies, including worker generation and final synthesis. They are not Cloud Run cold timings. First generation in each process/mode is separated from warm measurements in raw rows; resumed evaluations retain their original completed answers and metrics.

| Mode | Mean TTFT s, all 12 | Mean total s, all 12 | Warm n | Mean warm total s |
|---|---:|---:|---:|---:|
| routed | 4.06 | 7.53 | 10 | 8.01 |
| cloudflare | 3.43 | 4.81 | 11 | 4.84 |
| nvidia | 8.01 | 11.32 | 11 | 10.77 |

## Per-question observed performance

| Mode | Question | Retrieval ms | LLM ms | TTFT s | Total s | Known input/output tokens | Generation API USD, free-plan basis |
|---|---|---:|---:|---:|---:|---:|---:|
| routed | q01 | 165.1 | 7705.3 | 3.78 | 7.88 | 4404/1396 | 0.000000 |
| routed | q02 | 39.2 | 8693.9 | 5.59 | 8.76 | 3821/878 | 0.000000 |
| routed | q03 | 32.5 | 6702.1 | 3.11 | 6.76 | 4584/1343 | 0.000000 |
| routed | q04 | 29.7 | 3887.0 | 1.79 | 3.94 | 3445/518 | 0.000000 |
| routed | q05 | 38.5 | 7075.3 | 3.45 | 7.13 | 4471/1394 | 0.000000 |
| routed | q06 | 31.9 | 6810.7 | 2.89 | 6.87 | 3379/773 | 0.000000 |
| routed | q07 | 115.9 | 2261.4 | 1.46 | 2.41 | 3971/339 | 0.000000 |
| routed | q08 | 39.2 | 5924.1 | 3.32 | 5.99 | 3803/1066 | 0.000000 |
| routed | q09 | 39.0 | 5897.5 | 2.52 | 5.97 | 4231/927 | 0.000000 |
| routed | q10 | 35.4 | 8276.4 | 5.09 | 8.34 | 9140/2026 | 0.000000 |
| routed | q11 | 31.2 | 19950.1 | 10.85 | 20.02 | 6704/1781 | 0.000000 |
| routed | q12 | 37.3 | 6247.8 | 4.88 | 6.33 | 7223/1209 | 0.000000 |
| cloudflare | q01 | 32.8 | 4429.0 | 3.32 | 4.49 | 6366/1698 | 0.000000 |
| cloudflare | q02 | 33.4 | 2582.9 | 1.52 | 2.64 | 5052/874 | 0.000000 |
| cloudflare | q03 | 42.7 | 3801.9 | 2.31 | 3.86 | 6254/1606 | 0.000000 |
| cloudflare | q04 | 45.7 | 2652.3 | 2.15 | 2.72 | 4906/798 | 0.000000 |
| cloudflare | q05 | 43.2 | 5590.6 | 3.55 | 5.66 | 6220/1760 | 0.000000 |
| cloudflare | q06 | 50.9 | 5638.9 | 4.21 | 5.71 | 5278/1602 | 0.000000 |
| cloudflare | q07 | 31.0 | 2094.9 | 1.53 | 2.15 | 5548/724 | 0.000000 |
| cloudflare | q08 | 32.0 | 4238.8 | 2.78 | 4.29 | 5106/1128 | 0.000000 |
| cloudflare | q09 | 37.5 | 3722.5 | 2.92 | 3.78 | 6306/1404 | 0.000000 |
| cloudflare | q10 | 33.4 | 8364.2 | 6.26 | 8.44 | 12404/3386 | 0.000000 |
| cloudflare | q11 | 30.2 | 9951.8 | 7.24 | 10.01 | 11014/3478 | 0.000000 |
| cloudflare | q12 | 28.5 | 3908.2 | 3.32 | 3.97 | 8368/1026 | 0.000000 |
| nvidia | q01 | 41.6 | 17316.6 | 15.57 | 17.38 | 3289/1092 | 0.000000 |
| nvidia | q02 | 49.3 | 7777.9 | 4.96 | 7.85 | 2718/567 | 0.000000 |
| nvidia | q03 | 29.9 | 4363.6 | 2.60 | 4.42 | 2971/395 | 0.000000 |
| nvidia | q04 | 51.3 | 14744.8 | 9.63 | 14.82 | 2755/847 | 0.000000 |
| nvidia | q05 | 36.3 | 25283.7 | 15.36 | 25.34 | 3283/1108 | 0.000000 |
| nvidia | q06 | 32.1 | 7604.6 | 5.49 | 7.66 | 2492/600 | 0.000000 |
| nvidia | q07 | 34.9 | 8864.4 | 4.98 | 8.92 | 3017/627 | 0.000000 |
| nvidia | q08 | 32.8 | 6765.6 | 4.15 | 6.82 | 2593/486 | 0.000000 |
| nvidia | q09 | 38.3 | 5909.2 | 4.23 | 5.98 | 2914/404 | 0.000000 |
| nvidia | q10 | 39.6 | 10903.6 | 8.47 | 10.98 | 5324/853 | 0.000000 |
| nvidia | q11 | 28.7 | 14571.8 | 11.21 | 14.62 | 5218/1123 | 0.000000 |
| nvidia | q12 | 37.7 | 10991.8 | 9.42 | 11.06 | 4794/856 | 0.000000 |

## Observed tradeoffs and weak cases

In this run, the routed policy had the highest mean faithfulness, while Cloudflare-only had higher mean answer relevance and lower mean latency. NVIDIA-only did not dominate either policy. These small stochastic differences are not proof of a general model ranking or that the routing thresholds are optimal. The policy preserves NVIDIA request allowance for final evidence/citation synthesis; both generation plans have zero API-dollar estimates under confirmed free access.

| Mode | Lowest-relevance case | Answer relevance | Faithfulness | Context recall |
|---|---|---:|---:|---:|
| routed | q10 | 0.4988 | 1.0000 | 0.7500 |
| cloudflare | q10 | 0.5656 | 1.0000 | 0.7500 |
| nvidia | q11 | 0.3607 | 0.8333 | 1.0000 |

The threading comparison q10 is a weak case for routed/Cloudflare relevance and has context recall 0.75. The reference includes a free-threading fact outside its indexed source; this is a documented corpus-coverage limitation, not evidence that a provider selected a different retriever. The NVIDIA-only SQL example q11 adds table setup and multiple examples, and its faithfulness is 0.8333. Those are observations and possible explanations, not proven causal attribution from aggregate metrics. Inspect raw answers and sources.

## Generation usage and cost basis

| Actual provider | Calls | Known input tokens | Known output tokens | Calls missing usage |
|---|---:|---:|---:|---:|
| cloudflare | 41 | 118446 | 29688 | 0 |
| nvidia | 40 | 64920 | 12404 | 0 |

Judge request count across persisted invocations: 434. Judge token usage was not collected. Generation/judging use the confirmed free accounts and stop on quota errors, without a paid fallback. Zero API-dollar estimates are conditional on those plans, not a complete bill. Google website search, builds, hosting, storage, secrets, logs and egress must be accounted for separately.

## Citation audit and manual interpretation

| Mode | Answers with ≥1 exact retrieved source ID | Answers with an unresolved source label |
|---|---:|---:|
| routed | 12/12 | 0/12 |
| cloudflare | 12/12 | 1/12 |
| nvidia | 12/12 | 0/12 |

This identifier audit does not prove that every claim is supported or every paragraph is cited. RAGAS can rate an answer highly despite absent/malformed citations. Manual review of an initial small-model response found missing citations and an incorrect description of its own code, motivating NVIDIA final synthesis. A later public list/tuple response included an unresolved [worker-notes] label; the browser now flags unresolved or missing source identifiers instead of treating them as verified citations.

The NVIDIA judge is also one of the compared generators, introducing potential self-preference/style bias. The references were AI-prepared and reviewed against the source files; they are not an independent human benchmark. docs/reference-audit.md records the review and the q10 free-threading fact that is documented outside the indexed corpus. All generation modes share retrieval, so context metric differences must not be attributed to different provider-specific retrievers. Twelve examples and stochastic generations support a coursework comparison, not a general model ranking. Review raw low-scoring cases and source text before trusting averages.

The independent earlier source-hit@6 check was 11/12: the venv question retrieved relevant library documentation instead of its annotated tutorial source. That source-label mismatch is distinct from semantic context recall. Fixed RAG evaluation excludes volatile current-event answers; the separate live MCP checks exercise the current Python domain source.

## Actual functional evidence

- Public unauthenticated Cloud Run access, both generation providers, and successful shared MCP calls by Research and Summary: docs/results/access-check.json.
- Local/public code and RAG answers with traces/source cards: docs/results/live-chat-check.json, public-browser-check.json and interface-preview-current.png.
- Intentional Code-tool failure with real remaining workers: docs/results/worker-failure-check.json. The supervisor continued and returned a clearly degraded answer.
- Browser Stop followed by a successful new question: docs/results/browser-check.json. Concurrent isolated request state is also tested locally.
- Additional CSV/generator questions and an out-of-domain weather refusal: docs/results/unrehearsed-checks.json and browser-check.json.
- 37 Python tests; the actual HTML SSE parser passes 94 network split boundaries and related cases; the citation audit passes combined IDs, missing labels, duplicate labels and code brackets.

## Verified cloud measurements

### Cloud Run measurements — 2026-10-26

Public URL: https://python-research-lab-qvspnzyesq-uw.a.run.app . Revision: python-research-lab-00002-4w2. One CPU, 1Gi, request-based billing, concurrency one, max one instance, min zero.

| Phase | n | Client TTFT seconds | Client total seconds |
|---|---:|---:|---:|
| Verified cold | 1 | 26.49 | 28.08 |
| Warm mean | 5 | 3.58 | 5.16 |

Raw client measurements: docs/results/cloud-cold-20261027T040551Z.json and docs/results/cloud-warm-20261027T040641Z.json. Startup evidence: docs/results/cloud-run-startup-logs.json.

The cold request began at 2026-10-27T04:05:23.398881+00:00. The AUTOSCALING startup log occurred at 2026-10-27T04:05:24.104053Z inside that request, with a different instance ID from deployment startup. This verifies a real replacement instance rather than labeling the first laptop request cold. The replacement successfully queried the baked vector index; no conversation memory is claimed.

Both phases use the same TaskGroup question. Client TTFT starts at the first token event, not a heartbeat. These small samples include network and provider variability; they do not establish production latency guarantees. Five consecutive warm requests succeeded.

### Gross price estimate, separate from actual credit consumption

With one CPU/1Gi, using client total time as a rough active-allocation proxy gives CPU+memory+request estimates before free allowances of:

- Cold query: about $0.000744.
- Warm query: about $0.000137.

This approximation is not a bill: client transport differs from billable server allocation, and builds, registry/source storage, secrets, logs and egress are additional. Cloud free allocations may apply at billing-account level. Generation uses the operator-confirmed free accounts. A live-information turn adds two Vertex website search requests: $0.008 gross at $4/1000 before any eligible free allocation and course credit. Static TaskGroup benchmarks do not use live search.

The student reconfirmed $50 course credit before provisioning on 2026-10-26. Current balance after these tests has not been reconciled with the Billing console; no exact zero-cost or remaining-dollar claim is made.

Official list prices checked 2026-10-26: [Cloud Run](https://cloud.google.com/run/pricing), [Agent/Vertex Search](https://cloud.google.com/generative-ai-app-builder/pricing).


## Deployment and remaining student actions

The final source archive excludes .env, credentials, embedding weights and generated vectors. Follow README.md and docs/fresh-project.md to rebuild and deploy with your own verified free access/allowance. The deployed backend uses a nonroot Python 3.13 image, baked index/weights, a dedicated search-only runtime identity and pinned secret versions. The final UI adds citation warnings; backend cold/warm measurements were collected on revision 00002 with identical generation/retrieval code.

Read the personalized 284-word PROCESS_LOG.md before submitting. Confirm the Brightspace deadline, provide the public URL and source archive, and review the completed [Assignment 1 comparison](assignment1-comparison.md), which is based on your description of that app. Keep the service available during grading, recheck credit and refresh the configured balance declaration at least weekly, then remove unneeded resources after grading. No grade or exact cloud bill is guaranteed.
