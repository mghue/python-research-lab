"""No-API retrieval evaluation: source-ID hit@k, not a RAGAS metric."""
import asyncio
import json
import statistics
import time
from datetime import datetime,timezone
from src.config import ROOT,Settings
from src.rag.retriever import Retriever

async def main():
    cfg=Settings();retriever=Retriever(cfg);rows=[]
    for i,row in enumerate(json.loads((ROOT/'data/eval_questions.json').read_text())):
        started=time.perf_counter();result=await retriever.retrieve(row['question'])
        sources=[c['source'] for c in result['chunks']]
        rows.append({'id':row['id'],'question':row['question'],'expected_source':row['reference_source'],
            'expected_source_in_top_k':row['reference_source'] in sources,
            'retrieved_ids':[c['id'] for c in result['chunks']], 'retrieved_sources':sources,
            'retrieval_ms':round((time.perf_counter()-started)*1000,2), 'phase':'first' if i==0 else 'warm'})
    report={'recorded_utc':datetime.now(timezone.utc).isoformat(), 'embedding_model':cfg.embedding_model,
        'documents':len(json.loads((ROOT/'data/manifest.json').read_text())['documents']),
        'chunks':retriever.collection.count(),'k':cfg.k,'expected_source_hit_at_k':statistics.mean(r['expected_source_in_top_k'] for r in rows),
        'local_warm_mean_retrieval_ms':statistics.mean(r['retrieval_ms'] for r in rows if r['phase']=='warm'),
        'rows':rows,'limitations':'Source-ID smoke metric only; not semantic precision/recall, answer quality, live generation, RAGAS or Cloud Run latency.'}
    (ROOT/'docs/results').mkdir(parents=True,exist_ok=True)
    (ROOT/'docs/results/local-retrieval.json').write_text(json.dumps(report,indent=2)+'\n')
    print(f'Source hit@{cfg.k}: {sum(r["expected_source_in_top_k"] for r in rows)}/{len(rows)}; chunks={retriever.collection.count()}')

if __name__=='__main__':asyncio.run(main())
