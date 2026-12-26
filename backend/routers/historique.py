import re
from fastapi import APIRouter, HTTPException, Request
from data.historiquedb import deleteAllHistorique, deleteHistorique, getHistorique
from routers.admin import is_logged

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
        isAdmin =  is_logged(request) 
        return getHistorique(sid, isAdmin)
    if action == "clear":
        return deleteAllHistorique(sid)
    raise HTTPException(status_code=400, detail=f"Unknown action: {action}")

@router.delete("/{item_id}")
async def delete_message(request: Request, item_id: int | None = None, id: int | None = None):
    sid = get_sid(request)
    message_id = item_id if item_id is not None else id
    if message_id is None:             
        try:
            message_id = int((await request.json())["id"])
        except Exception:
            raise HTTPException(status_code=400, detail="Missing or invalid id")
    return deleteHistorique(sid, id=message_id)