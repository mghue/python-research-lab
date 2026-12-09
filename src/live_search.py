"""Search-only Vertex website retrieval of externally updated Python sites.
No summaries/answers, Gemini model, uploaded frozen corpus, or user URL fetching.
"""
import asyncio
import os
import subprocess
import html
import re
from urllib.parse import urlsplit
import httpx
from src.cost_policy import require_course_search

ALLOWED_HOSTS = {'python.org','www.python.org','docs.python.org','peps.python.org'}

def plain(text):
    return html.unescape(re.sub(r'<[^>]*>','',str(text)))[:3500]

def adc_token():
    import google.auth
    from google.auth.transport.requests import Request
    try:
        credentials,_=google.auth.default(scopes=['https://www.googleapis.com/auth/cloud-platform'])
    except google.auth.exceptions.DefaultCredentialsError:
        # Explicit local development mode only; never invoke a CLI in Cloud Run.
        if os.getenv('LOCAL_GCLOUD_AUTH','false').lower()!='true' or os.getenv('K_SERVICE'):
            raise
        return subprocess.run(['gcloud','auth','print-access-token','--project',os.environ['GCP_PROJECT_ID']],
            capture_output=True,text=True,check=True,timeout=15).stdout.strip()
    credentials.refresh(Request())
    return credentials.token

class VertexSearch:
    def __init__(self, transport=None, token_provider=adc_token):
        self.transport=transport
        self.token_provider=token_provider

    async def search(self, query):
        config=require_course_search()  # Recheck coverage before every Google request.
        token=await asyncio.to_thread(self.token_provider)
        async with httpx.AsyncClient(timeout=30,trust_env=False,follow_redirects=False,transport=self.transport) as client:
            response=await client.post('https://discoveryengine.googleapis.com/v1/'+config+':search',
                headers={'Authorization':'Bearer '+token,'x-goog-user-project':config.split('/')[1]},
                json={'query':query,'pageSize':4,
                      'contentSearchSpec':{'snippetSpec':{'returnSnippet':True}}})
            response.raise_for_status()
            body=response.json()
        rows=[]
        for item in body.get('results',[]):
            data=item.get('document',{}).get('derivedStructData',{})
            url=data.get('link','')
            parsed=urlsplit(url)
            if parsed.scheme!='https' or parsed.hostname not in ALLOWED_HOSTS:
                continue
            snippets=[plain(s.get('snippet','')) for s in data.get('snippets',[])
                      if s.get('snippetStatus') in (None,'SUCCESS')]
            content='\n'.join(s for s in snippets if s.strip())
            if content:
                rows.append({'title':plain(data.get('title','Python website')),'url':url,'content':content})
        return {'results':rows,'retrieval':'Vertex website index; Google index freshness may lag the website',
                'generative_answers':False}
