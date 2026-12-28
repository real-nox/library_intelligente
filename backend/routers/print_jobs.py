import os
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictStr

from utils.print_jobs import (MAX_SIZE, PrintError, check_quota, cleanup_expired, create_job, find_job, jobs,
                              printer_config, quote, read_file, read_pdf, save_printer)
from utils.data import get_rates

router = APIRouter(prefix="/api/print")

TRANSITIONS = {"printing": "released", "done": "printing", "failed": "printing"}


class StatusIn(BaseModel):
    status: StrictStr
    error: StrictStr | None = None


def out(data, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


def client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for", "").split(",")[0].strip()
    return (forwarded or (request.client.host if request.client else "unknown"))[:64]


def agent_allowed(request: Request) -> bool:
    key = os.getenv("PRINT_AGENT_KEY", "")
    given = request.headers.get("x-agent-key", "")
    return len(key) >= 16 and secrets.compare_digest(given.encode(), key.encode())


@router.post("")
def upload(request: Request, file: UploadFile = File(...), copies: str = Form("1"), pages: str = Form(""),
           color: str = Form("false"), duplex: str = Form("false")):
    try:
        if int(request.headers.get("content-length") or 0) > MAX_SIZE + 1024 * 1024:
            raise PrintError("Le fichier dépasse 20 Mo.", 413)
        cleanup_expired()
        ip = client_ip(request)
        check_quota(ip)
        content = file.file.read(MAX_SIZE + 1)
        total = read_pdf(content)
        q = quote(total, pages, copies, color, duplex)
        row = create_job(content, file.filename, total, q, ip)
    except PrintError as e:
        return out({"error": e.message}, e.status)
    except Exception as e:
        print("print upload:", e)
        return out({"error": "Erreur du serveur."}, 500)
    return out({"ok": True, "code": row["code"], "price": q["price"], "pages": q["pages"], "copies": q["copies"],
                "color": q["color"], "status": "pending", "expires_at": row["expires_at"]})


@router.get("/agent/next")
def agent_next(request: Request):
    if not agent_allowed(request):
        return out({"error": "Clé invalide."}, 401)
    try:
        cleanup_expired()
        rows = (jobs().select("code, copies, page_range, color, duplex, file_name").eq("status", "released")
                .order("released_at").limit(1).execute().data or [])
    except Exception as e:
        print("agent next:", e)
        return out({"error": "Erreur du serveur."}, 500)
    return out({"job": rows[0] if rows else None})


@router.get("/agent/{code}/file")
def agent_file(code: str, request: Request):
    if not agent_allowed(request):
        return out({"error": "Clé invalide."}, 401)
    try:
        row = find_job(code)
        if not row or row["status"] not in ("released", "printing"):
            return out({"error": "Travail introuvable."}, 404)
        content = read_file(row)
    except PrintError as e:
        return out({"error": e.message}, e.status)
    except Exception as e:
        print("agent file:", e)
        return out({"error": "Erreur du serveur."}, 500)
    return Response(content, media_type="application/pdf", headers={"X-Content-Type-Options": "nosniff"})


@router.post("/agent/{code}/status")
def agent_status(code: str, body: StatusIn, request: Request):
    if not agent_allowed(request):
        return out({"error": "Clé invalide."}, 401)
    previous = TRANSITIONS.get(body.status)
    if not previous:
        return out({"error": "Statut invalide."}, 422)
    try:
        row = find_job(code)
        if not row:
            return out({"error": "Travail introuvable."}, 404)
        changes = {"status": body.status}
        if body.status in ("done", "failed"):
            changes["printed_at"] = datetime.now(timezone.utc).isoformat()
        if body.status == "failed":
            changes["error"] = (body.error or "Échec de l'impression.")[:300]
        updated = jobs().update(changes).eq("id", row["id"]).eq("status", previous).execute().data or []
    except Exception as e:
        print("agent status:", e)
        return out({"error": "Erreur du serveur."}, 500)
    if not updated:
        return out({"error": "Transition de statut refusée."}, 409)
    return out({"ok": True})


class PrintersIn(BaseModel):
    printers: list[StrictStr]


@router.post("/agent/printers")
def agent_printers(body: PrintersIn, request: Request):
    """L'agent envoie les imprimantes détectées sur le PC et reçoit celle choisie par l'admin."""
    if not agent_allowed(request):
        return out({"error": "Clé invalide."}, 401)
    try:
        save_printer({"detected": [p[:120] for p in body.printers[:30]],
                      "seen_at": datetime.now(timezone.utc).isoformat()})
        config = printer_config()
    except Exception as e:
        print("agent printers:", e)
        return out({"error": "Erreur du serveur."}, 500)
    return out({"name": config["name"]})


@router.get("/config")
def public_config():
    try:
        rates = get_rates()
        if not rates:
            return out({"error": "Tarifs d'impression indisponibles."}, 503)
        return out({"bw": rates["print_bw"], "color": rates["print_color"],
                    "discount": rates["duplex_discount_pct"], "duplex": bool(printer_config()["duplex"])})
    except Exception as e:
        print("print config:", e)
        return out({"error": "Erreur du serveur."}, 500)


@router.get("/{code}")
def public_status(code: str):
    try:
        row = find_job(code)
    except Exception as e:
        print("print status:", e)
        return out({"error": "Erreur du serveur."}, 500)
    if not row:
        return out({"error": "Code introuvable."}, 404)
    return out({"code": row["code"], "status": row["status"], "price": float(row["price"])})
