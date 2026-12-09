# Assignment requirement coverage

The implementation preserves the public assignment requirements while replacing the three previously proposed services. Recorded evidence supports each category below; grading remains the instructor's assessment.

| Criterion | Implementation | Recorded evidence |
|---|---|---|
| Agent architecture — 25% | LangGraph supervisor; Research, Code, Summary; distinct prompts/tools; request-local state; worker failure recovery | Live unrehearsed answers and isolated worker-failure recovery; [Assignment 1 comparison](assignment1-comparison.md) based on the student's description |
| Retrieval/evaluation — 20% | Actual Chroma + local embeddings + augmentation + cited generation; four-metric RAGAS runner | All 36 fixed-set answers scored on four metrics; source/reference/citation audit; see evaluation.md and docs/results |
| Multi-provider use — 15% | Independent Cloudflare and NVIDIA generation; conditional routing with visible rationale | Both free endpoints verified live; matched-question quality, latency and usage comparison |
| UI/backend — 15% | FastAPI, vanilla HTML, SSE tokens, agent/model traces and source cards | Public usable answers, browser Stop/retry, stream parser checks and citation checks |
| Cloud Run — 15% | Nonroot image, baked index/weights, dedicated identity, public deployment | Public URL in README; Cloud Build, runtime search permissions, instance replacement and startup-log-verified cold/warm measurements |
| MCP sharing / A2A — 10% | Actual FastMCP Streamable HTTP search_current_python tool, independently invoked by Research and Summary | Successful live traces from both distinct worker contexts; MCP-sharing path, without claiming A2A protocol implementation |
| Process log | Four sections, 284 words, personalized with the student's reflection | PROCESS_LOG.md; student should review the final wording before submission |

The assignment permits Vertex AI Search for live domain retrieval. The configured basic website app searches externally updated official Python sources and requests snippets without Google generative answers. Basic website freshness follows Google's index and can lag. This is separate from the pinned vector corpus.

Two independent generation accounts are configured and verified. No Gemini, Groq or Tavily account is needed by this implementation. Generation uses confirmed free access; cloud search, hosting and associated resources use the supplied course GCP credit. The post-test remaining balance still requires Billing console reconciliation. See evaluation.md for measured results, bias and limitations; no category relies solely on mocks.
