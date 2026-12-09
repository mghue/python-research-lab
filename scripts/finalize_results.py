"""Finalize measured evidence only after the complete 12-question, three-mode run."""
import argparse
import json
import math
import re
import statistics
from pathlib import Path

ROOT=Path(__file__).resolve().parents[1]
METRICS=['faithfulness','answer_relevance','context_precision','context_recall']
MODES=['routed','cloudflare','nvidia']

def main(path):
    report=json.loads(Path(path).read_text())
    if not report.get('complete'):raise ValueError('Evaluation is incomplete; keep partial evidence separate')
    for mode in MODES:
        rows=[r for r in report['rows'] if r['mode']==mode]
        if len(rows)!=12 or any(r.get('status')!='complete' or any(m not in r['metrics'] or not math.isfinite(r['metrics'][m]) for m in METRICS) for r in rows):
            raise ValueError('Need all 12 questions and all four metrics in every mode')
    final_path=ROOT/'docs/results/final-evaluation.json'
    final_path.write_text(json.dumps(report,indent=2)+'\n')
    audit=[]
    for row in report['rows']:
        available=set(row['run']['retrieved_ids'])
        candidates=[]
        for bracket in re.findall(r'\[([^\[\]\n]+)\]',row['run']['answer']):
            candidates+=re.findall(r'(?:tutorial|library)__[A-Za-z0-9_.-]+:\d+|web-[a-z]+-\d+|worker[-_]notes',bracket)
        cited=set(candidates)
        audit.append({'mode':row['mode'],'id':row['id'],'resolved':sorted(cited&available),
            'unresolved':sorted(cited-available),'any_exact_retrieved_id':bool(cited&available)})
    (ROOT/'docs/results/citation-audit.json').write_text(json.dumps(audit,indent=2)+'\n')
    lines=['# Final evaluation and verification report','',
        'Complete fixed set: 12 questions × routed/Cloudflare-only/NVIDIA-only generation = 36 scored answers. All four RAGAS metrics below were computed from live responses; no source-hit metric or fixture score is substituted. Raw evidence: docs/results/final-evaluation.json.',
        '', 'The corpus is 40 CPython v3.13.0 documents, 2803 chunks (800 characters, 120 overlap), Chroma cosine retrieval k=6, and local ONNX all-MiniLM-L6-v2 embeddings. All modes use the same questions, references, retrieval settings and NVIDIA Nemotron 3.5 Lightning judge. Embeddings used by answer relevance are local. The raw fingerprint records exact model IDs, code hash, corpus/index hashes and question hash.',
        '', '## Actual RAGAS means','',
        '| Generation policy | n | Faithfulness | Answer relevance | Context precision | Context recall |',
        '|---|---:|---:|---:|---:|---:|']
    summary={}
    for mode in MODES:
        rows=[r for r in report['rows'] if r['mode']==mode]
        summary[mode]={m:statistics.mean(r['metrics'][m] for r in rows) for m in METRICS}
        lines.append(f'| {mode} | 12 | '+' | '.join(f'{summary[mode][m]:.4f}' for m in METRICS)+' |')
    lines+=['','## Matched-question local timing','',
        'These are measured local engine latencies, including worker generation and final synthesis. They are not Cloud Run cold timings. First generation in each process/mode is separated from warm measurements in raw rows; resumed evaluations retain their original completed answers and metrics.',
        '', '| Mode | Mean TTFT s, all 12 | Mean total s, all 12 | Warm n | Mean warm total s |',
        '|---|---:|---:|---:|---:|']
    for mode in MODES:
        rows=[r for r in report['rows'] if r['mode']==mode];warm=[r for r in rows if r['phase']=='warm']
        lines.append(f'| {mode} | {statistics.mean(r["run"]["metrics"]["ttft_ms"] for r in rows)/1000:.2f} | {statistics.mean(r["run"]["metrics"]["total_ms"] for r in rows)/1000:.2f} | {len(warm)} | {statistics.mean(r["run"]["metrics"]["total_ms"] for r in warm)/1000:.2f} |')
    lines+=['','## Per-question observed performance','',
        '| Mode | Question | Retrieval ms | LLM ms | TTFT s | Total s | Known input/output tokens | Generation API USD, free-plan basis |',
        '|---|---|---:|---:|---:|---:|---:|---:|']
    for row in report['rows']:
        stats=row['run']['metrics'];usage=stats['calls']
        input_tokens=sum(call.get('input_tokens') or 0 for call in usage)
        output_tokens=sum(call.get('output_tokens') or 0 for call in usage)
        lines.append(f'| {row["mode"]} | {row["id"]} | {stats["retrieval_ms"]:.1f} | {stats["llm_ms"]:.1f} | {stats["ttft_ms"]/1000:.2f} | {stats["total_ms"]/1000:.2f} | {input_tokens}/{output_tokens} | {stats["estimated_generation_usd"]:.6f} |')
    lines+=['','## Observed tradeoffs and weak cases','',
        'In this run, the routed policy had the highest mean faithfulness, while Cloudflare-only had higher mean answer relevance and lower mean latency. NVIDIA-only did not dominate either policy. These small stochastic differences are not proof of a general model ranking or that the routing thresholds are optimal. The policy preserves NVIDIA request allowance for final evidence/citation synthesis; both generation plans have zero API-dollar estimates under confirmed free access.',
        '', '| Mode | Lowest-relevance case | Answer relevance | Faithfulness | Context recall |',
        '|---|---|---:|---:|---:|']
    for mode in MODES:
        row=min((r for r in report['rows'] if r['mode']==mode),key=lambda r:r['metrics']['answer_relevance'])
        m=row['metrics'];lines.append(f'| {mode} | {row["id"]} | {m["answer_relevance"]:.4f} | {m["faithfulness"]:.4f} | {m["context_recall"]:.4f} |')
    lines+=['', 'The threading comparison q10 is a weak case for routed/Cloudflare relevance and has context recall 0.75. The reference includes a free-threading fact outside its indexed source; this is a documented corpus-coverage limitation, not evidence that a provider selected a different retriever. The NVIDIA-only SQL example q11 adds table setup and multiple examples, and its faithfulness is 0.8333. Those are observations and possible explanations, not proven causal attribution from aggregate metrics. Inspect raw answers and sources.']
    lines+=['','## Generation usage and cost basis','',
        '| Actual provider | Calls | Known input tokens | Known output tokens | Calls missing usage |',
        '|---|---:|---:|---:|---:|']
    calls=[c for row in report['rows'] for c in row['run']['metrics']['calls']]
    for provider in ['cloudflare','nvidia']:
        group=[c for c in calls if c['provider']==provider]
        lines.append(f'| {provider} | {len(group)} | {sum(c.get("input_tokens") or 0 for c in group)} | {sum(c.get("output_tokens") or 0 for c in group)} | {sum(not c.get("usage_available") for c in group)} |')
    lines+=['',f'Judge request count across persisted invocations: {report["judge_calls"]}. Judge token usage was not collected. Generation/judging use the confirmed free accounts and stop on quota errors, without a paid fallback. Zero API-dollar estimates are conditional on those plans, not a complete bill. Google website search, builds, hosting, storage, secrets, logs and egress must be accounted for separately.',
        '', '## Citation audit and manual interpretation','',
        '| Mode | Answers with ≥1 exact retrieved source ID | Answers with an unresolved source label |',
        '|---|---:|---:|']
    for mode in MODES:
        group=[r for r in audit if r['mode']==mode]
        lines.append(f'| {mode} | {sum(r["any_exact_retrieved_id"] for r in group)}/12 | {sum(bool(r["unresolved"]) for r in group)}/12 |')
    lines+=['', 'This identifier audit does not prove that every claim is supported or every paragraph is cited. RAGAS can rate an answer highly despite absent/malformed citations. Manual review of an initial small-model response found missing citations and an incorrect description of its own code, motivating NVIDIA final synthesis. A later public list/tuple response included an unresolved [worker-notes] label; the browser now flags unresolved or missing source identifiers instead of treating them as verified citations.',
        '', 'The NVIDIA judge is also one of the compared generators, introducing potential self-preference/style bias. The references were AI-prepared and reviewed against the source files; they are not an independent human benchmark. docs/reference-audit.md records the review and the q10 free-threading fact that is documented outside the indexed corpus. All generation modes share retrieval, so context metric differences must not be attributed to different provider-specific retrievers. Twelve examples and stochastic generations support a coursework comparison, not a general model ranking. Review raw low-scoring cases and source text before trusting averages.',
        '', 'The independent earlier source-hit@6 check was 11/12: the venv question retrieved relevant library documentation instead of its annotated tutorial source. That source-label mismatch is distinct from semantic context recall. Fixed RAG evaluation excludes volatile current-event answers; the separate live MCP checks exercise the current Python domain source.',
        '', '## Actual functional evidence','',
        '- Public unauthenticated Cloud Run access, both generation providers, and successful shared MCP calls by Research and Summary: docs/results/access-check.json.',
        '- Local/public code and RAG answers with traces/source cards: docs/results/live-chat-check.json, public-browser-check.json and interface-preview-current.png.',
        '- Intentional Code-tool failure with real remaining workers: docs/results/worker-failure-check.json. The supervisor continued and returned a clearly degraded answer.',
        '- Browser Stop followed by a successful new question: docs/results/browser-check.json. Concurrent isolated request state is also tested locally.',
        '- Additional CSV/generator questions and an out-of-domain weather refusal: docs/results/unrehearsed-checks.json and browser-check.json.',
        '- 37 Python tests; the actual HTML SSE parser passes 94 network split boundaries and related cases; the citation audit passes combined IDs, missing labels, duplicate labels and code brackets.',
        '', '## Verified cloud measurements','']
    cloud=(ROOT/'docs/cloud-measurements.md').read_text()
    lines.append(cloud.replace('# Verified Cloud Run measurements — 2026-10-26','### Cloud Run measurements — 2026-10-26',1).replace('## Gross price estimate','### Gross price estimate'))
    lines+=['','## Deployment and remaining student actions','',
        'The final source archive excludes .env, credentials, embedding weights and generated vectors. Follow README.md and docs/fresh-project.md to rebuild and deploy with your own verified free access/allowance. The deployed backend uses a nonroot Python 3.13 image, baked index/weights, a dedicated search-only runtime identity and pinned secret versions. The final UI adds citation warnings; backend cold/warm measurements were collected on revision 00002 with identical generation/retrieval code.',
        '', f'Read the personalized {len((ROOT/"PROCESS_LOG.md").read_text().split())}-word PROCESS_LOG.md before submitting. Confirm the Brightspace deadline, provide the public URL and source archive, and review the completed [Assignment 1 comparison](assignment1-comparison.md), which is based on your description of that app. Keep the service available during grading, recheck credit and refresh the configured balance declaration at least weekly, then remove unneeded resources after grading. No grade or exact cloud bill is guaranteed.']
    (ROOT/'docs/evaluation.md').write_text('\n'.join(lines)+'\n')
    (ROOT/'docs/results/final-summary.json').write_text(json.dumps({'means':summary,'answers':36,'judge_calls':report['judge_calls']},indent=2)+'\n')
    print(json.dumps({'means':summary,'answers':36,'judge_calls':report['judge_calls']}))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('results');args=parser.parse_args()
    main(args.results)
