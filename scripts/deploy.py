"""Deploy only with verified Free API accounts and current course GCP credit."""
import argparse
import json
import os
import subprocess
import sys
from datetime import datetime,date
from pathlib import Path
from zoneinfo import ZoneInfo
from dotenv import dotenv_values

ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from src.config import Settings
from src.cost_policy import configuration_issues,FreeAccessUnverified


def run(*args,input=None,check=True,capture=False):
    return subprocess.run(['gcloud',*args],input=input,text=True,check=check,cwd=ROOT,
        stdout=subprocess.PIPE if capture else None,stderr=subprocess.PIPE if capture else None)


def check_credit(project,env,today=None):
    today=today or datetime.now(ZoneInfo('America/Los_Angeles')).date()
    record=json.loads((ROOT/'docs/cloud-readiness.json').read_text())
    if project!=record['project_id'] or not record.get('remaining_credit_verified'):
        raise FreeAccessUnverified('Project has no verified course-credit record')
    try:
        checked=date.fromisoformat(env.get('GCP_CREDIT_CHECKED_ON',''))
        expiry=date.fromisoformat(env.get('GCP_CREDIT_EXPIRY',''))
        remaining=float(env.get('GCP_CREDIT_REMAINING_USD',''))
    except (ValueError,TypeError):
        raise FreeAccessUnverified('Fill current GCP_CREDIT_CHECKED_ON, REMAINING_USD and EXPIRY from Billing > Credits') from None
    if checked!=today or expiry<=today or remaining<10 or remaining>50:
        raise FreeAccessUnverified('Credit must be checked today, unexpired, and between USD 10 and the supplied USD 50 allowance')
    if expiry>date.fromisoformat(record['credit_end_date']):
        raise FreeAccessUnverified('Credit expiry cannot exceed the verified course allowance')
    return {'remaining_usd_as_confirmed':remaining,'checked_on':str(checked),'expiry':str(expiry),
            'reserve_usd':10,'note':'Operator-supplied current balance; this is not an automatic billing cutoff'}


def deploy(project,region,service):
    env={**dotenv_values(ROOT/'.env'),**os.environ}
    cfg=Settings()
    issues=configuration_issues(cfg)
    if issues:raise FreeAccessUnverified('Free-account setup needed: '+'; '.join(issues))
    credit=check_credit(project,env)
    manifest_path=ROOT/'chroma_index/manifest.json'
    if not manifest_path.exists():raise SystemExit('Run python -m src.rag.ingest first')
    manifest=json.loads(manifest_path.read_text())
    if manifest['embedding_model']!=cfg.embedding_model:raise SystemExit('Rebuild index with the configured local model')
    if not (ROOT/'data/embedding_model/onnx/model.onnx').exists():
        raise SystemExit('Local model weights missing; run local ingestion first')
    # Do not allocate anything before all free-account, credit and artifact checks pass.
    suffix=['--project',project,'--quiet']
    run('services','enable','run.googleapis.com','cloudbuild.googleapis.com',
        'artifactregistry.googleapis.com','secretmanager.googleapis.com','iam.googleapis.com','discoveryengine.googleapis.com',*suffix)
    repo='assignment2'
    if run('artifacts','repositories','describe',repo,'--location',region,*suffix,check=False,capture=True).returncode:
        run('artifacts','repositories','create',repo,'--repository-format=docker','--location',region,*suffix)
    sa_name='assignment2-runtime';account=f'{sa_name}@{project}.iam.gserviceaccount.com'
    if run('iam','service-accounts','describe',account,*suffix,check=False,capture=True).returncode:
        run('iam','service-accounts','create',sa_name,*suffix)
    # Grant only search and quota-project use, not the broad Discovery Engine User role.
    role='assignment2Search'
    permissions='discoveryengine.servingConfigs.search,serviceusage.services.use'
    verb='update' if run('iam','roles','describe',role,*suffix,check=False,capture=True).returncode==0 else 'create'
    run('iam','roles',verb,role,'--title=Assignment 2 website search','--permissions='+permissions,'--stage=GA',*suffix)
    run('projects','add-iam-policy-binding',project,'--member=serviceAccount:'+account,
        '--role=projects/'+project+'/roles/'+role,*suffix)
    bindings=[]
    for key in ['NVIDIA_API_KEY','CLOUDFLARE_API_KEY']:
        name=service+'-'+key.lower().replace('_','-')
        if run('secrets','describe',name,*suffix,check=False,capture=True).returncode:
            run('secrets','create',name,'--replication-policy=automatic',*suffix)
        version=run('secrets','versions','add',name,'--data-file=-','--format=value(name)',
            *suffix,input=env[key],capture=True).stdout.strip().split('/')[-1]
        if not version.isdigit():raise RuntimeError('Could not determine the secret version')
        run('secrets','add-iam-policy-binding',name,'--member=serviceAccount:'+account,
            '--role=roles/secretmanager.secretAccessor',*suffix)
        bindings.append(f'{key}={name}:{version}')
    tag=datetime.now().strftime('%Y%m%d%H%M%S')
    image=f'{region}-docker.pkg.dev/{project}/{repo}/{service}:{tag}'
    run('builds','submit','--tag',image,*suffix)
    settings={'NVIDIA_MODEL':cfg.nvidia_model,'CLOUDFLARE_MODEL':cfg.cloudflare_model,
        'NVIDIA_ACCOUNT_TIER':'free','CLOUDFLARE_ACCOUNT_TIER':'free',
        'EMBEDDING_MODEL':cfg.embedding_model,'CHROMA_PERSIST_DIR':'/app/chroma_index',
        'RETRIEVAL_K':str(cfg.k),'MAX_ACTIVE_REQUESTS':'1','RAGAS_DO_NOT_TRACK':'true'}
    settings.update({key:env[key] for key in ['CLOUDFLARE_ACCOUNT_ID','VERTEX_SEARCH_SERVING_CONFIG',
        'GCP_PROJECT_ID','GCP_CREDIT_CHECKED_ON','GCP_CREDIT_REMAINING_USD','GCP_CREDIT_EXPIRY']})
    settings['VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED']='true'
    run('run','deploy',service,'--image',image,'--region',region,'--platform=managed',
        '--allow-unauthenticated','--service-account',account,'--memory=1Gi','--cpu=1',
        '--concurrency=1','--timeout=300','--min-instances=0','--max-instances=1','--cpu-throttling',
        '--set-secrets',','.join(bindings),'--set-env-vars',','.join(k+'='+v for k,v in settings.items()),*suffix)
    url=run('run','services','describe',service,'--region',region,'--format=value(status.url)',*suffix,capture=True).stdout.strip()
    (ROOT/'docs/deployment.json').write_text(json.dumps({'url':url,'project':project,'region':region,
        'service':service,'image':image,'credit_declaration':credit},indent=2)+'\n')
    print('Deployment URL:',url)
    print('Complete docs/verification.md. Monitor course credit; max instances is not a dollar cap.')

if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--project',default='csci599-509705');p.add_argument('--region',default='us-west1');p.add_argument('--service',default='python-research-lab')
    a=p.parse_args()
    try:deploy(a.project,a.region,a.service)
    except FreeAccessUnverified as exc:raise SystemExit(str(exc)) from None
