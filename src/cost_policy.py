"""Operator-verified free generation; course-credit-only Google search.
Declarations are not a billing API or an automatic dollar cutoff.
"""
import os
import re
from datetime import date, datetime
from zoneinfo import ZoneInfo

class FreeAccessUnverified(RuntimeError):
    pass

FREE_MODELS = {'nvidia': {'nvidia/nemotron-3.5-lightning-30b-a3b'},
               'cloudflare': {'@cf/meta/llama-3.1-8b-instruct-fp8-fast'}}
BASE_URLS = {'nvidia': 'https://integrate.api.nvidia.com/v1/'}

def provider_url(service):
    if service == 'cloudflare':
        account = os.getenv('CLOUDFLARE_ACCOUNT_ID','')
        if not re.fullmatch(r'[a-fA-F0-9]{32}',account):
            raise FreeAccessUnverified('Set a valid CLOUDFLARE_ACCOUNT_ID from the account dashboard')
        return f'https://api.cloudflare.com/client/v4/accounts/{account}/ai/v1/'
    if service not in BASE_URLS:
        raise FreeAccessUnverified('Unknown generation provider')
    return BASE_URLS[service]

def require_free_access(service, model=None):
    if service not in FREE_MODELS:
        raise FreeAccessUnverified('Unknown or unverified generation service: '+service)
    if os.getenv(service.upper()+'_ACCOUNT_TIER','unverified').strip().lower() != 'free':
        raise FreeAccessUnverified(service+': confirm free allowance and no paid overage, then set '+
            service.upper()+'_ACCOUNT_TIER=free locally. Paid and unverified accounts are blocked.')
    if not os.getenv(service.upper()+'_API_KEY'):
        raise FreeAccessUnverified('Missing '+service.upper()+'_API_KEY')
    if model not in FREE_MODELS[service]:
        raise FreeAccessUnverified(service+': exact model is not approved for this free-only configuration')
    provider_url(service)

def require_course_search():
    if os.getenv('VERTEX_SEARCH_COURSE_CREDIT_CONFIRMED','false').lower() != 'true':
        raise FreeAccessUnverified('Vertex search is blocked until course-credit coverage is confirmed')
    project = os.getenv('GCP_PROJECT_ID','')
    config = os.getenv('VERTEX_SEARCH_SERVING_CONFIG','')
    pattern = r'projects/([^/]+)/locations/global/collections/default_collection/engines/[^/]+/servingConfigs/[^/]+'
    match = re.fullmatch(pattern,config)
    if not match or match[1] != project:
        raise FreeAccessUnverified('Set VERTEX_SEARCH_SERVING_CONFIG for a global website-search app in GCP_PROJECT_ID')
    try:
        expiry=date.fromisoformat(os.getenv('GCP_CREDIT_EXPIRY',''))
        remaining=float(os.getenv('GCP_CREDIT_REMAINING_USD','0'))
        checked=date.fromisoformat(os.getenv('GCP_CREDIT_CHECKED_ON',''))
    except ValueError:
        raise FreeAccessUnverified('Verify and record course-credit date, balance and expiry') from None
    today=datetime.now(ZoneInfo('America/Los_Angeles')).date()
    if expiry<=today or not 10<=remaining<=50 or checked>today:
        raise FreeAccessUnverified('Course credit is expired or its declared balance is outside the permitted range')
    # Keep long-lived deployments from using indefinitely stale balance evidence.
    if (today-checked).days>7:
        raise FreeAccessUnverified('Recheck course-credit balance: the last declaration is over seven days old')
    return config

def configuration_issues(cfg):
    issues=[]
    for service,model in [('nvidia',cfg.nvidia_model),('cloudflare',cfg.cloudflare_model)]:
        try:require_free_access(service,model)
        except FreeAccessUnverified as exc:issues.append(str(exc))
    try:require_course_search()
    except FreeAccessUnverified as exc:issues.append(str(exc))
    return issues
