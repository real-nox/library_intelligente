# data.py : données partagées + tarifs d'impression
import json
import math
import os
import re
from data.db import supabase

RATE_LABELS = {
    "print_bw": "Impression noir et blanc",
    "print_color": "Impression couleur",
    "copy_bw": "Photocopie noir et blanc",
    "copy_color": "Photocopie couleur",
    "duplex_discount_pct": "Remise recto-verso (%)",
}
RATE_KEYS = list(RATE_LABELS)

def validate_rates(data) -> dict:
    """Retour : {"ok": bool, "rates": {clé: float}, "errors": {clé: message}}."""
    if not isinstance(data, dict):
        return {"ok": False, "rates": {}, "errors": {"_": "Format des tarifs invalide."}}

    rates, errors = {}, {}
    for k in RATE_KEYS:
        label = RATE_LABELS[k]
        if k not in data:
            errors[k] = f"{label} : valeur manquante."
            continue
        v = data[k]
        if isinstance(v, str):
            v = v.replace(",", ".").strip()
        if v is None or v == "" or isinstance(v, (bool, list, dict)):
            errors[k] = f"{label} : un nombre est requis."
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            f = math.nan
        if math.isnan(f):
            errors[k] = f"{label} : un nombre est requis."
            continue
        if math.isinf(f):
            errors[k] = f"{label} : nombre trop grand."
            continue
        f = round(f, 4)
        if k == "duplex_discount_pct":
            if not 0 <= f <= 100:
                errors[k] = f"{label} : doit être entre 0 et 100."
                continue
        elif f <= 0:
            errors[k] = f"{label} : doit être strictement positif."
            continue
        rates[k] = f

    if errors:
        return {"ok": False, "rates": {}, "errors": errors}
    return {"ok": True, "rates": rates, "errors": {}}


# ---------- Détection et texte des tarifs d'impression ----------
def detect_print_intent(lower: str) -> dict | None:
    """None si ce n'est pas le sujet, sinon {kind, color, pages, duplex, overview}."""
    if not re.search(r"imprim|photocop|\bcopies?\b|\bprint|\btarifs?\b|طباعة|نسخ", lower, re.I):
        return None
    is_copy = bool(re.search(r"photocop|\bcopies?\b|نسخ", lower, re.I))
    if re.search(r"couleur|color|ملون", lower, re.I):
        color = True
    elif re.search(r"noir|n&b|\bnb\b|black|\bbw\b", lower, re.I):
        color = False
    else:
        color = None
    m = re.search(r"(\d+)\s*(?:pages?|feuilles?|copies|ex\b|pcs)", lower, re.I)
    pages = int(m.group(1)) if m else None
    duplex = bool(re.search(r"recto[\s-]*verso|duplex|double[\s-]*face", lower, re.I))
    return {"kind": "copy" if is_copy else "print", "color": color, "pages": pages,
            "duplex": duplex, "overview": color is None and pages is None}


def fmt_dh(v: float) -> str:
    s = f"{v:,.2f}".replace(",", " ").replace(".", ",")      # 1 234,50
    return s.rstrip("0").rstrip(",") + " DH"                 # 10,00 -> 10 ; 0,60 -> 0,6


def describe_print_answer(rates: dict, intent: dict) -> str:
    """Texte factuel à injecter dans le prompt ou à afficher tel quel. `rates` doit être validé."""
    pct = rates["duplex_discount_pct"]
    if intent["overview"]:
        return "\n".join(
            f"- {RATE_LABELS[k]} : " + (f"{rates[k]:g} %" if k == "duplex_discount_pct" else f"{fmt_dh(rates[k])} / page")
            for k in RATE_KEYS)

    lines = []
    for c in ([False, True] if intent["color"] is None else [intent["color"]]):
        key = intent["kind"] + ("_color" if c else "_bw")
        unit = rates[key]
        line = f"- {RATE_LABELS[key]} : {fmt_dh(unit)} / page"
        if intent["pages"] is not None:
            total = unit * intent["pages"]
            if intent["duplex"]:
                total *= 1 - pct / 100
                line += f" ; {intent['pages']} pages recto-verso (remise {pct:g} %) = {fmt_dh(total)}"
            else:
                line += f" ; {intent['pages']} pages = {fmt_dh(total)}"
        elif intent["duplex"]:
            line += f" ; remise recto-verso : {pct:g} %"
        lines.append(line)
    return "\n".join(lines)


def get_products():
    res = (supabase
           .table("produits")
           .select("id, type, niveau, titre, categorie, prix, quantite")
           .order("prix")
           .execute()
           )
    
    return res.data


def get_rates() -> dict:
    """Les 5 tarifs, ou {} si les données sont absentes ou incomplètes."""
    res = supabase.table("tarifs_impression").select("cle, valeur").execute()

    raw = {row["cle"]: row["valeur"] for row in (res.data or [])} 
    v = validate_rates(raw)
    return v["rates"] if v["ok"] else {}


# def save_rates(rates: dict) -> None:
#     """Revalide puis enregistre. Lève ValueError si invalide."""
#     v = validate_rates(rates)
#     if not v["ok"]:
#         raise ValueError(" ".join(v["errors"].values()))
#     clean = {k: v["rates"][k] for k in RATE_KEYS}            # ordre fixe

#     res = supabase.table("tarifs_impression").up("cle, valeur").execute()
#     if USE_LOCAL_DATA:
#         path = DATA_DIR / "tarifs.json"
#         tmp = path.with_suffix(f".tmp{os.getpid()}")
#         try:
#             tmp.write_text(json.dumps(clean, indent=2) + "\n", encoding="utf-8")
#             os.replace(tmp, path)                            # écriture atomique
#         except OSError as e:
#             tmp.unlink(missing_ok=True)
#             raise RuntimeError("Écriture de tarifs.json impossible (droits du dossier data ?).") from e
#         return

#     with _db() as conn:                                      # le with = transaction (commit ou rollback)
#         for k, val in clean.items():
#             conn.execute("INSERT INTO tarifs_impression (cle, valeur) VALUES (%s, %s) "
#                          "ON CONFLICT (cle) DO UPDATE SET valeur = EXCLUDED.valeur", (k, val))