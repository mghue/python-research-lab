"""Build a fresh vector index. Publish completion manifest only after all batches succeed."""
import argparse
import hashlib
import json
from pathlib import Path
import chromadb
from src.rag.embeddings import LocalEmbeddings
from langchain_text_splitters import RecursiveCharacterTextSplitter
from src.config import ROOT, Settings

COLLECTION = 'python_docs'
CHUNK_SIZE, CHUNK_OVERLAP = 800, 120

def corpus_chunks():
    manifest = json.loads((ROOT / 'data/manifest.json').read_text())
    splitter = RecursiveCharacterTextSplitter(chunk_size=CHUNK_SIZE,
        chunk_overlap=CHUNK_OVERLAP, add_start_index=True,
        separators=['\n\n', '\n', ' ', ''])
    for entry in manifest['documents']:
        raw = (ROOT / 'data/corpus' / entry['id']).read_bytes()
        if hashlib.sha256(raw).hexdigest() != entry['sha256']:
            raise ValueError(f'Corpus checksum mismatch: {entry["id"]}')
        for i, chunk in enumerate(splitter.create_documents([raw.decode('utf-8')])):
            ident = f'{entry["id"]}:{i:04d}'
            yield ident, chunk.page_content, {'source': entry['id'], 'url': entry['source_url'],
                'start': chunk.metadata['start_index'], 'ordinal': i}

def main(rebuild=False):
    cfg = Settings()
    folder = Path(cfg.index_dir)
    if (folder / 'manifest.json').exists() and not rebuild:
        raise SystemExit('Index already complete. Use --rebuild to explicitly replace it.')
    folder.mkdir(parents=True, exist_ok=True)
    (folder / 'manifest.json').unlink(missing_ok=True)
    client = chromadb.PersistentClient(path=str(folder))
    if COLLECTION in [c.name for c in client.list_collections()]:
        client.delete_collection(COLLECTION)
    collection = client.create_collection(COLLECTION, metadata={'hnsw:space': 'cosine'})
    embedder = LocalEmbeddings(model=cfg.embedding_model)
    rows = list(corpus_chunks())
    for start in range(0, len(rows), 64):
        batch = rows[start:start+64]
        vectors = embedder.embed_documents([r[1] for r in batch])
        collection.add(ids=[r[0] for r in batch], documents=[r[1] for r in batch],
                       embeddings=vectors, metadatas=[r[2] for r in batch])
        print(f'Indexed {min(start+64, len(rows))}/{len(rows)}')
    record = {'embedding_model': cfg.embedding_model, 'chunks': len(rows),
              'corpus_sha256': hashlib.sha256((ROOT/'data/manifest.json').read_bytes()).hexdigest(),
              'chunk_size': CHUNK_SIZE, 'chunk_overlap': CHUNK_OVERLAP,
              'documents': len(json.loads((ROOT/'data/manifest.json').read_text())['documents'])}
    (folder / 'manifest.json').write_text(json.dumps(record, indent=2))

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--rebuild', action='store_true')
    main(parser.parse_args().rebuild)
