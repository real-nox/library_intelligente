import re

_ACCENTS = str.maketrans({
    "à": "a", "â": "a", "ä": "a", "é": "e", "è": "e", "ê": "e", "ë": "e", "î": "i", "ï": "i",
    "ô": "o", "ö": "o", "ù": "u", "û": "u", "ü": "u", "ç": "c", "’": "'",
})
_STOP = {"les", "des", "une", "pour", "avec", "est", "que", "qui", "avez", "vous", "cherche", "veux",
         "voudrais", "prix", "combien", "livre", "article", "produit", "disponible", "bonjour", "svp",
         "merci", "le", "la", "de", "du", "un", "et", "en", "je", "il", "dh"}


def normalize(s: str) -> str:
    return str(s).lower().translate(_ACCENTS)


def keywords(words: list[str]) -> list[str]:
    out = []
    for w in words:
        for p in re.split(r"[\W_]+", normalize(w)):
            if len(p) > 3:
                p = re.sub(r"[sx]$", "", p)
            if len(p) >= 2 and p not in _STOP:
                out.append(p)
    return list(dict.fromkeys(out))                       #