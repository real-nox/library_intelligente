from typing import Annotated
from fastapi import APIRouter, HTTPException, Request, Query
from data.historiquedb import getHistorique

router = APIRouter(prefix="/api/history")


@router.get("")
def getAllHistory(
    action: Annotated[str | None, Query(alias="type")],
    request: Request,
):
    sid = request.cookies.get("sid") or ""
    isAdmin = (request.cookies.get("isAdmin") or "").lower() in ("1", "true", "yes")

    if not sid and not isAdmin:
        raise HTTPException(status_code=401, detail="Missing session")

    if action == 'list':
        return getHistorique(sid=sid, isAdmin=isAdmin)
    return {'hi': "hello"}