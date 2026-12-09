"""Local CPU embeddings: no paid service, API key or cloud account."""
import asyncio
import threading
from chromadb.utils.embedding_functions import ONNXMiniLM_L6_V2
from src.config import ROOT

LOCAL_MODEL = 'all-MiniLM-L6-v2'

class LocalEmbeddings:
    def __init__(self, model=LOCAL_MODEL):
        if model != LOCAL_MODEL:
            raise ValueError('Only the free local embedding model is enabled')
        self.function = ONNXMiniLM_L6_V2(preferred_providers=['CPUExecutionProvider'])
        # Keep model files inside the project; package them into the deployment image.
        self.function.DOWNLOAD_PATH = ROOT/'data/embedding_model'
        self._lock = threading.Lock()

    def embed_documents(self, texts):
        # Initial use downloads public model weights. Inference then runs locally.
        with self._lock:
            return [v.tolist() for v in self.function(texts)]

    async def aembed_documents(self, texts):
        return await asyncio.to_thread(self.embed_documents, texts)

    async def aembed_query(self, text):
        return (await self.aembed_documents([text]))[0]
