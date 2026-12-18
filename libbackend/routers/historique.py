from typing import Annotated
from fastapi import APIRouter, HTTPException, Request, Query
from data.historiquedb import getHistorique

router = APIRouter(prefix="/api/history")


@router.get("")
def getAllHistory(
    action: Annotated[str | None, Query()] = None,
    request: Request = None,
):
    sid = request.cookies.get("sid") or ""
    isAdmin = False

    if not sid and not isAdmin:
        raise HTTPException(status_code=401, detail="Missing session")

    if action == "list":
        return getHistorique(sid=sid, isAdmin=isAdmin)

    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")