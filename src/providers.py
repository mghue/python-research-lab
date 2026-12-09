"""NVIDIA and Cloudflare generation via their fixed compatibility endpoints.
No request is sent to OpenAI. There is no paid endpoint or provider fallback.
"""
import asyncio
import os
import json
import time
import httpx
from langchain_openai import ChatOpenAI
from src.config import Settings
from src.routing import route
from src.cost_policy import provider_url, require_free_access

class ProviderChat(ChatOpenAI):
    """Normalize JSON-valued text deltas returned by Cloudflare's compatibility API.

    Some Cloudflare chunks encode text fragments as JSON values (numbers,
    booleans or containers). Re-encode only those fragments as text before
    LangChain validation. Null remains empty because it is also a protocol marker.
    """
    def _convert_chunk_to_generation_chunk(self, chunk, default_chunk_class, base_generation_info):
        choices=chunk.get('choices',[])
        normalized=[]
        for choice in choices:
            delta=choice.get('delta')
            if (self.model_name.startswith('@cf/') and isinstance(delta,dict)
                    and delta.get('content') is not None and not isinstance(delta['content'],str)):
                choice={**choice,'delta':{**delta,'content':json.dumps(delta['content'],ensure_ascii=False)}}
            normalized.append(choice)
        if choices:chunk={**chunk,'choices':normalized}
        return super()._convert_chunk_to_generation_chunk(chunk,default_chunk_class,base_generation_info)

class Providers:
    def __init__(self, cfg: Settings, transport=None):
        self.cfg = cfg
        self.models = {}
        choices=[('cloudflare',cfg.cloudflare_model),('nvidia',cfg.nvidia_model)]
        for provider,model in choices:
            require_free_access(provider,model)
        for provider,model in choices:
            require_free_access(provider,model)
            # Ignore OPENAI_API_KEY and OPENAI_BASE_URL even if set in the environment.
            self.models[provider] = ProviderChat(model=model,
                api_key=os.environ[provider.upper()+'_API_KEY'], base_url=provider_url(provider),
                http_async_client=httpx.AsyncClient(timeout=55,trust_env=False,follow_redirects=False,transport=transport),
                timeout=55,max_retries=0,max_tokens=1100,stream_usage=True,
                extra_body=({'chat_template_kwargs': {'enable_thinking': False}} if provider=='nvidia' else {}))
        # Per-instance quota contention control; upstream Free accounts enforce actual limits.
        self.locks = {name:asyncio.Lock() for name in self.models}
        self.cooldown = {name:0.0 for name in self.models}

    async def aclose(self):
        for model in self.models.values():
            await model.http_async_client.aclose()

    async def generate(self, role, features, system, prompt, emit, stats,
                       visible=False, override=None):
        provider,reason = route(role,features,len(prompt),override)
        model_id = self.cfg.nvidia_model if provider=='nvidia' else self.cfg.cloudflare_model
        require_free_access(provider,model_id)  # Recheck before every network call.
        emit('trace',{'kind':'llm_route','agent':role,'provider':provider,'model':model_id,
                      'reason':reason,'account_tier':'free','fallback':'disabled'})
        full=None; started=None; succeeded=False
        try:
            async with self.locks[provider]:
                if time.monotonic()<self.cooldown[provider]:
                    raise RuntimeError('Free quota cooldown active; retry later')
                started=time.perf_counter()
                try:
                    async for chunk in self.models[provider].astream([('system',system),('human',prompt)]):
                        full=chunk if full is None else full+chunk
                        content=chunk.content
                        if isinstance(content,list):
                            content=''.join(b.get('text','') for b in content if isinstance(b,dict) and b.get('type')=='text')
                        if visible and content:emit('token',{'text':content})
                    succeeded=True
                except Exception as exc:
                    if getattr(exc,'status_code',None)==429:
                        self.cooldown[provider]=time.monotonic()+60
                        emit('trace',{'kind':'quota_exhausted','agent':role,'provider':provider,
                            'message':'Free quota reached; stopped without paid fallback. Retry after quota resets.'})
                    raise
        finally:
            elapsed=(time.perf_counter()-started)*1000 if started is not None else 0.0
            stats['llm_ms']+=elapsed
            usage=getattr(full,'usage_metadata',None) or {}
            call={'agent':role,'provider':provider,'model':model_id,'ms':round(elapsed,2),
                  'input_tokens':usage.get('input_tokens'),'output_tokens':usage.get('output_tokens'),
                  'estimated_usd':0.0,'account_tier':'free','usage_available':bool(usage),
                  'succeeded':succeeded,'cost_basis':'operator-confirmed free plan, no paid fallback'}
            stats['calls'].append(call);emit('trace',{'kind':'llm_usage',**call})
        if full is None:raise RuntimeError('Empty provider stream')
        content=full.content
        if isinstance(content,list):
            content=''.join(b.get('text','') for b in content if isinstance(b,dict) and b.get('type')=='text')
        if not str(content).strip():raise RuntimeError('Provider returned no answer text')
        return content
