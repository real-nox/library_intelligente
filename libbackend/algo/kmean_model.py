import math
import numpy as np
from sklearn.cluster import KMeans

def _scale(values):
    """Center and reduce (population std, ddof=0, zero std replaced by 1, like the PHP's ?: 1)."""
    v = np.asarray(values, dtype=float)
    sd = v.std()
    return (v - v.mean()) / (sd if sd else 1.0)


def kmeans_labels(points, k: int = 3):
    """points: array of shape (n, 2) = [scaled log price, scaled log stock]."""
    points = np.asarray(points, dtype=float)

    order = sorted(range(len(points)), key=lambda i: tuple(points[i]))
    centers = np.array([points[order[int((len(order) - 1) * c / (k - 1))]] for c in range(k)])

    km = KMeans(
        n_clusters=k,init=centers,n_init="auto",max_iter=50,algorithm="lloyd",
    )
    return km.fit_predict(points)


def _dh(v: float) -> str:
    return f"{v:,.2f}".replace(",", " ").replace(".", ",")


def kmeans_reply(catalog: list[dict], product: dict | None = None) -> str:
    if len(catalog) < 3:
        return "Il faut au moins 3 produits."

    price = _scale([math.log1p(float(p["prix"])) for p in catalog])
    stock = _scale([math.log1p(max(0, int(p["quantite"]))) for p in catalog])
    labels = kmeans_labels(np.column_stack([price, stock]))

    groups = {}
    for p, label in zip(catalog, labels):
        groups.setdefault(int(label), []).append(p)

    avg = lambda g, key: sum(float(p[key]) for p in g) / len(g)
    ordered = sorted(groups.values(), key=lambda g: avg(g, "prix"))   # cheapest group first

    lines = [f"K-means : {len(ordered)} groupes (prix et stock)"]
    for n, g in enumerate(ordered, start=1):
        if product and product["id"] not in [p["id"] for p in g]:
            continue
        if product:
            lines.append(f"{product['titre']} appartient au groupe {n}.")
        lines.append(
            f"Groupe {n} : {len(g)} produit(s), prix moyen {_dh(avg(g, 'prix'))}, "
            f"stock moyen {math.floor(avg(g, 'quantite') + 0.5)}"
            f"\n  ex : {', '.join(p['titre'] for p in g[:3])}"
        )
    return "\n".join(lines)