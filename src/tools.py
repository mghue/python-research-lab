"""Role-specific tools. Submitted code is parsed, never executed."""
import ast
import asyncio
import json
import os
import re

from langchain_mcp_adapters.client import MultiServerMCPClient
from src.config import ROOT
from src.cost_policy import require_course_search
from src.mcp_server import INTERNAL_TOKEN

def analyze_code(query):
    match = re.search(r'```(?:python)?\s*\n(.*?)```', query, re.S)
    if not match:
        return {'note': 'No fenced Python supplied. Generate an example; no AST analysis performed.'}
    try:
        tree = ast.parse(match.group(1))
    except (SyntaxError, ValueError, RecursionError) as exc:
        return {'syntax_error': str(exc)[:300]}
    return {'functions': [n.name for n in ast.walk(tree) if isinstance(n, (ast.FunctionDef, ast.AsyncFunctionDef))],
            'imports': [ast.unparse(n) for n in ast.walk(tree) if isinstance(n, (ast.Import, ast.ImportFrom))],
            'async_functions': sum(isinstance(n, ast.AsyncFunctionDef) for n in ast.walk(tree)),
            'loops': sum(isinstance(n, (ast.For, ast.While, ast.AsyncFor)) for n in ast.walk(tree)),
            'note': 'Static structure only; no execution or correctness proof.'}

def source_outline(chunks):
    result = []
    for source in dict.fromkeys(c['source'] for c in chunks):
        # Only a basename from our retrieval metadata; never an arbitrary user path.
        allowed = {e['id'] for e in json.loads((ROOT/'data/manifest.json').read_text())['documents']}
        if source not in allowed:
            continue
        text = (ROOT/'data/corpus'/source).read_text()
        lines = text.splitlines()
        headings = [lines[i-1].strip() for i in range(1,len(lines))
                    if re.fullmatch(r'[=~-]{4,}', lines[i].strip()) and lines[i-1].strip()]
        result.append({'source': source, 'headings': headings[:35]})
    return result

class LiveTools:
    def __init__(self, httpx_client_factory=None):
        connection = {'transport': 'streamable_http',
            'url': 'http://127.0.0.1:'+os.getenv('PORT','8080')+'/mcp/',
            'headers': {'Authorization':'Bearer '+INTERNAL_TOKEN}, 'timeout':35}
        if httpx_client_factory is not None:
            connection['httpx_client_factory']=httpx_client_factory
        self.client = MultiServerMCPClient({'python-live-search':connection})
        self._search = None
        self._lock = asyncio.Lock()

    async def search(self, query, agent, emit):
        require_course_search()
        # Called by Research for discovery and Summary for independent verification.
        async with self._lock:
            if self._search is None:
                tools = await self.client.get_tools()
                self._search = next((t for t in tools if t.name == 'search_current_python'), None)
                if self._search is None:
                    raise RuntimeError('Shared search tool missing from MCP discovery')
        emit('trace', {'kind': 'mcp_tool_call', 'agent': agent, 'server': 'python-live-search',
             'tool': self._search.name, 'query': query})
        raw = await self._search.ainvoke({'query': query})
        # MCP adapters may return text blocks, strings, or an artifact tuple.
        if isinstance(raw, tuple):
            raw = raw[0]
        if isinstance(raw, list):
            raw = '\n'.join(b.get('text','') for b in raw if isinstance(b, dict))
        if isinstance(raw, str):
            try:
                raw = json.loads(raw)
            except json.JSONDecodeError:
                raise ValueError('Search returned non-JSON evidence') from None
        if not isinstance(raw, dict) or 'results' not in raw:
            raise ValueError('Search did not return results')
        results = []
        for i, row in enumerate(raw['results'][:4]):
            if isinstance(row, dict) and str(row.get('url','')).startswith(('https://','http://')):
                results.append({'id': f'web-{agent}-{i+1}', 'source': row.get('title','Web result'),
                    'url': row['url'], 'text': str(row.get('content',''))[:3500]})
        emit('trace', {'kind': 'mcp_tool_result', 'agent': agent, 'count': len(results)})
        return results
