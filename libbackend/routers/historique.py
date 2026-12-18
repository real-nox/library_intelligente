from typing import Annotated
from fastapi import APIRouter, HTTPException, Request, Query
from data.historiquedb import getHistorique, deleteAllHistorique, deleteHistorique

router = APIRouter(prefix="/api/history")


@router.get("")
def getAllHistory(
    action: Annotated[str | None, Query()] = None,
    request: Request,
):
    sid = request.cookies.get("sid") or ""
    isAdmin = False

    if not sid and not isAdmin:
        raise HTTPException(status_code=401, detail="Missing session")

    if action == "list":
        return getHistorique(sid=sid, isAdmin=isAdmin)

    if action == "clear":
        return deleteAllHistorique(sid)

    if action == "delete":
        body = request.json()
        message_id = body.get("id") # type: ignore
        if not message_id:
            raise HTTPException(status_code=400, detail="Missing id in body")
        return deleteHistorique(sid=sid, id=message_id)

    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")