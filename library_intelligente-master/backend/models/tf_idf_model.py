import math
from collections import Counter

from utils.text_utils import keywords


def similar_products(ref: dict, catalog: list[dict], limit: int = 3) -> list[dict]:
    docs = {p["id"]: keywords([p["titre"] + " " + (p.get("categorie") or "")]) for p in catalog}

    df = Counter(w for words in docs.values() for w in words)
    n_docs = len(docs)

    def vector(words: list[str]) -> dict[str, float]:
        return {w: math.log((1 + n_docs) / (1 + df[w])) + 1 for w in words}

    norm = lambda v: math.sqrt(sum(x * x for x in v.values()))

    a = vector(docs[ref["id"]])
    na = norm(a)
    if na == 0:
        return []

    scored = []
    for p in catalog:
        if p["id"] == ref["id"] or int(p["quantite"]) <= 0:
            continue
        b = vector(docs[p["id"]])
        dot = sum(x * b.get(w, 0.0) for w, x in a.items())
        if dot > 0:
            scored.append({"product": p, "score": dot / (na * norm(b))})

    scored.sort(key=lambda d: d["score"], reverse=True) 
    return scored[:limit]