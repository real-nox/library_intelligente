from fastapi import APIRouter, Request, Response
from pydantic import BaseModel
from data.historiquedb import saveBotHistorique

from models.chatbot import handle
from uuid import uuid4

HISTORY_SIZE = 6
SESSIONS: dict[str, dict] = {} 

class ChatIn(BaseModel):
    message: str = ""

router = APIRouter(prefix="/chat")

@router.post("")
def chat(body: ChatIn, request: Request, response: Response):
    print("here")
    msg = body.message.strip()[:500]
    sid = request.cookies.get("sid") or uuid4().hex
    response.set_cookie("sid", sid, httponly=True, samesite="lax")
    if not msg:
        return {"reply": "Écrivez un produit, « top 5 », un budget ou « tarifs d'impression »."}

    s = SESSIONS.setdefault(sid, {"history": [], "last_ids": []})
    reply = handle(msg, s)
    s["history"] = (s["history"] + [{"role": "user", "content": msg}, {"role": "assistant", "content": reply}])[-HISTORY_SIZE:]
    saveBotHistorique(sid=sid, question=msg, reponse=reply)
    return {"reply": reply}