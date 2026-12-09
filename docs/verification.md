# Finish and verify

Completed locally:

- [x] 40 full corpus documents downloaded with license and SHA256 manifest.
- [x] Actual local ONNX embeddings and Chroma index built: 2803 chunks, 800 characters/120 overlap.
- [x] Fixed retrieval source-hit check recorded: 11/12 at k=6; no RAGAS substitution claimed.
- [x] Cloudflare/NVIDIA free-tier adapters, fixed endpoints, per-call free checks and no paid fallback implemented.
- [x] Supervisor, three distinct worker tools/prompts, streaming UI, traces, citations and error handling implemented.
- [x] Supplied project and education billing account verified read-only; $50 credit and 2027-08-24 expiry supplied by the student.

Before live work:

- [x] Create the free accounts in account-setup.md and fill the private .env keys/tier declarations. Do not upgrade or attach a payment method.
- [x] Configure the course-project global website app, basic website indexing, local ADC/gcloud authentication and credit declarations as documented. Confirm actual current snippets and course-credit coverage.
- [x] Start Uvicorn, then run python -m scripts.check_access. Verify both providers/models and actual shared internal MCP and Vertex website search traffic; keep redacted evidence in docs/results.
- [x] Run local tests and the JS SSE parser check on the final source.
- [x] Compare complexity with Assignment 1 using the student's detailed description; see docs/assignment1-comparison.md for retained foundations, additions and scope changes.

Functional/quality checks:

- [x] Test RAG, code, comparison and current-release questions. Inspect actual supporting text and generated citations.
- [x] Verify the current-release trace contains the same search_current_python MCP tool invoked separately by Research and Summary with different intent.
- [x] Ask at least three unrehearsed questions plus an out-of-domain question. Check uncertainty on weak evidence.
- [x] Test worker/key/quota failure in an isolated local configuration, restore settings, and verify remaining workers or clear terminal failure.
- [x] Stop a browser request and submit again; capacity was released. Separate request state is also covered by concurrent unit tests.
- [x] Review all fixed references against their listed sources.
- [x] Run python -m src.eval.ragas_eval --compare, resuming the exact output file after quota resets if needed. Confirm all three modes and four metrics completed. Inspect raw answers and scores for judge bias/errors.

Deploy only after the above:

- [x] Record the student's reconfirmed $50 pre-provisioning balance on 2026-10-26 and valid expiry in the deployment declaration; post-test billing reconciliation remains separate.
- [x] Build/run locally if Docker is available, or inspect successful Cloud Build evidence. Docker was unavailable during prior verification.
- [x] Run scripts/deploy.py; verify IAM and public grader access. Do not attach personal billing to resolve a credit/permissions problem.
- [x] Test the public URL without authentication for RAG, code, comparison and live/current queries; additional unrehearsed/out-of-domain checks are saved locally.
- [x] Establish a true cold instance through Cloud Run startup logs and measure one cold request separately from five warm requests. Retain free-quota waits in end-to-end latency.
- [x] Append actual cloud benchmarks, provider comparison and gross cost estimates to docs/evaluation.md.
- [ ] Reconcile actual remaining credit/charges in the Billing console; no exact bill is claimed.
- [x] Verify independent queries still work after instance replacement using the same baked index; no conversation memory is promised.

Submission:

- [x] Personalize PROCESS_LOG.md using the student-provided reflection, keeping four sections and 200-300 words; student should read the final wording before submission.
- [ ] Confirm the actual Brightspace deadline.
- [x] Regenerate/inspect the source zip with scripts/package.py. Keep real result files; exclude credentials, weights and vectors.
- [ ] Submit the actual public Cloud Run URL and source archive yourself.
- [ ] Monitor remaining credit and refresh runtime declarations at least weekly through grading and remove the service when it is no longer needed.

Completed: live public app, two providers, two-agent MCP, all 36 scored answers, reference/citation review, failure recovery, browser Stop/retry, and verified cold/warm measurements. Remaining student steps are final review, deadline confirmation, billing reconciliation, submission and keeping the service available for grading.
