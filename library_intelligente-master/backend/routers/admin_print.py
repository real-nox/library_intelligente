from datetime import datetime, timezone

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, StrictBool, StrictInt, StrictStr

from routers.admin import is_logged
from utils.print_jobs import (PrintError, cleanup_expired, find_job, is_expired, job_out, jobs, quote, read_file,
                              remove_file)

router = APIRouter(prefix="/api/admin/print")


class OptionsIn(BaseModel):
    copies: StrictInt = 1
    pages: StrictStr = ""
    color: StrictBool = False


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
        q = quote(row["pages_total"], body.pages, body.copies, body.color)
        return out({"pages": q["pages"], "price": q["price"]})
    return guard(request, work)


@router.post("/{code}/release")
def release(code: str, body: OptionsIn, request: Request):
    def work():
        row = get_job(code)
        if row["status"] != "pending":
            raise PrintError("Ce travail a déjà été traité.", 409)
        q = quote(row["pages_total"], body.pages, body.copies, body.color)
        changes = {"status": "released", "released_at": datetime.now(timezone.utc).isoformat(),
                   "copies": q["copies"], "page_range": q["page_range"], "color": q["color"], "price": q["price"]}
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
