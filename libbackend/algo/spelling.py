"""Correction des fautes (distance de Levenshtein) et recherche d'un produit."""
import re

from rapidfuzz.distance import Levenshtein

from utils.text_utils import keywords


def correct_words(words: list[str], catalog: list[dict]) -> list[str]:
    vocab = keywords([p["titre"] + " " + (p.get("categorie") or "") for p in catalog])
    vocab_set = set(vocab)

    def fix(w: str) -> str:
        if not re.fullmatch(r"[a-z]{4,}", w) or w in vocab_set:
            return w
        best, best_dist = w, (2 if len(w) >= 7 else 1) + 1   # distance max : 1 (< 7 lettres) ou 2
        for v in vocab:
            d = Levenshtein.distance(w, v)
            if d < best_dist:                                # strict : le premier meilleur gagne
                best, best_dist = v, d
        return best

    return [fix(w) for w in words]


def find_product(msg: str, catalog: list[dict]) -> dict | None:
    """Produit dont le titre contient le plus de mots du message."""
    words = set(correct_words(keywords([msg]), catalog))
    best, best_score = None, 0
    for p in catalog:
        score = len(words & set(keywords([p["titre"]])))
        if score > best_score:
            best, best_score = p, score
    return best
