# Process log

## AI tools used

Codex helped interpret the assignment and implement the LangGraph supervisor, workers, retrieval pipeline, streaming interface, provider adapters, tests, evaluation runner and deployment scripts. Official documentation informed service choices. AI-generated code and reference answers required verification through local tests, real API requests and manual inspection of answers and citations.

## Development narrative

Research, Code and Summary have distinct prompts and tools. The supervisor selects workers from the question and records completed or failed attempts. To avoid personal spending, embeddings and Chroma run locally, generation uses Cloudflare and NVIDIA free access, and website search and hosting use course GCP credit. An internal MCP server exposes live Python website search to two workers. NVIDIA handles final evidence synthesis because manual review found that the smaller model sometimes omitted citations.

## Verification narrative

Thirty-seven local tests cover orchestration, failure recovery, request isolation, vector retrieval, stream parsing, access guards and cloud setup reuse. Real requests verified both generation providers and shared MCP calls from Research and Summary. Cloud Build produced the container, and public Cloud Run checks verified runtime search access. A full 36-answer evaluation calculated all four RAGAS metrics, with separately verified cold and warm cloud measurements. Raw scores and traces are retained, rather than substituting the earlier source-hit metric for answer quality.

## What I learned

I learned about A2A and MCP connections. I created API keys and tested connections by sending requests and following agent interactions. This project demonstrates MCP tool sharing and LangGraph delegation; it does not implement a separate A2A protocol. The setup also showed why account IDs, valid keys and current model availability must be checked with actual requests instead of assuming earlier instructions still work.
