"""Exercise only explicitly verified free accounts. No paid fallback."""
import asyncio
import json
import argparse
import httpx
from src.config import ROOT,Settings
from src.cost_policy import configuration_issues
from src.providers import Providers
from src.rag.embeddings import LocalEmbeddings
from src.routing import Features

async def main(url):
    cfg=Settings()
    issues=configuration_issues(cfg)
    if issues:raise SystemExit('Free-account setup needed: '+'; '.join(issues))
    providers=Providers(cfg);stats={'llm_ms':0.,'calls':[]}
    evidence={'application_url':url,'generation':[],'shared_mcp':[]}
    try:
        for name in ['cloudflare','nvidia']:
            answer=await providers.generate('research',Features.from_query('test'),
                'Reply with one word.','Say OK.',lambda *args:None,stats,override=name)
            evidence['generation'].append({'provider':name,'model':getattr(cfg,name+'_model'),
                'nonempty_response':bool(answer.strip()),'usage':stats['calls'][-1]})
            print(name+': generation OK')
        vector=await LocalEmbeddings(cfg.embedding_model).aembed_query('Python test')
        evidence['local_embedding_dimensions']=len(vector)
        # Call the running app: its private MCP bearer stays inside its process.
        traces=[];status=None
        async with httpx.AsyncClient(timeout=300,trust_env=False,follow_redirects=False) as client:
            async with client.stream('POST',url.rstrip('/')+'/api/chat',
                    json={'query':'Summarize the latest Python release using official sources.'}) as response:
                response.raise_for_status()
                event=''
                async for line in response.aiter_lines():
                    if line.startswith('event: '):event=line[7:]
                    if line.startswith('data: '):
                        data=json.loads(line[6:])
                        if event=='trace' and data.get('kind') in ('mcp_tool_call','mcp_tool_result'):
                            traces.append(data)
                        if event=='done':status=data.get('status')
        for agent in ['research','summary']:
            calls=[t for t in traces if t.get('agent')==agent and t['kind']=='mcp_tool_call']
            results=[t for t in traces if t.get('agent')==agent and t['kind']=='mcp_tool_result' and t.get('count',0)>0]
            if not calls or not results:raise RuntimeError('Missing successful shared MCP invocation for '+agent)
            evidence['shared_mcp'].append({'agent':agent,'trace':calls+results})
            print(agent+': actual shared MCP search OK')
        evidence['chat_status']=status
        if status!='ok':raise RuntimeError('Live chat did not complete successfully')
        (ROOT/'docs/results').mkdir(parents=True,exist_ok=True)
        (ROOT/'docs/results/access-check.json').write_text(json.dumps(evidence,indent=2)+'\n')
        print('Free-account access checks passed; this does not measure answer quality.')
    finally:await providers.aclose()

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--url',default='http://127.0.0.1:8080')
    args=parser.parse_args()
    try:asyncio.run(main(args.url))
    except Exception as exc:
        raise SystemExit('Access check failed: '+type(exc).__name__+'; no paid fallback was attempted.') from None
