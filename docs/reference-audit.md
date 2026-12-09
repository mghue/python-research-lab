# Reference-answer review

The twelve compact references in data/eval_questions.json were drafted with AI assistance. Codex reviewed their central claims against the pinned source files on 2026-10-26. This is an assisted source check, not an independent human benchmark or a claim that the references cover every edge case. The fixed references were not changed during the scored run.

| IDs | Source | Review |
|---|---|---|
| q01 | tutorial__errors.rst | try/except matching, else on normal try completion, and finally during statement exit are supported. |
| q02 | library__asyncio-task.rst | TaskGroup sibling cancellation, waiting, grouped exceptions, and KeyboardInterrupt/SystemExit handling are supported. |
| q03, q11 | library__sqlite3.rst | Bound values via qmark/named placeholders are supported. A one-element tuple supplies one positional value; connections should be closed. Placeholders are for values, not arbitrary SQL identifiers. |
| q04 | library__csv.rst | The newline='' footnote explicitly discusses embedded newlines and extra carriage returns on CRLF platforms. |
| q05 | library__functools.rst | Dictionary-backed caching, hashable arguments, cache management and inappropriate impure/distinct-object calls are supported. The short reference describes the bounded default; maxsize=None is the documented unbounded option. |
| q06 | tutorial__venv.rst | Separate environments resolve conflicting package-version requirements. Retrieval instead found relevant library__venv.rst chunks; this explains the earlier source-hit miss without proving a semantic miss. |
| q07 | library__dataclasses.rst | A default factory is a zero-argument callable. The mutable-default examples explain separate per-instance lists. |
| q08 | library__contextlib.rst | Exactly one yielded value, resumption after the with block, injected body exceptions, and cleanup through try/finally are supported. |
| q09 | library__json.rst | dumps returns JSON-formatted str; loads accepts str/bytes/bytearray and returns Python values. |
| q10 | library__threading.rst | The standard-GIL limitation, process-based CPU parallelism and I/O usefulness of threads are supported. The reference also mentions the true Python 3.13 experimental free-threaded option; that extra fact is not stated in this pinned threading file. |
| q12 | tutorial__classes.rst | Generators retain local/execution state, resume on next, and raise StopIteration on exhaustion. |

The q10 free-threading caveat is independently documented in Python 3.13's What's New page, but that page is outside the indexed 40-document corpus. This is a known reference/corpus coverage limitation and can reduce measured context recall. The experiment deliberately keeps the fixed reference and corpus unchanged rather than editing the benchmark after observing scores.

For interpretation, all three generation modes share the same retriever and settings. Context precision/recall differences should not be credited to different retrieval implementations; judge stochasticity or differences in returned context/order must be considered. Manually inspect citation validity and claim support alongside the four aggregate scores.

External primary reference: [Python 3.13 free-threaded CPython](https://docs.python.org/3.13/whatsnew/3.13.html#free-threaded-cpython).
