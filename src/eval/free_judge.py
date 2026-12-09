"""RAGAS modern API adapter with local embeddings and a guarded free-tier judge."""
import asyncio
import time
from openai import AsyncOpenAI
from ragas.embeddings.base import BaseRagasEmbedding
from ragas.llms import llm_factory
from ragas.llms.base import InstructorBaseRagasLLM
from src.cost_policy import BASE_URLS, require_free_access
from src.rag.embeddings import LocalEmbeddings
import os
import httpx

class LocalRagasEmbeddings(BaseRagasEmbedding):
    def __init__(self, model='all-MiniLM-L6-v2'):
        super().__init__()
        self.local=LocalEmbeddings(model)
    def embed_text(self,text,**kwargs):
        return self.local.embed_documents([text])[0]
    async def aembed_text(self,text,**kwargs):
        return await self.local.aembed_query(text)
    def embed_texts(self,texts,**kwargs):
        return self.local.embed_documents(texts)
    async def aembed_texts(self,texts,**kwargs):
        return await self.local.aembed_documents(texts)

class FreeJudge(InstructorBaseRagasLLM):
    def __init__(self, model, interval=8.0, transport=None):
        require_free_access('nvidia',model)
        self.model=model
        self.client=AsyncOpenAI(api_key=os.environ['NVIDIA_API_KEY'],
            base_url=BASE_URLS['nvidia'],timeout=90,max_retries=0,
            http_client=httpx.AsyncClient(transport=transport,trust_env=False,follow_redirects=False))
        # "openai" selects the compatibility protocol adapter only. The fixed URL
        # above is NVIDIA's endpoint; NVIDIA is the actual judge provider.
        self.delegate=llm_factory(model,provider='openai',client=self.client,
            max_tokens=3500,temperature=0.1,top_p=1.0,extra_body={'chat_template_kwargs': {'enable_thinking': False}},max_retries=1)
        self.lock=asyncio.Lock();self.last_call=0.;self.interval=interval;self.call_count=0
    def generate(self,prompt,response_model,**kwargs):
        raise RuntimeError('Use async judge evaluation')
    async def agenerate(self,prompt,response_model,**kwargs):
        require_free_access('nvidia',self.model)
        async with self.lock:
            await asyncio.sleep(max(0.,self.interval-(time.monotonic()-self.last_call)))
            self.last_call=time.monotonic();self.call_count+=1
            # SDK and instructor retry counts are bounded; no alternate service.
            return await self.delegate.agenerate(prompt,response_model,**kwargs)
    async def aclose(self):
        await self.client.close()
