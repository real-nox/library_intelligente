import re
import secrets

from fastapi import APIRouter, Header, HTTPException, Query, Request
from starlette.concurrency import run_in_threadpool

from data.historiquedb import deleteAllHistorique, deleteHistorique, getHistorique

SID_RE = re.compile(r"^[0-9a-f]{32}$")

router = APIRouter(prefix="/history")


def _sid(request: Request) -> str:
    sid = request.cookies.get("sid", "")
    return sid if SID_RE.match(sid) else ""


async def _json_body(request: Request) -> dict:
    try:
        body = await request.json()
    except Exception:
        return {}
    return body if isinstance(body, dict) else {}


@router.api_route("", methods=["GET", "POST"])
async def history_action(
    request: Request, 
    action: str | None = Query(None)
):
    sid, admin = _sid(request), False
    if not sid and not admin:
        raise HTTPException(status_code=401, detail="Missing session")

    if action is None and request.method == "POST":
        action = (await _json_body(request)).get("action")
    action = action or "list"

    if action == "list":
        return await run_in_threadpool(getHistorique, sid, admin)
    if action == "clear":
        if not sid:
            raise HTTPException(status_code=401, detail="Missing session")
        return await run_in_threadpool(deleteAllHistorique, sid)
    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")


async def _delete_one(sid: str, message_id) -> dict:
    if not sid:
        raise HTTPException(status_code=401, detail="Missing session")
    try:
        message_id = int(message_id)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Missing or invalid id")
    return await run_in_threadpool(deleteHistorique, sid, message_id)


@router.delete("")
async def delete_message(request: Request):
    body = await _json_body(request)
    return await _delete_one(_sid(request), body.get("id"))


@router.delete("/{item_id}")
async def delete_message_by_id(item_id: int, request: Request):
    return await _delete_one(_sid(request), item_id)