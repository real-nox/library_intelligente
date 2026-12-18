import math
import os
import re
import secrets
import time
from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from starlette.concurrency import run_in_threadpool

from utils.data import get_rates, save_rates, validate_rates
from data.db import supabase

router = APIRouter(prefix="/api/admin")

COOKIE = "admin_sid"
TOKEN_RE = re.compile(r"^[0-9a-f]{64}$")
ADMIN_TTL = 60 * 60 * 8 # 8hrs
PROD = os.getenv("ENV", "dev") == "prod"
MATIERES = ["math", "ar", "fr", "svt", "ei", "cahiers", "stylos", "crayons", "fournitures"]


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
    prix, qte = _number(b.get("prix")), _number(b.get("quantite"))
    niveau = None
    if typ == "livre":
        n = _number(b.get("niveau"))
        niveau = int(n) if n is not None else 0
    if (not titre or len(titre) > 200 or typ not in ("livre", "papeterie") or matiere not in MATIERES
            or prix is None or prix < 0 or qte is None or qte < 0
            or (typ == "livre" and niveau not in (1, 2))):
        return None
    return {"type": typ, "niveau": niveau, "categorie": matiere, "titre": titre,
            "prix": prix, "quantite": int(qte)}


def _int(v) -> int:
    n = _number(v)
    return int(n) if n is not None else 0


def handle(request: Request, action: str, b: dict) -> JSONResponse:
    if action == "login":
        ident, given = str(b.get("identifiant") or ""), str(b.get("mot_de_passe") or "")
        res = supabase.table("admins").select("mot_de_passe").eq("identifiant", ident).limit(1).execute()
        stored = str(res.data[0]["mot_de_passe"] or "") if res.data else ""
        if stored and given and secrets.compare_digest(given.encode(), stored.encode()):
            resp = out({"ok": True})
            resp.set_cookie(COOKIE, start_session(), httponly=True, max_age=ADMIN_TTL,
                            samesite="lax", secure=PROD)
            return resp
        time.sleep(0.6)                              # ralentit les essais en rafale
        return out({"error": "Identifiant ou mot de passe incorrect."}, 401)
    if action == "check":
        return out({"ok": is_logged(request)})

    if not is_logged(request):
        return out({"error": "Connexion requise."}, 401)

    products = supabase.table("produits")
    if action == "list":
        rows = products.select("id, type, niveau, categorie, titre, prix, quantite").order("id").execute().data or []
        for r in rows:
            r["matiere"] = r["categorie"]
        return out(rows)
    if action in ("add", "update"):
        fields = clean(b)
        if fields is None:
            return out({"error": "Champs invalides : vérifiez le titre, le prix et la quantité."}, 422)
        if action == "add":
            products.insert(fields).execute()
        else:
            products.update(fields).eq("id", _int(b.get("id"))).execute()
        return out({"ok": True})
    if action == "delete":
        products.delete().eq("id", _int(b.get("id"))).execute()
        return out({"ok": True})
    if action == "get_rates":
        rates = get_rates()
        if not rates:
            return out({"error": "Tarifs introuvables ou incomplets (voir la table tarifs_impression)."}, 500)
        return out({"ok": True, "rates": rates})
    if action == "save_rates":
        v = validate_rates(b["rates"] if "rates" in b else b)
        if not v["ok"]:
            return out({"error": "Tarifs invalides : " + " ".join(v["errors"].values()),
                        "fields": v["errors"]}, 422)
        save_rates(v["rates"])
        return out({"ok": True, "rates": v["rates"]})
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
        return out({"error": "Erreur du serveur."}, 500)       # détails non affichés au visiteur