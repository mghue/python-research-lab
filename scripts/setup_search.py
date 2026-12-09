"""Create/reuse the course-credit basic website search resources.
No advanced indexing, generative answers, paid subscription, or personal billing.
Requires today's balance declaration and an existing authorized gcloud login.
"""
import argparse
import json
import os
import re
import subprocess
import sys
import time
from datetime import datetime,timezone
from pathlib import Path
import httpx

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.config import Settings
from scripts.deploy import check_credit

PATTERNS=['www.python.org/downloads/*','docs.python.org/3/*','peps.python.org/*']

class SearchSetup:
    def __init__(self,project):
        self.project=project
        self.parent=f'projects/{project}/locations/global/collections/default_collection'
        token=subprocess.run(['gcloud','auth','print-access-token','--project',project],
            check=True,capture_output=True,text=True).stdout.strip()
        self.client=httpx.Client(base_url='https://discoveryengine.googleapis.com/v1/',
            headers={'Authorization':'Bearer '+token,'x-goog-user-project':project},
            timeout=45,trust_env=False,follow_redirects=False)

    def request(self,method,path,allow_missing=False,**kwargs):
        response=self.client.request(method,path,**kwargs)
        if response.status_code==404 and allow_missing:return None
        if not response.is_success:
            try:message=response.json().get('error',{}).get('message','Request rejected')
            except ValueError:message='Request rejected'
            raise RuntimeError(f'Google search API HTTP {response.status_code}: {message[:1000]}')
        return response.json()

    def finish(self,operation):
        if not operation or 'name' not in operation:raise RuntimeError('Missing resource operation')
        if '/operations/' not in operation['name']:return operation
        for _ in range(50):
            if operation.get('done'):
                if 'error' in operation:raise RuntimeError('Search setup operation failed: '+json.dumps(operation['error'])[:1000])
                return operation.get('response',{})
            time.sleep(2)
            operation=self.request('GET',operation['name'])
        raise RuntimeError('Operation is still pending; rerun to inspect/reuse existing resources')

    def setup(self,store_id,engine_id):
        store_path=self.parent+'/dataStores/'+store_id
        store=self.request('GET',store_path,allow_missing=True)
        if store is None:
            print('Creating basic website data store (advanced indexing disabled).',flush=True)
            store=self.finish(self.request('POST',self.parent+'/dataStores',
                params={'dataStoreId':store_id,'createAdvancedSiteSearch':'false'},
                json={'displayName':'Assignment 2 official Python websites','industryVertical':'GENERIC',
                      'solutionTypes':['SOLUTION_TYPE_SEARCH'],'contentConfig':'PUBLIC_WEBSITE'}))
        if store.get('contentConfig')!='PUBLIC_WEBSITE':
            raise RuntimeError('Existing named data store is not PUBLIC_WEBSITE; refusing to repurpose it')
        sites_path=store_path+'/siteSearchEngine/targetSites'
        sites=self.request('GET',sites_path).get('targetSites',[])
        existing={s.get('providedUriPattern') or s.get('generatedUriPattern') for s in sites}
        for pattern in PATTERNS:
            if pattern not in existing:
                print('Adding public source pattern: '+pattern,flush=True)
                self.finish(self.request('POST',sites_path,
                    json={'providedUriPattern':pattern,'type':'INCLUDE','exactMatch':False}))
        engine_path=self.parent+'/engines/'+engine_id
        engine=self.request('GET',engine_path,allow_missing=True)
        if engine is None:
            print('Creating Enterprise website search app; no LLM add-on.',flush=True)
            engine=self.finish(self.request('POST',self.parent+'/engines',params={'engineId':engine_id},
                json={'displayName':'Assignment 2 Python live search','dataStoreIds':[store_id],
                      'solutionType':'SOLUTION_TYPE_SEARCH','industryVertical':'GENERIC',
                      'searchEngineConfig':{'searchTier':'SEARCH_TIER_ENTERPRISE'}}))
        config=engine.get('searchEngineConfig',{})
        if store_id not in engine.get('dataStoreIds',[]) or config.get('searchTier')!='SEARCH_TIER_ENTERPRISE':
            raise RuntimeError('Existing named engine has different data stores or tier; refusing to alter it')
        if 'SEARCH_ADD_ON_LLM' in config.get('searchAddOns',[]):
            raise RuntimeError('Existing engine enables LLM add-on; review configuration before using it')
        sites=self.request('GET',sites_path).get('targetSites',[])
        return {'data_store':store.get('name',store_path),'engine':engine.get('name',engine_path),
            'serving_config':engine_path+'/servingConfigs/default_search',
            'sites':[{'uri_pattern':s.get('providedUriPattern') or s.get('generatedUriPattern'), 'type':s.get('type'), 'indexing_status':s.get('indexingStatus','not exposed by basic website search')} for s in sites],
            'advanced_indexing_requested':False,'generative_add_on_requested':False}


def main(project,store_id,engine_id):
    if project!=os.getenv('GCP_PROJECT_ID'):raise RuntimeError('Project must match GCP_PROJECT_ID')
    credit=check_credit(project,dict(os.environ))
    if os.getenv('VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED','').lower()!='true':
        raise RuntimeError('Course-credit coverage must be confirmed before setup')
    api=SearchSetup(project)
    try:result=api.setup(store_id,engine_id)
    finally:api.client.close()
    result.update({'project':project,'checked_at_utc':datetime.now(timezone.utc).isoformat(),
                   'credit_declaration':credit,'live_search_verified':False})
    folder=ROOT/'docs/results';folder.mkdir(parents=True,exist_ok=True)
    (folder/'vertex-setup.json').write_text(json.dumps(result,indent=2)+'\n')
    env_path=ROOT/'.env';text=env_path.read_text()
    key='VERTEX_SEARCH_SERVING_CONFIG';value=result['serving_config']
    if re.search(r'^'+key+'=',text,re.M):text=re.sub(r'^'+key+'=.*$',key+'='+value,text,flags=re.M)
    else:text+='\n'+key+'='+value+'\n'
    env_path.write_text(text);env_path.chmod(0o600)
    print(json.dumps(result,indent=2))

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--project',default='csci599-509705')
    parser.add_argument('--store',default='assignment2-python-sites')
    parser.add_argument('--engine',default='assignment2-python-live')
    args=parser.parse_args()
    try:main(args.project,args.store,args.engine)
    except Exception as exc:raise SystemExit(str(exc)) from None
