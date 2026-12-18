from fastapi import APIRouter, Response, Request
from data.historiquedb import getHistorique

router = APIRouter(prefix="/api/history")

@router.get("")
def getAllHistory(request: Request, response: Response):
    sid: str = request.cookies.get("sid") or ""
    isAdmin = (request.cookies.get("isAdmin") or "").lower() in ("1", "true", "yes")

    return getHistorique(sid=sid, isAdmin=isAdmin)