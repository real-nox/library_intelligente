from typing import Annotated
from fastapi import APIRouter, HTTPException, Request, Query
from data.historiquedb import getHistorique, deleteAllHistorique, deleteHistorique

router = APIRouter(prefix="/api/history")

@router.get("")
def getAllHistory(
    request: Request,
    action: Annotated[str | None, Query()] = None,
):
    sid = request.cookies.get("sid") or ""
    isAdmin = False

    if not sid and not isAdmin:
        raise HTTPException(status_code=401, detail="Missing session")

    if action == "list":
        return getHistorique(sid=sid, isAdmin=isAdmin)

    if action == "clear":
        return deleteAllHistorique(sid)

    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")

@router.delete("")
async def deleteMessage(request: Request):
    sid = request.cookies.get("sid") or ""
    isAdmin = False

    if not sid and not isAdmin:
        raise HTTPException(status_code=401, detail="Missing session")

    try:
        body = await request.json()
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid JSON body")

    message_id = body.get("id")
    if not message_id:
        raise HTTPException(status_code=400, detail="Missing id in body")

    return deleteHistorique(sid=sid, id=message_id)