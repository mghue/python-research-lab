"""A real Streamable HTTP MCP endpoint shared by two LangGraph workers.
Per-process bearer credential confines the credit-consuming tool to this app.
"""
import secrets
from mcp.server.fastmcp import FastMCP
from src.live_search import VertexSearch

INTERNAL_TOKEN=secrets.token_urlsafe(32)
search_backend=VertexSearch()

def create_server():
    server=FastMCP('python-live-search',streamable_http_path='/',stateless_http=True,json_response=True)
    @server.tool()
    async def search_current_python(query: str) -> dict:
        """Search current official Python sites using the course Vertex website app."""
        if not query.strip() or len(query)>16000:
            raise ValueError('Search query must be nonempty and at most 16000 characters')
        return await search_backend.search(query)
    return server

class InternalOnly:
    def __init__(self, application):self.application=application
    async def __call__(self, scope, receive, send):
        if scope['type']=='http':
            headers=dict(scope.get('headers',[]))
            supplied=headers.get(b'authorization',b'').decode('latin1')
            if not secrets.compare_digest(supplied,'Bearer '+INTERNAL_TOKEN):
                await send({'type':'http.response.start','status':401,'headers':[(b'content-type',b'application/json')]})
                await send({'type':'http.response.body','body':b'{"error":"Internal MCP endpoint"}'})
                return
        await self.application(scope,receive,send)

mcp_app=InternalOnly(None)
