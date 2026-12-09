# Cost and access

| Component | Basis | Limit |
|---|---|---|
| Cloudflare Llama 3.1 8B FP8 Fast | Workers AI Free | Published 10,000 neurons/day; do not upgrade to Paid |
| NVIDIA Nemotron 3.5 Lightning 30B A3B | Hosted Free Endpoint | Verify actual account quota/expiry; no unlimited allowance assumed |
| RAGAS judge | Same NVIDIA free endpoint | Paced calls, persisted/resumable results |
| ONNX embeddings / Chroma / application | Local software and CPU | Weight download once; no embedding/vector API |
| Vertex website search | Course GCP credit | Two searches per live turn; no generative answers |
| Cloud Run/builds/registry/secrets | Course GCP credit | Monitor actual balance and keep planned reserve |

Generation clients validate explicit Free declarations and exact models before each request, use fixed provider domains and disable retries/failure fallback. SDK usage records input/output tokens when available; absent usage is marked unknown. Zero generation dollars is conditional on actual free accounts and is not a complete measured bill. Cloudflare neurons cannot be equated directly with token counts; reconcile its dashboard separately. NVIDIA actual limits must be checked in the account.

Routing assigns bounded lookups to the smaller Cloudflare Llama model and code, final evidence/citation synthesis and long evidence to NVIDIA Nemotron. This is a capability/quota hypothesis requiring the matched-question comparison, not an established quality winner or dollar-saving claim between free accounts. One active request per instance and 429 cooldown reduce contention. They do not create a distributed account-wide quota guarantee.

Search requests only snippets through the Discovery Engine API, authenticated using ADC/runtime identity. Website content remains externally updated. Source freshness can lag Google's index. Enterprise website search costs must be included in the same course allowance as hosting, builds, registry and secrets; no search-only free tier is assumed here.

Student evidence showed $50 remaining on 2026-10-15, expiring 2027-08-24. Current consumption has not been measured. The deployer requires a current-day balance and $10–50 remaining. Runtime search blocks expired credit or declarations older than seven days. Refresh/redeploy through grading. These are operator declarations, not billing telemetry or a hard dollar cap. Monitor the console; do not attach personal billing.

For final reporting record generation tokens, Cloudflare neuron usage, NVIDIA and judge call counts, actual Vertex requests and total course-credit consumption, including idle storage. A three-mode evaluation can span free quota reset windows; resume instead of buying capacity.

Official sources checked 2026-10-18: [Cloudflare](https://developers.cloudflare.com/workers-ai/platform/pricing/), [NVIDIA](https://build.nvidia.com/nvidia/nemotron-3.5-lightning-30b-a3b?nim=hosted), [Vertex website setup](https://cloud.google.com/generative-ai-app-builder/docs/create-data-store-es).

Verified cold/warm measurements and per-query gross price estimates are in docs/cloud-measurements.md. Before allowances, two Enterprise website searches cost $0.008 at the current list price. Actual remaining credit after builds/tests has not been reconciled; the $50 figure is the student's pre-provisioning check, not a live balance.
