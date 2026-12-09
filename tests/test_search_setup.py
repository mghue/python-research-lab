"""Provisioning must reuse basic search resources without duplicate mutations."""
import httpx
import pytest
from scripts.setup_search import SearchSetup,PATTERNS

def api_with_transport(handler):
    api=SearchSetup.__new__(SearchSetup)
    api.project='test'
    api.parent='projects/test/locations/global/collections/default_collection'
    api.client=httpx.Client(base_url='https://discoveryengine.googleapis.com/v1/',
        transport=httpx.MockTransport(handler))
    return api

def test_setup_reuses_google_generated_uri_patterns_without_posting():
    calls=[]
    def handler(request):
        calls.append(request.method)
        assert request.method=='GET','Existing resources must not be duplicated'
        if request.url.path.endswith('/dataStores/store'):
            return httpx.Response(200,json={'contentConfig':'PUBLIC_WEBSITE'})
        if request.url.path.endswith('/targetSites'):
            return httpx.Response(200,json={'targetSites':[
                {'generatedUriPattern':p,'type':'INCLUDE'} for p in PATTERNS]})
        if request.url.path.endswith('/engines/engine'):
            return httpx.Response(200,json={'dataStoreIds':['store'],
                'searchEngineConfig':{'searchTier':'SEARCH_TIER_ENTERPRISE'}})
        raise AssertionError('Unexpected request')
    api=api_with_transport(handler)
    try:
        result=api.setup('store','engine')
        assert {s['uri_pattern'] for s in result['sites']}==set(PATTERNS)
        assert not result['advanced_indexing_requested'] and not result['generative_add_on_requested']
        assert calls==['GET']*4
    finally:api.client.close()

def test_setup_does_not_repurpose_unrelated_existing_data_store():
    def handler(request):
        assert request.method=='GET'
        return httpx.Response(200,json={'contentConfig':'CONTENT_REQUIRED'})
    api=api_with_transport(handler)
    try:
        with pytest.raises(RuntimeError,match='refusing to repurpose'):
            api.setup('store','engine')
    finally:api.client.close()
