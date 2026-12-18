import re

from fastapi import APIRouter, HTTPException, Request
from pydantic import BaseModel

from data.historiquedb import deleteAllHistorique, deleteHistorique, getHistorique

SID_RE = re.compile(r"^[0-9a-f]{32}$")
router = APIRouter(prefix="/api/history")


def get_sid(request: Request) -> str:
    sid = request.cookies.get("sid", "")
    if not SID_RE.match(sid):
        raise HTTPException(status_code=401, detail="Missing session")
    return sid


@router.api_route("", methods=["GET", "POST"])
def history(request: Request, action: str = "list"):
    sid = get_sid(request)
    if action == "list":
        return getHistorique(sid, False)
    if action == "clear":
        return deleteAllHistorique(sid)
    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")


class DeleteIn(BaseModel):
    id: int

@router.delete("")
def delete_message(body: DeleteIn, request: Request):
    return deleteHistorique(get_sid(request), body.id)