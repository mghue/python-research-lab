import asyncio
import json
from datetime import date
from pathlib import Path
import pytest
import httpx
from src.config import Settings,ROOT
from src.cost_policy import require_free_access,FreeAccessUnverified,BASE_URLS,provider_url
from src.providers import Providers
from scripts.deploy import check_credit

@pytest.fixture(autouse=True)
def fake_account(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID","a"*32)
    monkeypatch.setenv("VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED","false")

@pytest.mark.parametrize('tier',['paid','developer','unverified',''])
def test_rejects_accounts_that_are_not_free(monkeypatch,tier):
    monkeypatch.setenv('CLOUDFLARE_ACCOUNT_TIER',tier)
    monkeypatch.setenv('CLOUDFLARE_API_KEY','test')
    with pytest.raises(FreeAccessUnverified):require_free_access('cloudflare',Settings().cloudflare_model)

def test_model_allowlist_and_unknown_provider(monkeypatch):
    monkeypatch.setenv('NVIDIA_ACCOUNT_TIER','free');monkeypatch.setenv('NVIDIA_API_KEY','test')
    with pytest.raises(FreeAccessUnverified):require_free_access('nvidia','unverified-model')
    with pytest.raises(FreeAccessUnverified):require_free_access('openai','anything')

def test_fixed_generation_urls_ignore_openai_environment(monkeypatch):
    for provider in ['CLOUDFLARE','NVIDIA']:
        monkeypatch.setenv(provider+'_API_KEY','test-'+provider)
        monkeypatch.setenv(provider+'_ACCOUNT_TIER','free')
    monkeypatch.setenv('OPENAI_BASE_URL','https://example.invalid/paid')
    monkeypatch.setenv('OPENAI_API_KEY','unrelated-key')
    async def run():
        models=Providers(Settings())
        try:
            for name in ['cloudflare','nvidia']:
                assert str(models.models[name].root_async_client.base_url)==provider_url(name)
                assert models.models[name].max_retries==0
                assert models.models[name].openai_api_key.get_secret_value()=='test-'+name.upper()
        finally:await models.aclose()
    asyncio.run(run())

def test_credit_gate_checks_project_freshness_balance_and_expiry():
    today=date(2026,10,15)
    env={'GCP_CREDIT_CHECKED_ON':'2026-10-15','GCP_CREDIT_REMAINING_USD':'50','GCP_CREDIT_EXPIRY':'2027-08-24'}
    assert check_credit('csci599-509705',env,today)['remaining_usd_as_confirmed']==50
    for field,value in [('GCP_CREDIT_CHECKED_ON','2026-10-14'),('GCP_CREDIT_REMAINING_USD','0'),('GCP_CREDIT_REMAINING_USD','51'),('GCP_CREDIT_EXPIRY','2026-10-14')]:
        with pytest.raises(FreeAccessUnverified):check_credit('csci599-509705',{**env,field:value},today)
    with pytest.raises(FreeAccessUnverified):check_credit('some-other-project',env,today)

def test_rate_limit_stops_without_other_provider_call(monkeypatch):
    for provider in ['CLOUDFLARE','NVIDIA']:
        monkeypatch.setenv(provider+'_API_KEY','test')
        monkeypatch.setenv(provider+'_ACCOUNT_TIER','free')
    from src.routing import Features
    class QuotaError(RuntimeError):status_code=429
    class Limited:
        async def astream(self,messages):
            raise QuotaError('quota')
            yield
    async def run():
        providers=Providers(Settings());original=providers.models['cloudflare']
        events=[];stats={'llm_ms':0.,'calls':[]}
        providers.models['cloudflare']=Limited()
        try:
            with pytest.raises(QuotaError):
                await providers.generate('research',Features.from_query('simple'),'system','question',lambda e,d:events.append((e,d)),stats)
            assert any(d.get('kind')=='quota_exhausted' for _,d in events)
            with pytest.raises(RuntimeError,match='cooldown'):
                await providers.generate('research',Features.from_query('simple'),'system','question',lambda *a:None,stats)
            assert all(c['provider']=='cloudflare' for c in stats['calls'])
        finally:
            providers.models['cloudflare']=original;await providers.aclose()
    asyncio.run(run())

def test_ragas_judge_and_local_embedding_api_initialize_without_network(monkeypatch):
    monkeypatch.setenv('NVIDIA_API_KEY','test');monkeypatch.setenv('NVIDIA_ACCOUNT_TIER','free')
    from src.eval.free_judge import FreeJudge,LocalRagasEmbeddings
    from ragas.metrics.collections import AnswerRelevancy,Faithfulness,ContextPrecision,ContextRecall
    async def run():
        judge=FreeJudge(Settings().nvidia_model,interval=0)
        try:
            local=LocalRagasEmbeddings()
            for cls in [Faithfulness,ContextPrecision,ContextRecall]:assert cls(llm=judge).name
            assert AnswerRelevancy(llm=judge,embeddings=local).name
            assert str(judge.client.base_url)==BASE_URLS['nvidia']
        finally:await judge.aclose()
    asyncio.run(run())

def test_real_sdk_streaming_and_graph_with_http_transport_intercept(monkeypatch):
    """Actual SDK JSON/SSE parsing and worker transitions; no live API."""
    for name in ['CLOUDFLARE','NVIDIA']:
        monkeypatch.setenv(name+'_API_KEY','test');monkeypatch.setenv(name+'_ACCOUNT_TIER','free')
    from src.graph import Engine
    class RetrievalFixture:
        async def retrieve(self,query):
            return {'chunks':[{'id':'tutorial__errors.rst:0001','source':'tutorial__errors.rst',
                'text':'Exceptions are handled with try and except.','url':'https://docs.python.org/3.13/tutorial/errors.html'}]}
    seen=[];providers=None
    async def handler(request):
        data=json.loads(request.content)
        seen.append({'host':request.url.host,'model':data['model']})
        chunks=[{'id':'test','object':'chat.completion.chunk','created':1,'model':data['model'],
                 'choices':[{'index':0,'delta':{'content':part},'finish_reason':None}]}
                for part in ['Grounded answer ', '[tutorial__errors.rst:0001]']]
        chunks.append({'id':'test','object':'chat.completion.chunk','created':1,'model':data['model'],
                       'choices':[{'index':0,'delta':{},'finish_reason':'stop'}],
                       'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}})
        wire=''.join('data: '+json.dumps(chunk)+'\n\n' for chunk in chunks)+'data: [DONE]\n\n'
        return httpx.Response(200,headers={'content-type':'text/event-stream'},content=wire.encode())
    class NoLive:
        async def search(self,*args):raise AssertionError('Static query must not search')
    async def run():
        nonlocal providers
        providers=Providers(Settings(),transport=httpx.MockTransport(handler))
        try:
            engine=Engine(RetrievalFixture(),providers,NoLive())
            events=[e async for e in engine.stream('Compare exception handling and implement Python code')]
            assert events[-1]['data']['status']=='ok'
            assert events[-1]['data']['agents']==['research','code','summary']
            assert {r['host'] for r in seen}=={'api.cloudflare.com','integrate.api.nvidia.com'}
            assert len(seen)==4 and len(events[-1]['data']['metrics']['calls'])==4
            assert events[-1]['data']['metrics']['calls'][0]['input_tokens']==100
        finally:await providers.aclose()
    asyncio.run(run())

def test_resume_fingerprint_rejects_changed_inputs():
    from src.eval.ragas_eval import validate_resume
    fingerprint={'models':{'nvidia':'one'},'modes':['routed'],'retrieval_k':6,'question_sha256':'fixed'}
    validate_resume({'fingerprint':fingerprint},fingerprint)
    with pytest.raises(ValueError,match='Resume inputs differ'):
        validate_resume({'fingerprint':fingerprint},{**fingerprint,'retrieval_k':4})


def test_judge_rechecks_free_tier_before_each_call(monkeypatch):
    from src.eval.free_judge import FreeJudge
    monkeypatch.setenv('NVIDIA_API_KEY','test');monkeypatch.setenv('NVIDIA_ACCOUNT_TIER','free')
    async def run():
        judge=FreeJudge(Settings().nvidia_model,interval=0)
        monkeypatch.setenv('NVIDIA_ACCOUNT_TIER','paid')
        try:
            with pytest.raises(FreeAccessUnverified):await judge.agenerate('question',dict)
            assert judge.call_count==0
        finally:await judge.aclose()
    asyncio.run(run())


def test_ragas_metric_parses_structured_judge_response_without_network(monkeypatch):
    """Contract fixture: this is not a measured answer-quality score."""
    monkeypatch.setenv('NVIDIA_API_KEY','test');monkeypatch.setenv('NVIDIA_ACCOUNT_TIER','free')
    from src.eval.free_judge import FreeJudge
    from ragas.metrics.collections import ContextRecall
    calls=[]
    async def handler(request):
        calls.append(str(request.url))
        data=json.loads(request.content)
        assert data['response_format']['type']=='json_object'
        answer={'classifications':[{'statement':'Python is a language.','reason':'Explicit in fixture context','attributed':1}]}
        body={'id':'fixture','created':1,'object':'chat.completion','model':data['model'],
              'choices':[{'index':0,'finish_reason':'stop','message':{'role':'assistant','content':json.dumps(answer)}}],
              'usage':{'prompt_tokens':100,'completion_tokens':20,'total_tokens':120}}
        return httpx.Response(200,json=body)
    async def run():
        judge=FreeJudge(Settings().nvidia_model,interval=0,transport=httpx.MockTransport(handler))
        try:
            result=await ContextRecall(llm=judge).ascore(user_input='What is Python?',
                retrieved_contexts=['Python is a language.'],reference='Python is a language.')
            assert result.value==1.0 and judge.call_count==1
            assert len(calls)==1 and calls[0].startswith(BASE_URLS['nvidia'])
        finally:await judge.aclose()
    asyncio.run(run())


def test_evaluation_persists_partial_scores_and_resumes_without_regeneration(monkeypatch,tmp_path):
    """Exercise the actual report/resume loop; fixture scores are not model quality."""
    from dataclasses import replace
    from src.eval import ragas_eval as runner
    for folder in ['data','docs/results','index']:(tmp_path/folder).mkdir(parents=True)
    (tmp_path/'data/manifest.json').write_text('{}')
    (tmp_path/'index/manifest.json').write_text('{}')
    (tmp_path/'data/eval_questions.json').write_text(json.dumps([
        {'id':'fixture','question':'What is Python?','reference':'A language.'}]))
    cfg=replace(Settings(),index_dir=str(tmp_path/'index'))
    monkeypatch.setattr(runner,'ROOT',tmp_path)
    monkeypatch.setattr(runner,'Settings',lambda:cfg)
    monkeypatch.setattr(runner,'configuration_issues',lambda cfg:[])
    calls=[];fail=[True]
    class Resource:
        def __init__(self,*args,**kwargs):pass
        call_count=0
        async def aclose(self):pass
    class Engine:
        def __init__(self,*args):self.providers=Resource()
        async def stream(self,*args):
            calls.append(args)
            yield {'event':'done','data':{'status':'ok','answer':'A language.',
                'retrieved_contexts':['Python is a language.'],'metrics':{
                    'retrieval_ms':1.,'llm_ms':2.,'ttft_ms':3.,'total_ms':4.,
                    'estimated_generation_usd':0.,'generation_cost_complete':True}}}
    class Score:
        value=0.5
    class Metric:
        def __init__(self,**kwargs):pass
        async def ascore(self,user_input,response,retrieved_contexts,reference):return Score()
    class Interrupted(Metric):
        async def ascore(self,**kwargs):
            if fail[0]:raise RuntimeError('fixture quota interruption')
            return Score()
    monkeypatch.setattr(runner,'Engine',Engine)
    for name in ['Providers','Retriever','LiveTools','FreeJudge','LocalRagasEmbeddings']:
        monkeypatch.setattr(runner,name,Resource)
    for name in ['Faithfulness','ContextPrecision','ContextRecall']:monkeypatch.setattr(runner,name,Metric)
    monkeypatch.setattr(runner,'AnswerRelevancy',Interrupted)
    with pytest.raises(RuntimeError,match='fixture quota'):
        asyncio.run(runner.evaluate(limit=1))
    raw=next((tmp_path/'docs/results').glob('evaluation-*.json'))
    partial=json.loads(raw.read_text())
    assert not partial['complete'] and partial['rows'][0]['metrics']=={'faithfulness':0.5}
    assert not (tmp_path/'docs/evaluation.md').exists()
    fail[0]=False
    asyncio.run(runner.evaluate(limit=1,resume=str(raw)))
    final=json.loads(raw.read_text())
    assert final['complete'] and len(final['rows'][0]['metrics'])==4
    assert len(calls)==1 and (tmp_path/'docs/evaluation.md').exists()


def test_cloudflare_json_wire_deltas_preserve_numbers_booleans_and_containers(monkeypatch):
    for name in ['CLOUDFLARE','NVIDIA']:
        monkeypatch.setenv(name+'_API_KEY','fixture');monkeypatch.setenv(name+'_ACCOUNT_TIER','free')
    from src.routing import Features
    async def handler(request):
        chunks=[{'id':'fixture','object':'chat.completion.chunk','created':1,
            'model':Settings().cloudflare_model,
            'choices':[{'index':0,'delta':{'content':part},'finish_reason':None}]}
            for part in ['Python ',3,'.',13,'.',0,' ',True,' ',False,' ',[],' ',{}]]
        wire=''.join('data: '+json.dumps(c)+'\n\n' for c in chunks)+'data: [DONE]\n\n'
        return httpx.Response(200,headers={'content-type':'text/event-stream'},content=wire.encode())
    async def run():
        providers=Providers(Settings(),transport=httpx.MockTransport(handler));visible=[]
        try:
            answer=await providers.generate('research',Features.from_query('test'),'system','question',
                lambda e,d:visible.append(d['text']) if e=='token' else None,{'llm_ms':0.,'calls':[]},visible=True)
            assert answer==''.join(visible)=='Python 3.13.0 true false [] {}'
        finally:await providers.aclose()
    asyncio.run(run())
