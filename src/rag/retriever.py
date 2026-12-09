import asyncio
import hashlib
import json
from pathlib import Path
import chromadb
from langchain_core.runnables import RunnableLambda
from src.rag.embeddings import LocalEmbeddings
from src.config import ROOT, Settings
from src.rag.ingest import COLLECTION, CHUNK_SIZE, CHUNK_OVERLAP

class Retriever:
    def __init__(self, cfg: Settings, embeddings=None):
        self.cfg = cfg
        manifest = json.loads((Path(cfg.index_dir) / 'manifest.json').read_text())
        if manifest['embedding_model'] != cfg.embedding_model:
            raise ValueError('Embedding model changed; rebuild the index')
        if manifest.get('chunk_size')!=CHUNK_SIZE or manifest.get('chunk_overlap')!=CHUNK_OVERLAP:
            raise ValueError('Chunk settings changed; rebuild the index')
        fingerprint = hashlib.sha256((ROOT/'data/manifest.json').read_bytes()).hexdigest()
        if manifest['corpus_sha256'] != fingerprint:
            raise ValueError('Corpus changed; rebuild the index')
        self.client = chromadb.PersistentClient(path=cfg.index_dir)
        self.collection = self.client.get_collection(COLLECTION)
        if self.collection.count() != manifest['chunks'] or not manifest['chunks']:
            raise ValueError('Incomplete vector index; rebuild it')
        self.embeddings = embeddings or LocalEmbeddings(model=cfg.embedding_model)
        # LCEL retrieve -> augment. Worker generation follows this chain.
        self.chain = RunnableLambda(self.search) | RunnableLambda(self.augment)

    async def search(self, query):
        vector = await self.embeddings.aembed_query(query)
        result = await asyncio.to_thread(self.collection.query,
            query_embeddings=[vector], n_results=min(self.cfg.k, self.collection.count()))
        return [dict(id=ident, text=text, **meta, distance=distance)
                for ident, text, meta, distance in zip(result['ids'][0], result['documents'][0],
                    result['metadatas'][0], result['distances'][0])]

    @staticmethod
    def augment(chunks):
        return {'chunks': chunks, 'context': '\n\n'.join(
            f'[{c["id"]}] {c["source"]}\n{c["text"]}' for c in chunks)}

    async def retrieve(self, query):
        return await self.chain.ainvoke(query)
