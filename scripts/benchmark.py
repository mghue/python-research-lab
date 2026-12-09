"""Measure client TTFT at first token event, never at SSE connection/heartbeat."""
import argparse
import asyncio
import json
import time
from datetime import datetime,timezone
from pathlib import Path
import httpx

async def run(url,phase,repeats,query):
    rows=[]
    async with httpx.AsyncClient(timeout=310) as client:
        for _ in range(repeats):
            started_at=datetime.now(timezone.utc).isoformat()
            start=time.perf_counter();ttft=None;done=None;event='message';data=[];traces=[]
            async with client.stream('POST',url.rstrip('/')+'/api/chat',json={'query':query}) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if line.startswith('event:'):event=line[6:].strip()
                    elif line.startswith('data:'):data.append(line[5:].lstrip())
                    elif not line and data:
                        item=json.loads('\n'.join(data));data=[]
                        if event=='token' and ttft is None:ttft=(time.perf_counter()-start)*1000
                        if event=='trace':traces.append(item)
                        if event=='done':done=item
            if not done or done.get('status')!='ok' or ttft is None:
                raise RuntimeError('Stream incomplete or degraded; do not report it as successful latency')
            rows.append({'phase':phase,'client_started_at_utc':started_at,'client_finished_at_utc':datetime.now(timezone.utc).isoformat(),'client_ttft_ms':ttft,'client_total_ms':(time.perf_counter()-start)*1000,
                         'server_metrics':done.get('metrics'), 'traces':traces})
    folder=Path(__file__).resolve().parents[1]/'docs/results';folder.mkdir(parents=True,exist_ok=True)
    stamp=datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    path=folder/f'cloud-{phase}-{stamp}.json'
    path.write_text(json.dumps({'url':url,'query':query,'phase_label_source':'operator supplied; verify cold-start conditions in Cloud Run logs','rows':rows},indent=2))
    print(path)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('url');p.add_argument('--phase',choices=['cold','warm'],required=True)
    p.add_argument('--repeats',type=int,default=3);p.add_argument('--query',default='How does asyncio.TaskGroup handle a failing task?')
    a=p.parse_args()
    if a.repeats<1:p.error('--repeats must be positive')
    if a.phase=='cold' and a.repeats!=1:p.error('Use --repeats 1 for the verified cold request; measure warm requests separately')
    asyncio.run(run(a.url,a.phase,a.repeats,a.query))
