import math
import os
import re
import secrets
import time
from datetime import datetime, timezone
from collections import Counter

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from utils.data import get_rates, save_rates, validate_rates
from data.db import supabase

router = APIRouter(prefix="/api/admin")
from models.search_engine import MATIERE_AFFICHEE, matiere_code, niveau_num, type_code

COOKIE = "admin_sid"
TOKEN_RE = re.compile(r"^[0-9a-f]{64}$")
ADMIN_TTL = 60 * 60 * 8                              
PROD = os.getenv("ENV", "dev") == "prod"
MATIERES = list(MATIERE_AFFICHEE)               
NIVEAUX = (1, 2, 3, 4, 5, 6)     

DEFAULT_TYPE = {"livre": "livres", "papeterie": "papeterie"}          
DEFAULT_CATEGORIE = {**MATIERE_AFFICHEE, "ar": "Arabe", "ei": "Education Islamique"}
DEFAULT_PREFIX = {"livre": "L", "papeterie": "P"}   


def out(data, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


def _token(request: Request) -> str:
    t = request.cookies.get(COOKIE, "")
    return t if TOKEN_RE.match(t) else ""


def is_logged(request: Request) -> bool:
    tok = _token(request)
    if not tok:
        return False
    res = supabase.table("sessions").select("data").eq("sid", "admin-" + tok).limit(1).execute()
    data = (res.data or [{}])[0].get("data") or {}
    return bool(data.get("admin")) and data.get("expires", 0) > time.time()


def start_session() -> str:
    tok = secrets.token_hex(32)     
    supabase.table("sessions").upsert(
        {"sid": "admin-" + tok, "data": {"admin": True, "expires": time.time() + ADMIN_TTL},
         "updated_at": datetime.now(timezone.utc).isoformat()},
        on_conflict="sid",
    ).execute()
    return tok


def end_session(request: Request) -> None:
    tok = _token(request)
    if tok:
        supabase.table("sessions").delete().eq("sid", "admin-" + tok).execute()


def load_formats() -> tuple[dict, list[dict]]:
    """Apprend comment la table écrit le type, la matière et le niveau (première orthographe rencontrée)."""
    rows = supabase.table("produits").select("id, type, categorie, niveau").limit(5000).execute().data or []
    fmt = {"type": {}, "cat": {}, "niv": {}}
    for r in rows:
        if type_code(r.get("type")):
            fmt["type"].setdefault(type_code(r["type"]), r["type"])
        if matiere_code(r.get("categorie")):
            fmt["cat"].setdefault(matiere_code(r["categorie"]), r["categorie"])
        if niveau_num(r.get("niveau")):
            fmt["niv"].setdefault(niveau_num(r["niveau"]), r["niveau"])
    return fmt, rows


def to_db(f: dict, fmt: dict) -> dict:
    """Champs validés (API) -> colonnes de la table (même orthographe que les lignes existantes)."""
    niv = f["niveau"]
    niveau = None if niv is None else fmt["niv"].get(niv) or f"{niv}{'ere' if niv == 1 else 'eme'} AEP"
    return {"type": fmt["type"].get(f["type"]) or DEFAULT_TYPE[f["type"]],
            "niveau": niveau,
            "categorie": fmt["cat"].get(f["matiere"]) or DEFAULT_CATEGORIE[f["matiere"]],
            "titre": f["titre"], "description": f["description"], "prix": f["prix"], "quantite": f["quantite"]}


def to_api(r: dict) -> dict:
    """Ligne de la table -> ce que admin.js attend."""
    typ = type_code(r.get("type"))
    code = matiere_code(r.get("categorie")) or r.get("categorie")
    print("r = ", r)
    return {"id": r["id"], "type": typ, "niveau": (niveau_num(r.get("niveau")) or None) if typ == "livre" else None,
            "categorie": code, "matiere": code, "titre": r["titre"], "description": r["description"], "prix": r["prix"], "quantite": r["quantite"]}


def next_id(typ: str, rows: list[dict]) -> str:
    """Prochain id libre, dans le style des id existants du même type : L101 -> L102."""
    pat = re.compile(r"^([A-Za-z]*)(\d+)$")
    count, top, width = Counter(), {}, {}
    for r in rows:
        m = pat.match(str(r["id"]))
        if m and type_code(r.get("type")) == typ:
            p = m.group(1)
            count[p] += 1
            top[p] = max(top.get(p, 0), int(m.group(2)))
            width[p] = max(width.get(p, 0), len(m.group(2)))
    if not count:
        return f"{DEFAULT_PREFIX[typ]}001"
    p = count.most_common(1)[0][0]
    return f"{p}{top[p] + 1:0{width[p]}d}"


def _number(v):
    """Comme is_numeric() de PHP : un nombre fini (ou une chaîne numérique), sinon None."""
    if isinstance(v, bool):
        return None
    try:
        f = float(v)
    except (TypeError, ValueError):
        return None
    return f if math.isfinite(f) else None


def clean(b: dict) -> dict | None:
    """Renvoie les champs prêts à écrire, ou None si invalides."""
    typ = b.get("type") or ""
    titre = str(b.get("titre") or "").strip()
    matiere = b.get("matiere") or ""
    description = b.get("description")
    prix, qte = _number(b.get("prix")), _number(b.get("quantite"))
    niveau = None
    if typ == "livre":
        n = _number(b.get("niveau"))
        niveau = int(n) if n is not None else 0
    if (not titre or len(titre) > 200 or not description or typ not in ("livre", "papeterie") or matiere not in MATIERES
            or prix is None or prix < 0 or qte is None or qte < 0
            or (typ == "livre" and niveau not in NIVEAUX)):
        return None
    return {"type": typ, "niveau": niveau, "matiere": matiere, "titre": titre, "description": description, "prix": prix, "quantite": int(qte)}


def handle(request: Request, action: str, b: dict) -> JSONResponse:
    if action == "login":
        ident, given = str(b.get("identifiant") or ""), str(b.get("mot_de_passe") or "")
        res = supabase.table("admins").select("mot_de_passe").eq("identifiant", ident).limit(1).execute()
        stored = str(res.data[0]["mot_de_passe"] or "") if res.data else ""
        # utilisateur inconnu ou mot de passe vide : toujours refusé (comparaison à durée constante)
        if stored and given and secrets.compare_digest(given.encode(), stored.encode()):
            resp = out({"ok": True})
            resp.set_cookie(COOKIE, start_session(), httponly=True, max_age=ADMIN_TTL,
                            samesite="lax", secure=PROD)
            return resp
        time.sleep(0.6)
        return out({"error": "Identifiant ou mot de passe incorrect."}, 401)
    if action == "check":
        return out({"ok": is_logged(request)})

    if not is_logged(request):
        return out({"error": "Connexion requise."}, 401)

    products = supabase.table("produits")
    if action == "list":
        rows = products.select("id, type, niveau, categorie, titre, description, prix, quantite").order("id").execute().data or []
        return out([to_api(r) for r in rows])
    if action in ("add", "update"):
        print(b)
        fields = clean(b)
        print(fields)
        if fields is None:
            return out({"error": "Champs invalides : vérifiez le titre, le prix et la quantité."}, 422)
        fmt, rows = load_formats()
        print(rows)
        row = to_db(fields, fmt)
        if action == "add":
            row["id"] = str(b.get("id") or "").strip() or next_id(fields["type"], rows)
            products.insert(row).execute()
        else:
            pid = str(b.get("id") or "").strip()
            if not pid:
                return out({"error": "Identifiant de l'article manquant."}, 422)
            supabase.table("produits").update(row).eq("id", pid).execute()
        return out({"ok": True})
    if action == "delete":
        pid = str(b.get("id") or "").strip()
        if not pid:
            return out({"error": "Identifiant de l'article manquant."}, 422)
        products.delete().eq("id", pid).execute()
        return out({"ok": True})
    if action == "get_rates":
        rates = get_rates()
        if not rates:
            return out({"error": "Tarifs introuvables ou incomplets (voir la table tarifs_impression)."}, 500)
        return out({"ok": True, "rates": rates})
    if action == "save_rates":
        v = validate_rates(b["rates"] if "rates" in b else b)   # accepte {rates:{...}} ou les 5 clés directement
        if not v["ok"]:
            return out({"error": "Tarifs invalides : " + " ".join(v["errors"].values()),
                        "fields": v["errors"]}, 422)
        save_rates(v["rates"])
        return out({"ok": True, "rates": v["rates"]})
    if action == "list_orders":
        rows =  supabase.table("commandes").select("*").order("id").execute().data or []
        print(rows)
        return out([r for r in rows])
    if action == "logout":
        end_session(request)
        resp = out({"ok": True})
        resp.delete_cookie(COOKIE)
        return resp
    return out({"error": "Action inconnue."}, 400)


@router.post("")
async def admin(request: Request, action: str = ""):
    if "application/json" not in request.headers.get("content-type", ""):
        return out({"error": "Requête invalide."}, 400)
    try:
        b = await request.json()
    except Exception:
        b = {}
    if not isinstance(b, dict):
        b = {}
    try:
        return await run_in_threadpool(handle, request, action, b)
    except Exception as e:
        print("admin:", e)
        return out({"error": "Erreur du serveur."}, 500)    