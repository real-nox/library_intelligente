from .db import supabase

def saveBotHistorique(sid: str, question: str, reponse: str):
    res = (supabase
               .table("historique_chat")
               .insert({"session_id": sid, "question": question, "reponse": reponse})
               .execute()
               )
    return True

def getHistorique(sid: str, isAdmin: bool):
    query = supabase.table("historique_chat").select("*")

    if not isAdmin:
        query = query.eq("session_id", sid)

    res = query.execute()

    return {"admin": isAdmin, 'items': res.data}