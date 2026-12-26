import os
import secrets
from datetime import datetime, timezone

from fastapi import APIRouter, File, Form, Request, UploadFile
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictStr

from utils.print_jobs import (MAX_SIZE, PrintError, check_quota, cleanup_expired, create_job, find_job, jobs,
                              quote, read_file, read_pdf)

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
           color: str = Form("false")):
    try:
        if int(request.headers.get("content-length") or 0) > MAX_SIZE + 1024 * 1024:
            raise PrintError("Le fichier dépasse 20 Mo.", 413)
        cleanup_expired()
        ip = client_ip(request)
        check_quota(ip)
        content = file.file.read(MAX_SIZE + 1)
        total = read_pdf(content)
        q = quote(total, pages, copies, color)
        row = create_job(content, file.filename, total, q, ip)
    except PrintError as e:
        return out({"error": e.message}, e.status)
    except Exception as e:
        print("print upload:", e)
        return out({"error": "Erreur du serveur."}, 500)
    return out({"ok": True, "code": row["code"], "price": q["price"], "pages": q["pages"], "copies": q["copies"],
                "color": q["color"], "expires_at": row["expires_at"]})


@router.get("/agent/next")
def agent_next(request: Request):
    if not agent_allowed(request):
        return out({"error": "Clé invalide."}, 401)
    try:
        cleanup_expired()
        rows = (jobs().select("code, copies, page_range, color, file_name").eq("status", "released")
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
