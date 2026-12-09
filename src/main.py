import asyncio
import contextlib
import json
import os
import uuid
from pathlib import Path
from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, StreamingResponse, JSONResponse
from pydantic import BaseModel, Field, field_validator
from src.config import ROOT, Settings
from src.cost_policy import configuration_issues, FreeAccessUnverified
from src.mcp_server import create_server, mcp_app

@contextlib.asynccontextmanager
async def lifespan(application):
    server=create_server()
    mcp_app.application=server.streamable_http_app()
    async with server.session_manager.run():
        try:
            yield
        finally:
            engine=application.state.engine
            if engine is not None and hasattr(engine.providers,'aclose'):
                await engine.providers.aclose()
            application.state.engine=None

app = FastAPI(lifespan=lifespan,title='Python Research Lab', version='1.0.0')
app.mount('/mcp',mcp_app)
app.state.engine = None
app.state.engine_lock = asyncio.Lock()
app.state.capacity = asyncio.Semaphore(int(os.getenv('MAX_ACTIVE_REQUESTS','1')))

class ChatRequest(BaseModel):
    query: str = Field(min_length=1, max_length=12000)

    @field_validator('query')
    @classmethod
    def not_blank(cls, value):
        if not value.strip():
            raise ValueError('Enter a question')
        return value.strip()

@app.get('/')
async def index():
    return FileResponse(ROOT/'static/index.html')

@app.get('/healthz')
async def health():
    return {'status':'alive', 'state':'single-turn'}

@app.get('/readyz')
async def ready():
    cfg = Settings()
    missing = cfg.missing()
    index_ok = (Path(cfg.index_dir)/'manifest.json').exists()
    issues = configuration_issues(cfg)
    return JSONResponse({'ready':not issues and index_ok, 'missing_variables':missing,
        'free_access_issues':issues,'index_manifest_exists':index_ok}, status_code=200 if not issues and index_ok else 503)

async def get_engine():
    async with app.state.engine_lock:
        if app.state.engine is None:
            cfg = Settings()
            if cfg.missing():
                raise HTTPException(503, 'Set required environment variables: ' + ', '.join(cfg.missing()))
            issues=configuration_issues(cfg)
            if issues:
                raise HTTPException(503, 'Free-account setup needed: '+'; '.join(issues))
            try:
                from src.graph import Engine
                from src.providers import Providers
                from src.rag.retriever import Retriever
                from src.tools import LiveTools
                retriever = await asyncio.to_thread(Retriever, cfg)
                app.state.engine = Engine(retriever, Providers(cfg), LiveTools())
            except Exception as exc:
                raise HTTPException(503, 'Index or provider initialization failed: ' + type(exc).__name__) from None
        return app.state.engine

@app.post('/api/chat')
async def chat(body: ChatRequest, request: Request):
    engine = await get_engine()
    try:
        await asyncio.wait_for(app.state.capacity.acquire(), timeout=0.1)
    except TimeoutError:
        raise HTTPException(429,'The service is busy. Please retry shortly.') from None
    request_id = str(uuid.uuid4())

    async def response():
        queue = asyncio.Queue(maxsize=128)
        async def produce():
            try:
                async with asyncio.timeout(285):
                    async for item in engine.stream(body.query):
                        await queue.put(item)
            except Exception as exc:
                await queue.put({'event':'error','data':{'type':type(exc).__name__, 'message':'Request stopped or timed out.'}})
                await queue.put({'event':'done','data':{'status':'failed'}})
            finally:
                with contextlib.suppress(asyncio.QueueFull):
                    queue.put_nowait(None)
        task = asyncio.create_task(produce())
        try:
            yield ': connected\n\n'
            while True:
                if await request.is_disconnected():
                    break
                try:
                    item = await asyncio.wait_for(queue.get(), timeout=12)
                except TimeoutError:
                    yield ': heartbeat\n\n'
                    continue
                if item is None:
                    break
                data = dict(item['data'])
                data.pop('retrieved_contexts',None)  # Available to local RAGAS runner; omit large duplication on wire.
                data['request_id'] = request_id
                yield f'event: {item["event"]}\ndata: {json.dumps(data, ensure_ascii=False)}\n\n'
                if item['event'] == 'done':
                    break
        finally:
            task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await task
            app.state.capacity.release()
    return StreamingResponse(response(), media_type='text/event-stream',
        headers={'Cache-Control':'no-cache, no-transform', 'X-Accel-Buffering':'no', 'X-Request-ID':request_id})
