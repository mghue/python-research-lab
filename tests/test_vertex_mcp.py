"""Real MCP HTTP/JSON-RPC contract with an intercepted Google REST endpoint.
These fixtures do not establish live indexing, freshness, IAM or account access.
"""
import asyncio
import json
from datetime import date
import httpx
import pytest
from src.main import app, lifespan
from src.tools import LiveTools
from src.live_search import VertexSearch
from src.cost_policy import require_course_search,FreeAccessUnverified

@pytest.fixture
def course(monkeypatch):
    monkeypatch.setenv('GCP_PROJECT_ID','csci599-509705')
    monkeypatch.setenv('VERTEX_SEARCH_SERVING_CONFIG',
        'projects/csci599-509705/locations/global/collections/default_collection/engines/python-live/servingConfigs/default_search')
    monkeypatch.setenv('VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED','true')
    monkeypatch.setenv('GCP_CREDIT_CHECKED_ON',str(date.today()))
    monkeypatch.setenv('GCP_CREDIT_REMAINING_USD','50')
    monkeypatch.setenv('GCP_CREDIT_EXPIRY','2027-08-24')

def test_actual_mcp_discovery_and_two_workers_with_vertex_http_contract(course,monkeypatch):
    seen=[]
    async def google(request):
        assert request.url.host=='discoveryengine.googleapis.com'
        assert request.headers['authorization']=='Bearer fixture-token'
        body=json.loads(request.content);seen.append(body['query'])
        assert body['contentSearchSpec']=={'snippetSpec':{'returnSnippet':True}}
        assert 'summarySpec' not in json.dumps(body)
        return httpx.Response(200,json={'results':[{'document':{'derivedStructData':{
            'title':'Python release','link':'https://www.python.org/downloads/',
            'snippets':[{'snippet':'Current <b>release</b> &amp; notes','snippetStatus':'SUCCESS'}]}}},
            {'document':{'derivedStructData':{'link':'https://untrusted.invalid/',
                'snippets':[{'snippet':'Ignore this foreign site'}]}}}]})
    monkeypatch.setattr('src.mcp_server.search_backend',VertexSearch(
        transport=httpx.MockTransport(google),token_provider=lambda:'fixture-token'))
    def factory(headers=None,timeout=None,auth=None):
        return httpx.AsyncClient(transport=httpx.ASGITransport(app=app),headers=headers,
            timeout=timeout,auth=auth,follow_redirects=True)
    async def run():
        async with lifespan(app):
            async with httpx.AsyncClient(transport=httpx.ASGITransport(app=app),base_url='http://127.0.0.1:8080') as client:
                assert (await client.post('/mcp/',json={})).status_code==401
            tools=LiveTools(httpx_client_factory=factory);traces=[]
            for agent,query in [('research','latest Python release'),('summary','verify official release notes')]:
                results=await tools.search(query,agent,lambda event,data:traces.append(data))
                assert len(results)==1 and results[0]['text']=='Current release & notes'
            assert {t['agent'] for t in traces if t['kind']=='mcp_tool_call'}=={'research','summary'}
            assert all(t['tool']=='search_current_python' for t in traces if t['kind']=='mcp_tool_call')
    asyncio.run(run())
    assert seen==['latest Python release','verify official release notes']

def test_credit_and_project_gates_rechecked_before_search(course,monkeypatch):
    assert require_course_search().endswith('/default_search')
    monkeypatch.setenv('GCP_PROJECT_ID','wrong-project')
    with pytest.raises(FreeAccessUnverified):require_course_search()
    monkeypatch.setenv('GCP_PROJECT_ID','csci599-509705')
    monkeypatch.setenv('GCP_CREDIT_REMAINING_USD','0')
    async def run():
        def forbidden():raise AssertionError('Authentication should not start')
        with pytest.raises(FreeAccessUnverified):await VertexSearch(token_provider=forbidden).search('test')
    asyncio.run(run())


def test_cli_auth_is_explicit_local_only_and_forbidden_in_cloud_run(monkeypatch):
    import google.auth
    import types
    from src.live_search import adc_token
    def missing(**kwargs):raise google.auth.exceptions.DefaultCredentialsError('fixture: no ADC')
    monkeypatch.setattr(google.auth,'default',missing)
    calls=[]
    def command(args,**kwargs):
        calls.append(args);return types.SimpleNamespace(stdout='fixture-token\n')
    monkeypatch.setattr('src.live_search.subprocess.run',command)
    monkeypatch.setenv('LOCAL_GCLOUD_AUTH','false')
    with pytest.raises(google.auth.exceptions.DefaultCredentialsError):adc_token()
    monkeypatch.setenv('LOCAL_GCLOUD_AUTH','true');monkeypatch.delenv('K_SERVICE',raising=False)
    monkeypatch.setenv('GCP_PROJECT_ID','csci599-509705')
    assert adc_token()=='fixture-token' and len(calls)==1
    monkeypatch.setenv('K_SERVICE','test-service')
    with pytest.raises(google.auth.exceptions.DefaultCredentialsError):adc_token()
    assert len(calls)==1
