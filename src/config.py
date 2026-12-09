import os
from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[1]
load_dotenv(ROOT / '.env')
os.environ.setdefault('RAGAS_DO_NOT_TRACK','true')
os.environ.setdefault('ANONYMIZED_TELEMETRY','False')

@dataclass(frozen=True)
class Settings:
    nvidia_model: str = field(default_factory=lambda: os.getenv('NVIDIA_MODEL', 'nvidia/nemotron-3.5-lightning-30b-a3b'))
    cloudflare_model: str = field(default_factory=lambda: os.getenv('CLOUDFLARE_MODEL', '@cf/meta/llama-3.1-8b-instruct-fp8-fast'))
    embedding_model: str = field(default_factory=lambda: os.getenv('EMBEDDING_MODEL', 'all-MiniLM-L6-v2'))
    index_dir: str = field(default_factory=lambda: os.getenv('CHROMA_PERSIST_DIR', str(ROOT / 'chroma_index')))
    k: int = field(default_factory=lambda: int(os.getenv('RETRIEVAL_K', '6')))

    def missing(self):
        return [key for key in ('NVIDIA_API_KEY', 'CLOUDFLARE_API_KEY', 'CLOUDFLARE_ACCOUNT_ID', 'VERTEX_SEARCH_SERVING_CONFIG')
                if not os.getenv(key)]
