"""Live RAGAS evaluation using free-tier generation/judging and local embeddings."""
import argparse
import asyncio
import hashlib
import importlib.metadata
import json
import math
import os
import statistics
from datetime import datetime, timezone
from pathlib import Path
from src.config import ROOT, Settings
from ragas.metrics.collections import Faithfulness, AnswerRelevancy, ContextPrecision, ContextRecall
from src.cost_policy import configuration_issues
from src.eval.free_judge import FreeJudge, LocalRagasEmbeddings
from src.graph import Engine
from src.providers import Providers
from src.rag.retriever import Retriever
from src.tools import LiveTools


def validate_resume(report, fingerprint):
    if report.get('fingerprint')!=fingerprint:
        raise ValueError('Resume inputs differ: model IDs, corpus, chunking, retrieval k, questions and modes must match')

async def evaluate(limit=None, compare=False, resume=None):
    cfg=Settings()
    issues=configuration_issues(cfg)
    if issues:raise SystemExit('Free-account setup needed: '+'; '.join(issues))
    all_questions=json.loads((ROOT/'data/eval_questions.json').read_text())
    questions=all_questions[:limit]
    full_fixed_set=len(questions)==len(all_questions)
    modes=['routed','cloudflare','nvidia'] if compare else ['routed']
    folder=ROOT/'docs/results';folder.mkdir(parents=True,exist_ok=True)
    timestamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    fingerprint={'models':{'cloudflare':cfg.cloudflare_model,'nvidia':cfg.nvidia_model,'judge':cfg.nvidia_model,'embedding':cfg.embedding_model},
        'corpus_sha256':hashlib.sha256((ROOT/'data/manifest.json').read_bytes()).hexdigest(),
        'index_manifest_sha256':hashlib.sha256((ROOT/cfg.index_dir/'manifest.json').read_bytes()).hexdigest(),
        'question_sha256':hashlib.sha256(json.dumps(questions,sort_keys=True).encode()).hexdigest(),
        'modes':modes,'retrieval_k':cfg.k,
        'implementation_sha256':hashlib.sha256(b''.join((Path(__file__).resolve().parents[1]/name).read_bytes() for name in ['graph.py','routing.py','providers.py','eval/free_judge.py'])).hexdigest()}
    raw_path=Path(resume).resolve() if resume else folder/f'evaluation-{timestamp}.json'
    if not raw_path.is_relative_to(folder.resolve()):raise ValueError('Resume file must be under docs/results')
    if resume:
        report=json.loads(raw_path.read_text());validate_resume(report,fingerprint)
        timestamp=report['timestamp_utc']
    else:
        report={'timestamp_utc':timestamp,'fingerprint':fingerprint,**fingerprint,
                'versions':{p:importlib.metadata.version(p) for p in ['ragas','langgraph','chromadb']},
                'rows':[],'judge_calls':0,'complete':False,
                'evaluation_scope':'full_fixed_set' if full_fixed_set else 'smoke_subset',
                'latency_scope':'local engine; excludes app service initialization; not Cloud Run cold start'}
    engine=Engine(Retriever(cfg),Providers(cfg),LiveTools())
    interval=float(os.getenv('RAGAS_JUDGE_INTERVAL_SECONDS','8'))
    if interval<2:raise ValueError('Judge interval must be at least two seconds')
    judge=FreeJudge(cfg.nvidia_model,interval=interval);embeddings=LocalRagasEmbeddings(cfg.embedding_model)
    scorers={'faithfulness':Faithfulness(llm=judge),
        'answer_relevance':AnswerRelevancy(llm=judge,embeddings=embeddings),
        'context_precision':ContextPrecision(llm=judge),'context_recall':ContextRecall(llm=judge)}
    by_key={(r['mode'],r['id']):r for r in report['rows']}
    report.setdefault('invocations',[]).append(datetime.now(timezone.utc).isoformat())
    report.setdefault('judge_pacing',[]).append({'started_at_utc':datetime.now(timezone.utc).isoformat(),'interval_seconds':interval})
    previous_judge_calls=report['judge_calls'];generation_count=0
    def save():
        report['judge_calls']=previous_judge_calls+judge.call_count
        raw_path.write_text(json.dumps(report,indent=2,allow_nan=False))
    try:
        for mode in modes:
            for index,question in enumerate(questions):
                row=by_key.get((mode,question['id']))
                if row and row.get('status')=='complete':continue
                print(f'{mode}: {question["id"]}',flush=True)
                if row is None:
                    traces=[];done=None
                    async for event in engine.stream(question['question'],None if mode=='routed' else mode):
                        if event['event']=='trace':traces.append(event['data'])
                        if event['event']=='done':done=event['data']
                    if not done or done['status']!='ok':
                        raise RuntimeError('Answer did not finish successfully; do not score a failed/degraded run')
                    row={**question,'mode':mode,'metrics':{},'run':done,'traces':traces,'status':'scoring',
                        'phase':'first_in_process' if generation_count==0 else ('first_in_mode' if index==0 else 'warm')}
                    generation_count+=1;report['rows'].append(row);by_key[(mode,question['id'])]=row;save()
                inputs={'user_input':row['question'],'response':row['run']['answer'],
                        'retrieved_contexts':row['run']['retrieved_contexts'],'reference':row['reference']}
                for name,metric in scorers.items():
                    if name in row['metrics']:continue
                    import inspect
                    args={k:v for k,v in inputs.items() if k in inspect.signature(metric.ascore).parameters}
                    score=await metric.ascore(**args);value=float(score.value)
                    if not math.isfinite(value):raise ValueError('Metric was not finite')
                    row['metrics'][name]=value;save()
                row['status']='complete';save()
        report['complete']=True
    finally:
        save();await judge.aclose();await engine.providers.aclose()
    lines=['# Evaluation report' if full_fixed_set else '# Smoke evaluation report — not the full fixed set','',f'Live run UTC: {timestamp}. Raw evidence: `{raw_path.relative_to(ROOT)}`.',
        '',f'Corpus: 40 CPython v3.13.0 documents; k={cfg.k}; judge={cfg.nvidia_model}.',
        '', 'Reference answers in data/eval_questions.json were drafted during assisted development. Review them against the listed sources before interpreting these scores.',
        '', '| Mode | n | Faithfulness | Answer relevance | Context precision | Context recall |',
        '|---|---:|---:|---:|---:|---:|']
    for mode in modes:
        rows=[r for r in report['rows'] if r['mode']==mode]
        means=[statistics.mean(r['metrics'][m] for r in rows) for m in scorers]
        lines.append(f'| {mode} | {len(rows)} | '+' | '.join(f'{n:.4f}' for n in means)+' |')
    lines+=['','## Per-question measurements','',
        'Engine timings below are local measurements. First-in-process/mode is separated from warm measurements and is not a verified Cloud Run cold start. Retrieval includes query embedding and vector lookup; LLM time sums worker and final generation calls.',
        '', '| Mode | Question | Phase | Retrieval ms | LLM ms | TTFT ms | Total ms | API USD under Free plan |',
        '|---|---|---|---:|---:|---:|---:|---:|']
    for row in report['rows']:
        m=row['run']['metrics']
        lines.append(f'| {row["mode"]} | {row["id"]} | {row["phase"]} | {m["retrieval_ms"]:.1f} | {m["llm_ms"]:.1f} | {m["ttft_ms"]:.1f} | {m["total_ms"]:.1f} | {m["estimated_generation_usd"]:.6f}{" (partial usage)" if not m.get("generation_cost_complete",False) else ""} |')
    lines+=['','## Warm measurements by mode','', '| Mode | Warm n | Mean TTFT ms | Mean total ms |','|---|---:|---:|---:|']
    for mode in modes:
        rows=[r for r in report['rows'] if r['mode']==mode and r['phase']=='warm']
        if rows:
            lines.append(f'| {mode} | {len(rows)} | {statistics.mean(r["run"]["metrics"]["ttft_ms"] for r in rows):.1f} | {statistics.mean(r["run"]["metrics"]["total_ms"] for r in rows):.1f} |')
    lines+=['','## Interpretation and limits','',
        'The routed mode measures the application policy. Forced-provider modes apply the same questions and retrieval settings to each provider for a matched comparison. Scores remain stochastic and depend on an NVIDIA judge; manually inspect errors and provider bias.',
        '', 'Generation API cost is zero only under the operator-confirmed free plans. Token usage is recorded independently; there is no assumed dollar saving between the two free APIs. Embeddings run locally; the judge also uses the verified free plan. Cloud Run, image builds/storage, and secrets consume course GCP credit and must be accounted for separately. Vertex website search consumes course GCP credit. Reconcile those with dashboards; missing usage is flagged in raw call records. Never present this estimate as a complete bill.',
        '', '## Cloud Run measurements','',
        'Run scripts/benchmark.py against the deployed URL in separate cold and warm phases. Attach the JSON files and add verified cold/warm figures here. Local results do not establish deployment performance.',
        '', '## Live MCP sharing','',
        'Separately exercise the current-release query in docs/verification.md and save traces proving search_current_python calls by both Research and Summary. Static RAG evaluation intentionally excludes volatile current-event answers.']
    report_path=ROOT/'docs/evaluation.md' if full_fixed_set else folder/f'smoke-report-{timestamp}.md'
    report_path.write_text('\n'.join(lines)+'\n')
    print('Wrote '+str(report_path.relative_to(ROOT))+' and '+str(raw_path.relative_to(ROOT)))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--limit',type=int);p.add_argument('--compare',action='store_true')
    p.add_argument('--resume',help='Exact docs/results/evaluation-...json file from an interrupted run')
    a=p.parse_args()
    if a.limit is not None and a.limit<1:p.error('--limit must be positive')
    try:asyncio.run(evaluate(a.limit,a.compare,a.resume))
    except Exception as exc:
        raise SystemExit('Evaluation stopped: '+type(exc).__name__+'. Completed answers/metrics were preserved; resume after free quota resets. No paid fallback.') from None
