import re
from dataclasses import dataclass

@dataclass(frozen=True)
class Features:
    live: bool
    code: bool
    synthesis: bool
    long: bool

    @classmethod
    def from_query(cls, query):
        q = query.lower()
        return cls(
            live=bool(re.search(r'\b(latest|current|today|recent|news|release|now|202[6-9])\b', q)),
            code=bool(re.search(r'```|\b(code|debug|implement|function|script|traceback|refactor|program)\b', q)),
            synthesis=bool(re.search(r'\b(summar\w*|compar\w*|trade.?offs?|design|synthesi\w*)\b', q)),
            long=len(query) > 1500)

def plan(features):
    agents = ['research']
    if features.code:
        agents.append('code')
    if features.synthesis or features.live or features.long:
        agents.append('summary')
    return agents

def route(role, features, evidence_chars=0, override=None):
    if override:
        if override not in ('cloudflare','nvidia'):
            raise ValueError('Unknown evaluation provider override')
        return override, 'Evaluation-only provider override for a matched-question comparison'
    complex_task = (role in ('code','synthesis') or features.long or evidence_chars > 10000)
    if complex_task:
        return 'nvidia', ('Capability: NVIDIA Nemotron for code analysis or final evidence/citation synthesis, a long query, or >10000 evidence characters; '
                             f'role={role}, code={features.code}, synthesis={features.synthesis}, '
                             f'long={features.long}, evidence_chars={evidence_chars}')
    return 'cloudflare', (f'Quota/capability: compact Llama model for bounded lookup on Cloudflare Free; role={role}, evidence_chars={evidence_chars}; '
                       'no capability threshold crossed')
