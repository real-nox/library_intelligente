from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from data.historiquedb import saveBotHistorique
from data.sessions import save_session

from models.chatbot import handle
from uuid import uuid4
import re

COOKIE_MAX_AGE = 60 * 60 * 24 * 7
SID_RE = re.compile(r"^[0-9a-f]{32}$")
HISTORY_SIZE = 6
SESSIONS: dict[str, dict] = {} 

class ChatIn(BaseModel):
    message: str = ""

router = APIRouter(prefix="/api/chat")

@router.post("")
def chat(body: ChatIn, request: Request, response: Response):
    print("here")
    msg = body.message.strip()[:500]
    sid = request.cookies.get("sid", "")
    if not SID_RE.match(sid):
        sid = uuid4().hex
        save_session(sid)
    response.set_cookie("sid", sid, httponly=True, max_age=COOKIE_MAX_AGE, samesite="lax")

    if not msg:
        return {"reply": "Écrivez un produit, « top 5 », un budget ou « tarifs d'impression »."}

    s = SESSIONS.setdefault(sid, {"history": [], "last_ids": []})
    reply = handle(msg, s)
    s["history"] = (s["history"] + [{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])[-HISTORY_SIZE:]
    saveBotHistorique(sid=sid, question=msg, reponse=reply)
    return {"reply": reply}