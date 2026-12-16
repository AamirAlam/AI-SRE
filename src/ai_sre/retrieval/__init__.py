import math
import re
from collections import Counter
from hashlib import sha256
from pathlib import Path

_CORPUS = (
    ("http-500.md", "runbook"),
    ("earlier-incident.md", "historical"),
)
_TOKEN = re.compile(r"[a-z0-9]+(?:[._/-][a-z0-9]+)*")


def search(org: str, service: str, environment: str, query: str) -> list[dict]:
    if (org, service, environment) != ("pilot", "checkout", "staging"):
        return []
    # The pilot corpus has two reviewed, single-section Markdown documents.
    # Read the current bytes on each search so edits and removals take effect.
    documents = []
    for name, kind in _CORPUS:
        path = Path(__file__).with_name(name)
        try:
            raw = path.read_bytes()
        except FileNotFoundError:
            continue
        if not raw.isascii() or len(raw) > 600:
            continue
        heading, _, excerpt = raw.decode().partition("\n")
        if not heading.startswith("# ") or not 0 < len(excerpt.strip()) <= 600:
            continue
        documents.append(
            (
                {
                    "document": name,
                    "kind": kind,
                    "revision": sha256(raw).hexdigest(),
                    "heading": heading[2:],
                    "lines": [1, len(raw.splitlines())],
                    "excerpt": excerpt.strip(),
                },
                Counter(_TOKEN.findall(raw.decode().lower())),
            )
        )
    if not documents:
        return []
    count = len(documents)
    average_length = sum(words.total() for _, words in documents) / count
    scored = []
    for document, words in documents:
        score = 0.0
        for term in set(_TOKEN.findall(query.lower())):
            frequency = words[term]
            if frequency:
                matches = sum(term in other for _, other in documents)
                idf = math.log1p((count - matches + 0.5) / (matches + 0.5))
                norm = 1.2 * (0.25 + 0.75 * words.total() / average_length)
                score += idf * frequency * 2.2 / (frequency + norm)
        if score:
            scored.append((score, document))
    return [doc for _, doc in sorted(scored, key=lambda pair: -pair[0])]
