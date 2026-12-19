import json
import math
import re
import unicodedata
from collections import Counter
from functools import cache
from pathlib import Path
from data.db import supabase

SEARCH_THRESHOLD = 0.2
SEARCH_LIMIT = 3   
SEARCH_RELATIVE = 0.5
ALIASES_PATH = Path(__file__).resolve().parent.parent / "data" / "aliases.json"

MATIERE_INDEX = {
    "math": "mathématiques", "ar": "arabe", "fr": "français", "svt": "sciences",
    "ei": "éducation islamique", "eng": "anglais", "info": "informatique", "ss": "sciences sociales",
    "cahiers": "cahiers", "stylos": "stylos", "geo": "géométrie", "papier": "papier",
    "protege": "protège-cahiers", "des": "dessin et loisirs", "crayons": "crayons",
    "fournitures": "fournitures",
}

# Noms affichés au visiteur
MATIERE_AFFICHEE = {
    "math": "Mathématiques", "ar": "Arabe", "fr": "Français", "svt": "Sciences (SVT)",
    "ei": "Éducation islamique", "eng": "Anglais", "info": "Informatique", "ss": "Sciences sociales",
    "cahiers": "Cahiers", "stylos": "Stylos", "geo": "Géométrie", "papier": "Papier",
    "protege": "Protège-cahiers", "des": "Dessin et loisirs", "crayons": "Crayons",
    "fournitures": "Fournitures",
}

_TRANSLATE = str.maketrans({
    "à": "a", "â": "a", "ä": "a", "á": "a", "ã": "a", "å": "a",
    "ç": "c",
    "é": "e", "è": "e", "ê": "e", "ë": "e",
    "î": "i", "ï": "i", "í": "i", "ì": "i",
    "ô": "o", "ö": "o", "ò": "o", "ó": "o", "õ": "o",
    "ù": "u", "û": "u", "ü": "u", "ú": "u",
    "ÿ": "y", "ý": "y", "ñ": "n", "œ": "oe", "æ": "ae", "ß": "ss",
    "أ": "ا", "إ": "ا", "آ": "ا", "ى": "ي", "ة": "ه",        # variantes de l'arabe
})

def load_items_pg() -> list[dict]:
    items, start, step = [], 0, 1000
    while True:
        rows = (supabase.table("produits")
                .select("id,type,niveau,titre,categorie,prix,quantite")
                .order("id")
                .range(start, start + step - 1)
                .execute()).data
        items += rows
        if len(rows) < step:
            return items
        start += step

def normalize(s: str) -> str:
    """"Mathématiques Niveau 2" -> "mathematiques niveau 2" """
    s = str(s).lower().translate(_TRANSLATE)
    s = "".join(c for c in s if unicodedata.category(c) != "Mn")
    return re.sub(r"[\W_]+", " ", s).strip()

_EXTRA_NAMES = {"maths": "math", "mathematique": "math", "sciences svt": "svt", "sciences": "svt",
                "sciences de la vie et de la terre": "svt", "protege cahiers": "protege",
                "protege cahier": "protege", "dessin": "des"}
_BY_NAME: dict[str, str] = {}
for _code in MATIERE_INDEX:
    _BY_NAME[_code] = _code
    _BY_NAME[normalize(MATIERE_INDEX[_code])] = _code
    _BY_NAME[normalize(MATIERE_AFFICHEE[_code])] = _code
_BY_NAME.update(_EXTRA_NAMES)


def matiere_code(cat) -> str:
    return _BY_NAME.get(normalize(cat or ""), "")


def niveau_num(v) -> int:
    """"6eme AEP" -> 6 ; 3 -> 3 ; vide -> 0"""
    m = re.match(r"\s*(\d+)", "" if v is None else str(v))
    return int(m.group(1)) if m else 0


@cache
def load_aliases() -> dict:
    """Charge data/aliases.json une seule fois. Fichier absent ou invalide : le moteur marche sans synonymes."""
    cache = {"map": {}, "max": 1, "stop": set()}
    try:
        raw = json.loads(ALIASES_PATH.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return cache
    if not isinstance(raw, dict):
        return cache

    for canon, variants in raw.items():
        if canon == "_stopwords":
            cache["stop"] = {normalize(w) for w in (variants or [])}
            continue
        c = normalize(canon)
        if not c:
            continue
        cache["map"][c] = c            # le mot officiel se remplace lui-même (évite qu'un alias plus court le casse)
        if isinstance(variants, str):
            variants = [variants]
        for v in variants or []:
            v = normalize(v)
            if v:
                cache["map"][v] = c
    cache["max"] = max([1] + [k.count(" ") + 1 for k in cache["map"]])
    return cache


def apply_aliases(text: str) -> str:
    """Remplace chaque mot ou expression par son équivalent officiel (une passe, expression la plus longue d'abord)."""
    al = load_aliases()
    tokens = text.split(" ") if text else []
    out, i, n = [], 0, len(tokens)
    while i < n:
        for length in range(min(al["max"], n - i), 0, -1):
            key = " ".join(tokens[i:i + length])
            if key in al["map"]:
                out.append(al["map"][key])
                i += length
                break
        else:
            out.append(tokens[i])
            i += 1
    return " ".join(out)


def remove_stopwords(text: str) -> str:
    stop = load_aliases()["stop"]
    return " ".join(w for w in text.split() if w not in stop)


def prepare(text: str) -> str:
    """Même traitement pour la question ET les articles = comparaison équitable."""
    return remove_stopwords(apply_aliases(normalize(text)))


def ngrams(text: str, sizes=(2, 3, 4)) -> Counter:
    """"livre" -> " livre " puis morceaux de 2, 3 et 4 caractères. Retourne {morceau: occurrences}."""
    out: Counter = Counter()
    for word in text.split():
        w = f" {word} "
        for n in sizes:
            for i in range(len(w) - n + 1):
                out[w[i:i + n]] += 1
    return out


def _int(v) -> int:
    try:
        return int(v)
    except (TypeError, ValueError):
        return 0


def type_code(t) -> str:
    t = normalize(t or "")
    return "livre" if t.startswith("livre") else ("" if t == "" else "papeterie")   # 'livre' et 'livres' acceptés


def item_text(it: dict) -> str:
    cat = str(it.get("categorie") or "")
    typ = type_code(it.get("type"))
    parts = [str(it.get("titre") or ""), MATIERE_INDEX.get(matiere_code(cat)) or cat]   # code connu ou nom tel quel
    if typ == "livre" and 1 <= niveau_num(it.get("niveau")) <= 6:
        parts.append(f"niveau {niveau_num(it.get('niveau'))}")
    parts.append(typ)
    return " ".join(p for p in parts if p)


def idf_value(N: int, df: int) -> float:
    """idf = log((N + 1) / (df + 1)) + 1"""
    return math.log((N + 1) / (df + 1)) + 1


def build_index(items: list[dict]) -> dict:
    """Un vecteur TF-IDF par article (poids = occurrences x idf) et sa longueur."""
    items = list(items)
    docs = [ngrams(prepare(item_text(it))) for it in items]
    df: Counter = Counter()
    for grams in docs:
        df.update(grams.keys())
    N = len(items)
    idf = {g: idf_value(N, d) for g, d in df.items()}

    vecs, norms = [], []
    for grams in docs:
        vec = {g: count * idf[g] for g, count in grams.items()}
        vecs.append(vec)
        norms.append(math.sqrt(sum(w * w for w in vec.values())))
    return {"items": items, "N": N, "idf": idf, "vecs": vecs, "norms": norms}


def query_vector(index: dict, query: str) -> tuple[dict, float]:
    """Vecteur TF-IDF de la question (un morceau inconnu des articles a df = 0)."""
    vec = {g: count * index["idf"].get(g, idf_value(index["N"], 0))
           for g, count in ngrams(prepare(query)).items()}
    return vec, math.sqrt(sum(w * w for w in vec.values()))


def cosine(q: dict, qn: float, d: dict, dn: float) -> float:
    """produit scalaire / (longueur question x longueur article), toujours entre 0 et 1."""
    if qn <= 0 or dn <= 0:
        return 0.0
    dot = sum(w * d[g] for g, w in q.items() if g in d)
    return max(0.0, min(1.0, dot / (qn * dn)))

def search_index(index: dict, query: str, *, threshold: float = SEARCH_THRESHOLD, limit: int = SEARCH_LIMIT,
                 max_price: float | None = None, type: str | None = None, matiere: str = "",
                 niveau: int | None = None, relative: float = SEARCH_RELATIVE,
                 only_available: bool = False) -> list[dict]:
    """Un niveau écrit dans la question ("niveau 2") est détecté et sert de filtre :
    les n-grammes seuls distinguent mal "niveau1" de "niveau2"."""
    wanted_type = type_code(type) if type else ""
    if niveau is None and (m := re.search(r"\bniveau([1-6])\b", prepare(query))):
        niveau = int(m.group(1))

    qv, qn = query_vector(index, query)
    hits = []
    for i, it in enumerate(index["items"]):
        score = cosine(qv, qn, index["vecs"][i], index["norms"][i])
        if score < threshold:
            continue

        prix = float(it["prix"])
        qte = _int(it.get("quantite"))
        if max_price is not None and prix > max_price:
            continue
        if only_available and qte <= 0:
            continue
        if wanted_type and type_code(it.get("type")) != wanted_type:
            continue
        if matiere and matiere_code(it.get("categorie")) != matiere:
            continue
        if niveau is not None and niveau_num(it.get("niveau")) != int(niveau):
            continue

        cat = str(it.get("categorie") or "")
        code = matiere_code(cat)
        hits.append({
            "id": it["id"], 
            "titre": str(it["titre"]),
            "type": type_code(it.get("type")),
            "matiere": code or cat,     
            "matiere_nom": MATIERE_AFFICHEE.get(code, cat),
            "niveau": niveau_num(it.get("niveau")) or None,
            "prix": prix,
            "quantite": qte,
            "disponible": qte > 0,
            "score": score,
        })

    hits.sort(key=lambda h: (-round(h["score"], 6), not h["disponible"], h["titre"], str(h["id"])))
    if hits and relative > 0:                                     
        mini = hits[0]["score"] * relative
        hits = [h for h in hits if h["score"] >= mini]
    hits = hits[:limit]
    for h in hits:
        h["score"] = round(h["score"], 4)
    return hits


def search_products(items: list[dict], query: str, **opts) -> list[dict]:
    return search_index(build_index(items), query, **opts)