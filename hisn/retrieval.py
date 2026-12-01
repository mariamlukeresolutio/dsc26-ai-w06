"""Runbook search over hisn/data/runbooks. You write this file."""
from __future__ import annotations

import re
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


DATA_DIR = Path(__file__).resolve().parent / "data" / "runbooks"


def _load_runbooks() -> list[dict]:
    runbooks: list[dict] = []
    for path in DATA_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"^---\s*\n(.*?)\n---\s*\n(.*)$", text, re.DOTALL)
        if not match:
            continue
        front_matter, body = match.groups()
        fields = {}
        for line in front_matter.splitlines():
            if ":" in line:
                key, value = line.split(":", 1)
                fields[key.strip()] = value.strip()
        runbooks.append({"id": fields["id"], "title": fields["title"], "body": body.strip()})
    return sorted(runbooks, key=lambda item: item["id"])


def search_runbooks(query: str, k: int = 3) -> list[dict]:
    """Search Hisn's SOC runbooks.

    Returns up to `k` results, each `{"id", "title", "snippet", "score"}`, best first, ties
    broken by ID ascending. `k` is clamped to 1-10. A blank (empty or whitespace-only) query
    returns `[]`. Any method is fine (TF-IDF, BM25, …); it must run offline and return the
    right runbook for clear queries. See README.md for the ten runbook IDs and topics.
    """
    if not isinstance(query, str) or not query.strip():
        return []

    try:
        limit = max(1, min(10, int(k)))
    except (TypeError, ValueError, OverflowError):
        limit = 3

    runbooks = _load_runbooks()
    if not runbooks:
        return []

    documents = [
        f"{item['title']} {item['title']} {item['title']} {item['body']}"
        for item in runbooks
    ]
    word_vectorizer = TfidfVectorizer(
        lowercase=True, stop_words="english",
        ngram_range=(1, 2), sublinear_tf=True,
    )
    word_matrix = word_vectorizer.fit_transform(documents + [query])
    word_scores = cosine_similarity(word_matrix[:-1], word_matrix[-1]).ravel()

    char_vectorizer = TfidfVectorizer(
        lowercase=True, analyzer="char_wb",
        ngram_range=(3, 5), sublinear_tf=True,
    )
    char_matrix = char_vectorizer.fit_transform(documents + [query])
    char_scores = cosine_similarity(char_matrix[:-1], char_matrix[-1]).ravel()

    ranked = []
    for index, item in enumerate(runbooks):
        score = float(word_scores[index] + 0.35 * char_scores[index])
        body = item["body"]
        snippet = body if len(body) <= 300 else body[:297].rstrip() + "..."
        ranked.append({
            "id": item["id"],
            "title": item["title"],
            "snippet": snippet,
            "score": round(score, 6),
        })

    ranked.sort(key=lambda item: (-item["score"], item["id"]))
    return ranked[:limit]
