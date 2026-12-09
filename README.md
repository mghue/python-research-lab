# Python Research Lab

CSCI 599 Assignment 2: a real LangGraph supervisor coordinates Research, Code and Summary workers; Chroma retrieves Python documentation; Cloudflare and NVIDIA generate cited answers; Research and Summary share an internal MCP tool backed by current Vertex website search. FastAPI streams answers and visible routing through a vanilla HTML UI.

**Cost constraint:** local embeddings/storage and free generation accounts only. Vertex website search, hosting, builds, storage and secrets use the supplied GCP education credit. No Gemini, Groq or Tavily credentials are used. No paid generation fallback exists.

**Status (2026-10-26):** public Cloud Run, both generation providers, live Vertex retrieval and two-agent MCP sharing are verified. All 36 answers in the 12-question, three-mode comparison have real scores for all four RAGAS metrics. The final source passes 37 Python tests, the SSE parser checks, and citation-audit checks. Cold/warm measurements and the personalized process log are included. Public app: https://python-research-lab-qvspnzyesq-uw.a.run.app . Read docs/evaluation.md for results and limitations, then review PROCESS_LOG.md before submission.

The [Assignment 1 comparison](docs/assignment1-comparison.md) explains how this extends your earlier LangGraph/MCP application and identifies the change from session memory to single-turn state.

## Setup

Use Python 3.13, from this directory:

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-eval.txt -c requirements-lock.txt
```

Copy .env.example to .env only if a private .env does not already exist. Follow docs/account-setup.md:

| Component | Configuration |
|---|---|
| Cloudflare Workers AI Free | CLOUDFLARE_API_KEY, CLOUDFLARE_ACCOUNT_ID, CLOUDFLARE_ACCOUNT_TIER=free |
| NVIDIA Free Endpoint | NVIDIA_API_KEY, NVIDIA_ACCOUNT_TIER=free |
| Course Vertex website search | VERTEX_SEARCH_SERVING_CONFIG, credit declaration, ADC locally |

Free-tier declarations are operator attestations, not billing verification. The exact allowlisted models are `@cf/meta/llama-3.1-8b-instruct-fp8-fast` and `nvidia/nemotron-3.5-lightning-30b-a3b`. Requests use fixed provider domains; OPENAI_API_KEY/BASE_URL cannot redirect them. The compatibility SDK does not change provider identity. Actual free access remains account-dependent; quota errors stop calls without paid fallback. Cloudflare publishes 10,000 free neurons/day; NVIDIA account limits must be checked in its dashboard.

## Corpus and local run

The archive includes 40 full CPython v3.13.0 RST documents, a SHA256 manifest and license. Evaluation references are separate and never indexed. Reproduce ingestion:

```bash
python scripts/fetch_corpus.py
python -m src.rag.ingest
```

This workspace already has 2803 chunks, 800 characters with 120 overlap, cosine lookup k=6. Local ONNX all-MiniLM-L6-v2 weights download once; inference uses CPU without an embedding API. The source zip omits weights and vectors. Changed corpus/model/chunk settings require stopping the app and `python -m src.rag.ingest --rebuild`; manifest mismatches fail closed.

Start the server, then run the access check in a second terminal:

```bash
uvicorn src.main:app --host 127.0.0.1 --port 8080
# Second terminal, same environment/directory:
python -m scripts.check_access
```

Open http://127.0.0.1:8080 . Restart after .env changes. /healthz checks liveness; /readyz checks declarations/configuration and index-manifest presence, not real billing or upstream availability. check_access tests actual providers and a live current-release chat, saving redacted shared-MCP evidence.

Example questions:

- How does asyncio.TaskGroup handle a failing task?
- Write Python code using sqlite3 parameter placeholders and explain SQL injection risks.
- Compare threading and multiprocessing for CPU-bound Python work.
- Summarize the latest Python release changes using official sources and distinguish them from Python 3.13.0.

Traces expose features, selected workers, actual provider/model, rationale, failures and usage. The browser flags unresolved/missing inline source identifiers so retrieved source cards are not confused with validated claim support. Citation cards link source IDs to documents. Fenced Python is parsed with AST and never executed. Each turn has independent state; no conversation memory is promised.

The same `search_current_python` MCP tool is discovered/called separately by Research and Summary through a real Streamable HTTP endpoint at /mcp/. A per-process bearer token protects that endpoint; callers use localhost, including inside Cloud Run. The tool queries the externally updated Google website index, requests snippets only, filters official Python hosts, and exposes index-lag limitations. No Google generative answer is requested. This implements the assignment's Vertex AI Search alternative and shared-MCP route.

## Local verification

```bash
python -m pytest -q tests
node scripts/test_sse.cjs
node scripts/test_citations.cjs
python -m scripts.evaluate_retrieval
```

Node is optional and only tests the HTML SSE parser. Local tests intercept external requests and cannot prove live answer quality. The real local embedding/Chroma source-hit check found the annotated source in 11/12 questions at k=6; q06 retrieved the related venv library page. This is not a RAGAS metric. Recorded evidence: docs/results/local-retrieval.json and docs/local-verification.md.

## RAGAS evaluation

Review the twelve AI-prepared question/reference/source records against the documents, then:

```bash
python -m src.eval.ragas_eval --limit 1
python -m src.eval.ragas_eval --compare
```

The complete run compares routed, forced-Cloudflare and forced-NVIDIA generation on the same twelve questions. RAGAS 0.4.3 calculates Faithfulness, AnswerRelevancy, ContextPrecision and ContextRecall. NVIDIA is the paced free judge; default spacing is eight seconds, configurable with RAGAS_JUDGE_INTERVAL_SECONDS (minimum two seconds). The current resumed run uses three seconds and records pacing per invocation; quota errors stop without paid fallback; relevancy embeddings run locally. Discuss same-provider judge bias and audit actual answers. The static evaluation does not trigger live search; verify current-information retrieval separately through the running API.

Answers and each metric are saved as they complete. Resume after a free-quota reset with identical settings:

```bash
python -m src.eval.ragas_eval --compare --resume docs/results/evaluation-TIMESTAMP.json
```

A fingerprint checks model IDs, corpus/index, question set, modes and k. Only a completed run overwrites docs/evaluation.md. A smoke run or source-hit metric is insufficient. Generation cost zero is an assumption conditional on verified Free accounts, not a measured total bill. Report actual course-credit consumption separately.

## Cloud Run

The supplied project is csci599-509705 with education billing. Student evidence on 2026-10-15 showed $50 remaining, valid 2026-09-24 through 2027-08-24. Recheck Billing > Credits before provisioning and deployment; complete GCP_CREDIT_CHECKED_ON, GCP_CREDIT_REMAINING_USD and GCP_CREDIT_EXPIRY. Deployment requires today's check and $10–50 remaining; runtime search requires declarations no older than seven days. Monitor and refresh them through grading. Neither these declarations nor instance limits are a hard dollar cutoff.

After actual account/search checks and local tests pass:

```bash
gcloud auth login
python scripts/deploy.py --project csci599-509705 --region us-west1
```

The script validates account declarations, credit, baked index and weights before mutation. It enables required APIs, builds an image, creates a dedicated runtime identity with a search-only custom role, stores the two API keys as pinned Secret Manager versions and deploys public Cloud Run. Vertex uses runtime identity, without an API key. The website-search app must already exist. Secret values are passed via stdin, not command arguments. Credentials are excluded from uploads, images and packaging.

The image uses Python 3.13-slim, a multi-stage environment, UID 10001, injected PORT and baked vectors/model weights. Cloud Run uses max one instance, min zero, one CPU, 1Gi, request-based CPU, concurrency one and 300 seconds. The internal MCP calls remain within the same container and do not need public authentication credentials. Fresh projects need their own verified allowance record, website app, API configuration and IAM; follow docs/fresh-project.md. Never carry this project's credit declaration into another project.

With Docker running, optionally verify locally:

```bash
docker build -t python-research-lab .
docker run --rm --env-file .env -p 8080:8080 python-research-lab
```

Local Docker search needs ADC mounted read-only and its path configured; the host-only gcloud fallback is not installed in the image; do not bake ADC into the image. Cloud Run obtains credentials from its identity. The Docker daemon was unavailable in earlier checks. Website search, Artifact Registry, runtime identity, Secret Manager keys and Cloud Run were created in the course project. Local Docker was not run; the Cloud Build container build and actual Cloud Run runtime succeeded.

## Evidence and submission

Follow docs/verification.md. Establish an actual cold instance from startup logs before labeling its benchmark cold:

```bash
python scripts/benchmark.py https://YOUR_SERVICE.run.app --phase cold --repeats 1
python scripts/benchmark.py https://YOUR_SERVICE.run.app --phase warm --repeats 5
```

TTFT starts at the first answer token, not a heartbeat. Save live traces proving both agents call search_current_python, inspect sources for current claims, and test unrehearsed/out-of-domain questions and failure handling. Record actual cloud-credit usage. Review/personalize the four-section, 200–300-word PROCESS_LOG.md. Package with `python scripts/package.py`; submit the real public URL and source zip yourself. Confirm the deadline in Brightspace.

Official sources: [Cloudflare pricing](https://developers.cloudflare.com/workers-ai/platform/pricing/), [compatibility](https://developers.cloudflare.com/workers-ai/configuration/open-ai-compatibility/), [NVIDIA endpoint](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b?nim=hosted), [Vertex website stores](https://cloud.google.com/generative-ai-app-builder/docs/create-data-store-es), [website freshness](https://docs.cloud.google.com/generative-ai-app-builder/docs/recrawl-websites), [RAGAS](https://docs.ragas.io/en/latest/concepts/metrics/available_metrics/).
