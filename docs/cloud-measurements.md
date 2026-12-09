# Verified Cloud Run measurements — 2026-10-26

Public URL: https://python-research-lab-qvspnzyesq-uw.a.run.app . Revision: python-research-lab-00002-4w2. One CPU, 1Gi, request-based billing, concurrency one, max one instance, min zero.

| Phase | n | Client TTFT seconds | Client total seconds |
|---|---:|---:|---:|
| Verified cold | 1 | 26.49 | 28.08 |
| Warm mean | 5 | 3.58 | 5.16 |

Raw client measurements: docs/results/cloud-cold-20261027T040551Z.json and docs/results/cloud-warm-20261027T040641Z.json. Startup evidence: docs/results/cloud-run-startup-logs.json.

The cold request began at 2026-10-27T04:05:23.398881+00:00. The AUTOSCALING startup log occurred at 2026-10-27T04:05:24.104053Z inside that request, with a different instance ID from deployment startup. This verifies a real replacement instance rather than labeling the first laptop request cold. The replacement successfully queried the baked vector index; no conversation memory is claimed.

Both phases use the same TaskGroup question. Client TTFT starts at the first token event, not a heartbeat. These small samples include network and provider variability; they do not establish production latency guarantees. Five consecutive warm requests succeeded.

## Gross price estimate, separate from actual credit consumption

With one CPU/1Gi, using client total time as a rough active-allocation proxy gives CPU+memory+request estimates before free allowances of:

- Cold query: about $0.000744.
- Warm query: about $0.000137.

This approximation is not a bill: client transport differs from billable server allocation, and builds, registry/source storage, secrets, logs and egress are additional. Cloud free allocations may apply at billing-account level. Generation uses the operator-confirmed free accounts. A live-information turn adds two Vertex website search requests: $0.008 gross at $4/1000 before any eligible free allocation and course credit. Static TaskGroup benchmarks do not use live search.

The student reconfirmed $50 course credit before provisioning on 2026-10-26. Current balance after these tests has not been reconciled with the Billing console; no exact zero-cost or remaining-dollar claim is made.

Official list prices checked 2026-10-26: [Cloud Run](https://cloud.google.com/run/pricing), [Agent/Vertex Search](https://cloud.google.com/generative-ai-app-builder/pricing).
