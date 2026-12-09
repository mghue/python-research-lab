# Architecture

## Supervisor graph

```mermaid
flowchart TD
    UI[Vanilla HTML / POST SSE] --> API[FastAPI]
    API --> S[LangGraph supervisor]
    S -->|every question| R[Research]
    S -->|code intent| C[Code]
    S -->|summary / live / long question| M[Summary]
    R --> S
    C --> S
    M --> S
    S -->|all selected workers attempted| F[Final synthesis]
    F -->|provider token stream| UI
    R --> V[LCEL retrieve and augment]
    V --> CH[Chroma cosine index]
    V --> E[Local ONNX embeddings]
    R --> T[Internal MCP → Vertex website search]
    M --> T
    C --> AST[Python AST analyzer]
    M --> O[Allowlisted source outlines]
    R & C & M & F --> P[Visible quota / capability policy]
    P --> GQ[Cloudflare Llama Free API]
    P --> GG[NVIDIA Nemotron Free API]
```

A compiled StateGraph implements the supervisor pattern. Its deterministic supervisor derives query features, selects a worker plan and, on every worker return, reads completed/failed workers to choose a conditional edge. This is serial state-driven delegation, not parallel fan-out or the alternative Codex-worktree architecture. The supervisor itself is not counted as a specialized agent and does not need an LLM call.

## State

| Field | Type | Meaning |
|---|---|---|
| query | str | Validated user question, at most 12000 characters |
| features | Features | Live, code, synthesis and long-question signals |
| pending | list[str] | Workers selected by the policy |
| completed | list[str] | Workers attempted, including failed attempts |
| next | str | Supervisor's chosen conditional edge |
| reports | dict[str,str] | Independent worker notes |
| chunks | list[dict] | Retrieved text, IDs, pinned URLs, offsets and distances |
| web | list[dict] | Per-agent live search evidence and source URLs |
| failures | list[dict] | Redacted worker/stage/error-class records |
| answer | str | Final generated response |

The graph, statistics and citation set are request-local. Provider clients, per-provider quota locks and the vector index are shared per instance. There is no conversation history or durable conversation-state claim. The immutable document corpus/index/embedding weights are baked into each image. Their persistence is distinct from user conversation persistence; no conversation database is required for this single-turn design.

## Specialization

| Worker | Distinct prompt | Tool access |
|---|---|---|
| Research | Find cited evidence, distinguish static facts/current information, identify gaps | Unique LCEL vector retrieval/augmentation; shared Vertex MCP search on live intent |
| Code | Interpret static AST findings, propose code and edge-case analysis, never claim execution | Unique ast.parse analyzer on fenced Python; inherited retrieved evidence |
| Summary | Organize using source headings, preserve citations, independently check current claims | Unique allowlisted source-outline reader; shared Vertex MCP search with verification intent |

Research runs for every question. Code is selected for code/debug/implementation signals. Summary is selected for compare/design/summary signals, live intent or a long question. Each worker executes its own tool and separate model generation with its unique system prompt. Final synthesis integrates original evidence and worker notes; it is not counted toward the three specialized agents.

## Routing and providers

| Condition | Actual provider / model | Rationale |
|---|---|---|
| Code worker, question longer than 1500 characters, or prompt over 10000 characters | NVIDIA / nvidia/nemotron-3.5-lightning-30b-a3b | Capability/context needs within the selected free access |
| All final answer synthesis | NVIDIA / nvidia/nemotron-3.5-lightning-30b-a3b | Multi-step integration |
| Other bounded worker lookups | Cloudflare / @cf/meta/llama-3.1-8b-instruct-fp8-fast | Fast bounded generation, preserving NVIDIA quota for demanding tasks |

The trace records features, worker, actual provider/model, rationale and usage. Cloudflare and NVIDIA are independent generation providers with fixed compatibility endpoints. OPENAI_API_KEY/BASE_URL are ignored. The model authors and the SDK protocol do not determine provider identity. Actual requests verified both configured free generation accounts; see docs/local-verification.md and the saved access evidence.

Manual review of the initial small-model answer found missing inline citations despite high RAGAS smoke scores. All final synthesis now uses NVIDIA, with explicit paragraph-level citation instructions. Research remains query-dependent and bounded research/summary work uses Cloudflare; matched forced-provider evaluation can still exercise either provider.

Both APIs have zero marginal dollar price only on their confirmed Free plans, so routing is a quota/throughput and capability policy, not a claim of different dollar prices. Capability assumptions need the matched-question evaluation; the architecture does not assert an empirically established winner. Lexical features can miss implicit intent or select live retrieval unnecessarily. Evaluation can force either provider locally for comparison; the public API cannot override routing. Failure never silently switches to another provider.

## Retrieval pipeline

- **Corpus:** 40 complete CPython v3.13.0 RST documents: 15 tutorial chapters and 25 library topics, 1,755,704 bytes. The source manifest records URLs, file sizes and SHA256. CPython's license is included. Evaluation references are separate from the corpus.
- **Chunking:** RecursiveCharacterTextSplitter with 800 characters, 120 overlap and paragraph/newline/space/character separators. Smaller chunks reduce truncation risk for the local model and conserve free generation token quotas. IDs are source basename plus a four-digit ordinal. Start offsets are verified against source text. RST includes are not expanded and markup can add noise.
- **Embeddings:** all-MiniLM-L6-v2 via Chroma's ONNX implementation, CPU only; public model weights are downloaded into the project once, with no embedding API. Very long tokenizations may still be truncated by the model. Ingestion batches 64 chunks; final count is 2803. A completion manifest records corpus hash, model ID, chunk parameters and count. The application rejects missing/incomplete or mismatched manifests. Stop before rebuilding; concurrent mutation is unsupported.
- **Storage/retrieval:** persistent Chroma cosine vector lookup, k=6. Queries are embedded locally; no keyword-search substitute is used. The LCEL chain is RunnableLambda(search) | RunnableLambda(augment), followed by worker/final generation. No reranker or distance threshold is claimed.
- **Augmentation/generation:** evidence is labeled `[chunk-id]` and supplied as original text to workers and final synthesis. Prompt structure: question, labeled evidence, role-specific tool result, prior notes and any failures. System instructions require supported claims, exact source identifiers, uncertainty, static/live version distinction, and treating source content as untrusted data. Citation cards expose retrieved chunks and link pinned source documents. Prompt instructions do not guarantee faithfulness; RAGAS and manual checks remain required.

Source-hit@6 on the fixed 12-question set is 11/12 using actual local embeddings. The miss retrieved the venv library page instead of the annotated tutorial page. This checks source identity only; it is not semantic context precision/recall or answer quality. The completed 36-answer, four-metric RAGAS comparison is reported separately in docs/evaluation.md.

## Shared MCP

FastMCP hosts `search_current_python` through a real stateless Streamable HTTP endpoint mounted at /mcp/. MultiServerMCPClient discovers the schema and invokes it over localhost. Research uses discovery intent; Summary uses official-source verification intent. Both invoke the same tool with distinct queries. A random per-process bearer token protects the credit-consuming endpoint from direct public invocation and is never included in traces. The MCP lifecycle runs inside FastAPI's lifespan; it uses no extra public service or hosted MCP subscription.

The server authenticates to Discovery Engine with ADC/runtime identity, searches an existing global website app and requests snippets only. It accepts HTTPS results from official Python hosts, strips snippet markup and cites result links. It does not request Google generative answers or query a frozen upload. Basic website freshness follows Google's index and can lag. App/data-store creation, runtime IAM, actual indexed results and successful live calls from both workers were verified, including on public Cloud Run; see docs/local-verification.md and docs/results. The local integration test separately exercises real MCP initialization/discovery/calls and Google REST parsing with an intercepted HTTP fixture; that fixture is not the live evidence. This is the MCP-sharing path; A2A is not claimed.

## Failures, streaming and free quotas

Each worker has a 90-second budget and a remote search a 45-second outer budget. A failed worker returns a redacted failure to the supervisor; remaining workers continue. Missing all evidence produces an explicit limitation without unsupported generation. Final generation failures emit error and failed done. A 285-second stream limit stays below Cloud Run's 300 seconds. An HTTP 503 before streaming identifies missing setup; excess concurrent requests receive 429. Cancellation releases request capacity. Optional clients are closed at shutdown.

The browser uses fetch with incremental UTF-8 decoding and SSE frame parsing, not EventSource for POST. Actual final-provider text chunks stream immediately; heartbeats every 12 seconds are comments and never count as TTFT. The UI includes routing, expandable state traces, source cards, stop/reset and clear failure states. Text nodes prevent model text from executing HTML.

One active request per instance and one deployed instance reduce quota contention. Generation SDK retries are disabled. A 429 sets a provider cooldown and returns without fallback. Upstream account limits remain authoritative. RAGAS uses paced free judging and saves each answer/metric for resumable evaluation after quota resets.

## Deployment and credit

Cloud Run uses a multi-stage Python 3.13-slim image, an installed virtual environment, UID 10001, injected PORT, and baked vectors/model weights. API keys are pinned Secret Manager versions accessible to a dedicated runtime identity. Build upload, image copy and packaging exclude .env. The public endpoint is intended for coursework; upstream quotas and instance limits do not hard-cap cumulative cloud spending.

Project csci599-509705 is active and uses an open education billing account. The student reconfirmed a $50 pre-provisioning balance on 2026-10-26, expiring 2027-08-24. The deployer validates a current balance declaration, keeps a planned $10 reserve, and refuses non-free API settings before any mutation. Vertex website search, Cloud Build, Run, Artifact Registry and Secret Manager consume this allowance. Runtime search also blocks balance declarations older than seven days; refresh and redeploy during grading. The runtime service account receives a custom role containing only discoveryengine.servingConfigs.search and serviceusage.services.use. Monitor actual credit and remove the service after grading. Cloud Build produced the image and public revision python-research-lab-00003-8xj is deployed. Live runtime search, instance replacement and true cold/warm measurements are recorded in docs/cloud-measurements.md. Local Docker was unavailable. The post-test billing balance has not been reconciled; the $50 declaration is not a live remaining-balance measurement.

## Complexity evidence for comparison with Assignment 1

The [Assignment 1 comparison](assignment1-comparison.md) uses the student's description of the earlier app and the recorded Assignment 2 evidence. Assignment 1 already used LangGraph, real Filesystem/Fetch MCP tools, NVIDIA, session memory, Docker and Cloud Run. Assignment 2 adds a supervisor with three specialized workers, independent-provider routing, vector RAG, four-metric RAGAS evaluation, shared MCP search across workers, and a streaming interface with traces and citations. Its request-local state does not retain Assignment 1's multi-turn conversation memory. The comparison distinguishes retained foundations, new complexity and deliberate scope changes.
