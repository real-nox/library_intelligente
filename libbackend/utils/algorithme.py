import random
import re
from collections import Counter

from .text_utils import keywords, normalize    
from algo.regression_lineaire import LR_Model
from algo.random_forest_model import ForestModel
from algo.neural_network_model import MLPModel

def build_vocab(catalog: list[dict], size: int = 15) -> list[str]:
    count = Counter()
    for p in catalog:
        for w in keywords([p["titre"]]):
            if not re.search(r"\d", w):
                count[w] += 1
    # a word seen once teaches nothing; stable sort keeps first-seen order on ties, like PHP 8's arsort
    common = [(w, c) for w, c in count.items() if c >= 2]
    common.sort(key=lambda t: t[1], reverse=True)
    return [w for w, _ in common[:size]]


def features(title: str, vocab: list[str]) -> list[float]:
    """[pages/100, nb of '+', pack?, nb of words, word1?, word2?, ...]"""
    t = normalize(title)
    words = keywords([title])
    m = re.search(r"(\d+)\s*(?:p\b|pages?)", t)
    pages = int(m.group(1)) if m else 0
    x = [pages / 100, t.count("+"), 1 if "pack" in t else 0, len(words)]
    word_set = set(words)
    x += [1 if v in word_set else 0 for v in vocab]
    return x


def cross_error(X, y, factory, folds: int = 5) -> float:
    """Mean absolute error in DH. Fold = i % 5, like the PHP."""
    total = 0.0
    for fold in range(folds):
        train_idx = [i for i in range(len(X)) if i % folds != fold]
        test_idx = [i for i in range(len(X)) if i % folds == fold]
        model = factory().train([X[i] for i in train_idx], [y[i] for i in train_idx])
        total += sum(abs(model.predict(X[i]) - y[i]) for i in test_idx)
    return total / len(X)


def _dh(v: float) -> str:
    return f"{v:,.2f}".replace(",", " ").replace(".", ",") + " DH"


def price_reply(description: str, catalog: list[dict],
                linear: bool, forest: bool, neural: bool = False) -> str:
    if len(catalog) < 10:
        return "Il faut au moins 10 produits pour estimer un prix."

    catalog = list(catalog)
    random.Random(1).shuffle(catalog)
    catalog = catalog[:500]

    vocab = build_vocab(catalog)
    if not set(keywords([description])) & set(vocab):
        return "Je n'ai pas assez de produits comparables. Exemple : « estime prix cahier 200p »."

    X = [features(p["titre"], vocab) for p in catalog]
    y = [float(p["prix"]) for p in catalog]
    x = features(description, vocab)

    lines = [f"Estimation pour « {description} » ({len(catalog)} produits appris)"]
    for wanted, name, factory in [
        (linear, "Régression linéaire", LR_Model),
        (forest, "Random forest", ForestModel),
        (neural, "Réseau de neurones (MLP)", MLPModel),
    ]:
        if not wanted:
            continue
        pred = factory().train(X, y).predict(x)
        err = cross_error(X, y, factory)
        lines.append(f"{name} : {_dh(pred)} (erreur moyenne {_dh(err)})")

    lines.append("Estimation statistique, pas un prix de vente.")
    return "\n".join(lines)