from datetime import datetime, timedelta, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictBool, StrictInt, StrictStr

from routers.admin import is_logged
from utils.print_jobs import (PrintError, cleanup_expired, find_job, is_expired, job_out, jobs, printer_config,
                              quote, read_file, remove_file, save_printer)

router = APIRouter(prefix="/api/admin/print")


class OptionsIn(BaseModel):
    copies: StrictInt = 1
    pages: StrictStr = ""
    color: StrictBool = False
    duplex: StrictBool = False


class PrinterIn(BaseModel):
    name: StrictStr
    duplex: StrictBool = False


def out(data, status: int = 200) -> JSONResponse:
    return JSONResponse(data, status_code=status)


def get_job(code: str) -> dict:
    row = find_job(code)
    if not row:
        raise PrintError("Code introuvable.", 404)
    if row["status"] == "pending" and is_expired(row):
        raise PrintError("Ce code a expiré.", 410)
    return row


def guard(request: Request, work):
    try:
        if not is_logged(request):
            return out({"error": "Connexion requise."}, 401)
        cleanup_expired()
        return work()
    except PrintError as e:
        return out({"error": e.message}, e.status)
    except Exception as e:
        print("admin print:", e)
        return out({"error": "Erreur du serveur."}, 500)


def printer_out() -> dict:
    c = printer_config()
    seen = c.get("seen_at")
    online = bool(seen) and datetime.now(timezone.utc) - datetime.fromisoformat(seen) < timedelta(seconds=30)
    return {"name": c.get("name"), "duplex": bool(c.get("duplex")), "detected": c.get("detected") or [],
            "agent_online": online}


@router.get("")
def list_jobs(request: Request):
    def work():
        rows = jobs().select("*").order("created_at", desc=True).limit(100).execute().data or []
        return out({"jobs": [job_out(r) for r in rows]})
    return guard(request, work)


# Déclarées avant "/{code}" pour que "printer" ne soit pas pris pour un code.
@router.get("/printer")
def get_printer(request: Request):
    return guard(request, lambda: out(printer_out()))


@router.put("/printer")
def put_printer(body: PrinterIn, request: Request):
    def work():
        name = body.name.strip()
        if not name or len(name) > 120 or '"' in name:
            raise PrintError("Nom d'imprimante invalide.")
        save_printer({"name": name, "duplex": body.duplex})
        return out(printer_out())
    return guard(request, work)


@router.get("/{code}")
def show(code: str, request: Request):
    return guard(request, lambda: out(job_out(get_job(code))))


@router.get("/{code}/file")
def pdf(code: str, request: Request, download: int = 0):
    def work():
        row = get_job(code)
        content = read_file(row)
        disposition = "attachment" if download else "inline"
        return Response(content, media_type="application/pdf", headers={
            "Content-Disposition": f'{disposition}; filename="{row["code"]}.pdf"',
            "X-Content-Type-Options": "nosniff",
        })
    return guard(request, work)


@router.post("/{code}/quote")
def price(code: str, body: OptionsIn, request: Request):
    def work():
        row = get_job(code)
        q = quote(row["pages_total"], body.pages, body.copies, body.color, body.duplex)
        return out({"pages": q["pages"], "price": q["price"]})
    return guard(request, work)


@router.post("/{code}/release")
def release(code: str, body: OptionsIn, request: Request):
    def work():
        row = get_job(code)
        if row["status"] != "pending":
            raise PrintError("Ce travail a déjà été traité.", 409)
        q = quote(row["pages_total"], body.pages, body.copies, body.color, body.duplex)
        changes = {"status": "released", "released_at": datetime.now(timezone.utc).isoformat(),
                   "copies": q["copies"], "page_range": q["page_range"], "color": q["color"], "duplex": q["duplex"], "price": q["price"]}
        updated = jobs().update(changes).eq("id", row["id"]).eq("status", "pending").execute().data or []
        if not updated:
            raise PrintError("Ce travail a déjà été traité.", 409)
        return out(job_out(updated[0]))
    return guard(request, work)


@router.post("/{code}/reject")
def reject(code: str, request: Request):
    def work():
        row = get_job(code)
        if row["status"] != "pending":
            raise PrintError("Ce travail a déjà été traité.", 409)
        updated = jobs().update({"status": "rejected"}).eq("id", row["id"]).eq("status", "pending").execute().data or []
        if not updated:
            raise PrintError("Ce travail a déjà été traité.", 409)
        remove_file(row)
        return out({"ok": True})
    return guard(request, work)


@router.post("/{code}/retry")
def retry(code: str, request: Request):
    """Reprise contrôlée, décidée par l'admin, d'un travail en échec ou bloqué."""
    def work():
        row = get_job(code)
        if row["status"] not in ("failed", "printing") or not row.get("file_path"):
            raise PrintError("Ce travail ne peut pas être relancé.", 409)
        changes = {"status": "released", "released_at": datetime.now(timezone.utc).isoformat(), "error": None}
        updated = jobs().update(changes).eq("id", row["id"]).eq("status", row["status"]).execute().data or []
        if not updated:
            raise PrintError("Le statut a changé, actualisez.", 409)
        return out(job_out(updated[0]))
    return guard(request, work)
