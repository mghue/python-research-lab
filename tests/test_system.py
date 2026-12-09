import asyncio
import hashlib
import json
from dataclasses import replace
from pathlib import Path
import pytest
from fastapi.testclient import TestClient
from src.config import ROOT, Settings
from src.graph import Engine
from src.main import app
from src.routing import Features, route, plan
from src.tools import analyze_code, source_outline, LiveTools
from src.rag.ingest import corpus_chunks, COLLECTION
from src.rag.retriever import Retriever

@pytest.fixture(autouse=True)
def no_live_accounts(monkeypatch):
    monkeypatch.setenv("CLOUDFLARE_ACCOUNT_ID","a"*32)
    monkeypatch.setenv("VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED","false")
    for service in ['CLOUDFLARE','NVIDIA']:
        monkeypatch.delenv(service+'_API_KEY',raising=False)
        monkeypatch.setenv(service+'_ACCOUNT_TIER','unverified')

CHUNK = {'id':'tutorial__errors.rst:0001','source':'tutorial__errors.rst',
         'url':'https://docs.python.org/3.13/tutorial/errors.html',
         'text':'Exceptions are handled using try and except.'}

class FakeRetriever:
    async def retrieve(self, query):
        return {'chunks':[CHUNK], 'context':CHUNK['text']}

class FakeProviders:
    def __init__(self, fail=None): self.fail=fail; self.roles=[]
    async def generate(self, role, features, system, prompt, emit, stats, visible=False, override=None):
        self.roles.append(role)
        if role==self.fail: raise RuntimeError('secret-must-not-escape')
        provider,reason=route(role, features, len(prompt), override)
        emit('trace',{'kind':'llm_route','agent':role,'provider':provider,'reason':reason})
        if visible:
            emit('token',{'text':'Grounded '});await asyncio.sleep(0.001)
            emit('token',{'text':'answer [tutorial__errors.rst:0001]'})
        return 'Grounded answer [tutorial__errors.rst:0001]'

class FakeLiveTools:
    def __init__(self): self.calls=[]
    async def search(self, query, agent, emit):
        self.calls.append((agent,query))
        emit('trace',{'kind':'mcp_tool_call','agent':agent,'tool':'search_current_python'})
        return [{'id':f'web-{agent}-1','source':'Python','url':'https://python.org', 'text':'Live evidence.'}]

async def collect(query, fail=None, retriever=None, live_tools=None):
    provider=FakeProviders(fail)
    events=[e async for e in Engine(retriever or FakeRetriever(),provider,live_tools or FakeLiveTools()).stream(query)]
    return events,provider

def test_routing_changes_with_task_and_explains_why():
    simple=Features.from_query('What is an exception?')
    complex=Features.from_query('Compare and implement Python code')
    assert plan(simple)==['research']
    assert plan(complex)==['research','code','summary']
    assert route('research',simple)[0]=='cloudflare'
    assert route('synthesis',simple)[0]=='nvidia'
    assert route('research',Features.from_query('x'*1501))[0]=='nvidia'
    assert route('synthesis',complex)[0]=='nvidia'
    assert 'Quota/capability' in route('research',simple)[1]
    assert 'Capability' in route('code',complex)[1]

def test_all_workers_and_two_providers_and_token_order():
    events,provider=asyncio.run(collect('Compare and implement Python code'))
    assert provider.roles==['research','code','summary','synthesis']
    assert events[-1]['event']=='done' and events[-1]['data']['status']=='ok'
    assert ''.join(e['data']['text'] for e in events if e['event']=='token')==events[-1]['data']['answer']
    assert {e['data']['provider'] for e in events if e['event']=='trace' and e['data']['kind']=='llm_route'}=={'cloudflare','nvidia'}
    assert events[-1]['data']['retrieved_contexts']==[CHUNK['text']]
    assert events[-1]['data']['metrics']['ttft_ms'] is not None

def test_worker_failure_returns_to_supervisor_and_continues():
    events,provider=asyncio.run(collect('Compare and implement code',fail='code'))
    assert 'summary' in provider.roles and 'synthesis' in provider.roles
    assert events[-1]['data']['status']=='degraded'
    assert 'secret-must-not-escape' not in json.dumps(events)
    assert events[-1]['data']['failures'][0]['agent']=='code'

def test_fatal_generation_failure_has_done_and_redacts_error():
    events,_=asyncio.run(collect('What is an exception?',fail='synthesis'))
    assert events[-2]['event']=='error'
    assert events[-1]['data']['status']=='failed'
    assert 'secret-must-not-escape' not in json.dumps(events)

def test_shared_mcp_two_agents_in_distinct_contexts():
    live_tools=FakeLiveTools()
    events,_=asyncio.run(collect('Summarize the latest Python release',live_tools=live_tools))
    assert [x[0] for x in live_tools.calls]==['research','summary']
    assert live_tools.calls[0][1]!=live_tools.calls[1][1]
    assert len([e for e in events if e['event']=='citation'])==3

def test_retrieval_failure_has_truthful_refusal():
    class Broken:
        async def retrieve(self,q): raise OSError('secret')
    events,provider=asyncio.run(collect('What is Python?',retriever=Broken()))
    assert provider.roles==[]
    assert 'could not retrieve' in events[-1]['data']['answer']
    assert events[-1]['data']['status']=='degraded'

def test_ast_does_not_execute_and_reports_syntax_errors(tmp_path):
    marker=tmp_path/'must_not_exist'
    result=analyze_code(f'```python\nfrom pathlib import Path\nPath({str(marker)!r}).touch()\nasync def f(): pass\n```')
    assert result['async_functions']==1 and not marker.exists()
    assert 'syntax_error' in analyze_code('```python\ndef (\n```')

def test_corpus_checksums_chunk_identity_and_outline():
    manifest=json.loads((ROOT/'data/manifest.json').read_text())
    assert len(manifest['documents'])==40
    rows=list(corpus_chunks())
    assert len(rows)>500
    assert len({r[0] for r in rows})==len(rows)
    for ident,text,meta in rows:
        assert len(text)<=1800
        source=(ROOT/'data/corpus'/meta['source']).read_text()
        assert source[meta['start']:meta['start']+len(text)]==text
    outline=source_outline([CHUNK])
    assert outline and outline[0]['headings']

def test_chroma_real_vector_query_and_manifest_validation(tmp_path):
    import chromadb
    folder=tmp_path/'index'
    client=chromadb.PersistentClient(path=str(folder))
    collection=client.create_collection(COLLECTION,metadata={'hnsw:space':'cosine'})
    collection.add(ids=['a','b'],documents=['apple fruit','python exception'],
        embeddings=[[1.,0.,0.],[0.,1.,0.]],metadatas=[{'source':'fruit','url':'https://example.org/a'}, {'source':'python','url':'https://example.org/b'}])
    manifest={'embedding_model':'test', 'chunks':2, 'chunk_size':800, 'chunk_overlap':120,
        'corpus_sha256':hashlib.sha256((ROOT/'data/manifest.json').read_bytes()).hexdigest()}
    (folder/'manifest.json').write_text(json.dumps(manifest))
    class TestEmbeddings:
        async def aembed_query(self,q): return [0.,1.,0.]
    cfg=replace(Settings(),index_dir=str(folder),embedding_model='test',k=1)
    retriever=Retriever(cfg,embeddings=TestEmbeddings())
    data=asyncio.run(retriever.retrieve('python'))
    assert data['chunks'][0]['id']=='b' and '[b]' in data['context']
    with pytest.raises(ValueError, match='Embedding model changed'):
        Retriever(replace(cfg,embedding_model='wrong'),embeddings=TestEmbeddings())

def test_real_mcp_adapter_discovers_and_calls_schema(monkeypatch):
    monkeypatch.setattr('src.tools.require_course_search',lambda *args:None)  # Test transport only; never a real service.
    from langchain_core.tools import StructuredTool
    seen=[]
    async def search(query: str):
        seen.append(query)
        return [{'type':'text','text':json.dumps({'results':[{'url':'https://python.org','title':'Python','content':'release'}]})}]
    tool=StructuredTool.from_function(coroutine=search,name='search_current_python',description='test search')
    async def get_tools(self): return [tool]
    monkeypatch.setattr('src.tools.MultiServerMCPClient.get_tools',get_tools)
    async def run():
        adapter=LiveTools()
        traces=[]
        for agent in ['research','summary']:
            rows=await adapter.search('test',agent,lambda e,d:traces.append((e,d)))
            assert rows[0]['url']=='https://python.org'
        assert len(traces)==4
    asyncio.run(run())
    assert seen==['test','test']

def test_fastapi_validation_stream_and_health(monkeypatch):
    fake=Engine(FakeRetriever(),FakeProviders(),FakeLiveTools())
    monkeypatch.setattr(app.state,'engine',fake)
    with TestClient(app) as client:
        assert client.get('/').status_code==200
        assert client.get('/healthz').json()['status']=='alive'
        assert client.post('/api/chat',json={'query':'   '}).status_code==422
        assert client.post('/api/chat',json={'query':'a'*12001}).status_code==422
        response=client.post('/api/chat',json={'query':'Explain exceptions'})
        assert response.headers['content-type'].startswith('text/event-stream')
        assert 'event: token' in response.text and 'event: done' in response.text
        assert 'retrieved_contexts' not in response.text
        assert 'tutorial__errors.rst:0001' in response.text

def test_sessions_do_not_share_worker_state():
    async def run():
        engine=Engine(FakeRetriever(),FakeProviders(),FakeLiveTools())
        async def one(q):return [e async for e in engine.stream(q)]
        a,b=await asyncio.gather(one('Compare and implement code'),one('What is an exception?'))
        assert a[-1]['data']['agents']==['research','code','summary']
        assert b[-1]['data']['agents']==['research']
    asyncio.run(run())

def test_provider_token_stream_aggregation_usage_and_real_routing(monkeypatch):
    monkeypatch.setattr('src.providers.require_free_access',lambda *args:None)  # Fake models only.
    from langchain_core.messages import AIMessageChunk
    from src.providers import Providers
    monkeypatch.setenv('CLOUDFLARE_API_KEY','test')
    monkeypatch.setenv('NVIDIA_API_KEY','test')
    monkeypatch.setenv('OPENAI_INPUT_USD','0.75')
    monkeypatch.setenv('OPENAI_OUTPUT_USD','4.5')
    class Model:
        async def astream(self,messages):
            yield AIMessageChunk(content='hello ')
            yield AIMessageChunk(content='world')
            yield AIMessageChunk(content='',usage_metadata={'input_tokens':100,'output_tokens':20,'total_tokens':120})
    async def run():
        providers=Providers(Settings());original=providers.models['cloudflare'];providers.models['cloudflare']=Model()
        stats={'llm_ms':0.,'calls':[]};events=[]
        result=await providers.generate('research',Features.from_query('simple'),
            'system','question',lambda e,d:events.append((e,d)),stats,visible=True)
        assert result=='hello world'
        assert ''.join(d['text'] for e,d in events if e=='token')==result
        assert stats['calls'][0]['input_tokens']==100
        assert stats['calls'][0]['estimated_usd']==0.0
        assert stats['calls'][0]['provider']=='cloudflare'
        providers.models['cloudflare']=original
        await providers.aclose()
    asyncio.run(run())

def test_missing_credentials_returns_503_without_leaking_values(monkeypatch):
    monkeypatch.setattr(app.state,'engine',None)
    for key in ['CLOUDFLARE_API_KEY','NVIDIA_API_KEY','VERTEX_SEARCH_SERVING_CONFIG']:monkeypatch.delenv(key,raising=False)
    with TestClient(app) as client:
        assert client.get('/readyz').status_code==503
        result=client.post('/api/chat',json={'query':'Explain Python'})
        assert result.status_code==503 and 'CLOUDFLARE_API_KEY' in result.text


def test_free_only_policy_blocks_generation_even_with_keys(monkeypatch):
    from src.cost_policy import FreeAccessUnverified
    from src.providers import Providers
    monkeypatch.setenv('CLOUDFLARE_API_KEY','existing-key-is-not-free-access')
    monkeypatch.setenv('NVIDIA_API_KEY','existing-key-is-not-free-access')
    def forbidden(*args,**kwargs):raise AssertionError('SDK construction must not happen')
    monkeypatch.setattr('src.providers.ProviderChat',forbidden)
    with pytest.raises(FreeAccessUnverified):Providers(Settings())


def test_free_only_policy_blocks_search_and_deployment(monkeypatch):
    from src.cost_policy import FreeAccessUnverified
    from scripts.deploy import deploy
    def forbidden(*args,**kwargs):raise AssertionError('Cloud command must not run')
    monkeypatch.setattr('scripts.deploy.run',forbidden)
    with pytest.raises(FreeAccessUnverified):deploy('test-project','us-west1','test')
    async def run():
        tools=LiveTools()
        with pytest.raises(FreeAccessUnverified):
            await tools.search('test','research',lambda *a:None)
    asyncio.run(run())


def test_free_local_embeddings_need_no_api_client(monkeypatch):
    import numpy as np
    from src.rag.embeddings import LocalEmbeddings
    seen=[]
    def embed(self, texts):
        seen.extend(texts)
        return [np.array([0.2,0.4],dtype=np.float32) for _ in texts]
    monkeypatch.setattr('src.rag.embeddings.ONNXMiniLM_L6_V2.__call__',embed)
    local=LocalEmbeddings()
    vector=asyncio.run(local.aembed_query('Python'))
    assert vector==pytest.approx([0.2,0.4]) and seen==['Python']
    assert local.function.DOWNLOAD_PATH==ROOT/'data/embedding_model'
    with pytest.raises(ValueError):LocalEmbeddings('paid-embedding-model')
