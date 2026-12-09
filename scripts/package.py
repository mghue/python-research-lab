"""Package source from an explicit allowlist; omit .env, caches and vector artifacts."""
from pathlib import Path
from zipfile import ZipFile,ZIP_DEFLATED

ROOT=Path(__file__).resolve().parents[1]
FILES={'FREE_ONLY.md','README.md','PROCESS_LOG.md','requirements.txt','requirements-eval.txt','requirements-lock.txt',
       '.env.example','.gitignore','.dockerignore','.gcloudignore','Dockerfile'}
DIRS={'src','static','scripts','tests','docs','data'}

def package():
    path=ROOT.parent/'python-research-lab-source.zip'
    with ZipFile(path,'w',ZIP_DEFLATED) as archive:
        for f in sorted(ROOT.rglob('*')):
            if not f.is_file():continue
            relative=f.relative_to(ROOT)
            if any(part.startswith('.') or part=='__pycache__' for part in relative.parts) and str(relative) not in FILES:continue
            if 'embedding_model' in relative.parts or f.name=='interface-preview.png':continue
            if relative.parts[0] not in DIRS and str(relative) not in FILES:continue
            if f.suffix in {'.pyc','.zip'} or f.name.startswith('.env') and f.name!='.env.example':continue
            archive.write(f,Path(ROOT.name)/relative)
    print(path)

if __name__=='__main__':package()
