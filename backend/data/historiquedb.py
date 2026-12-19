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

def deleteHistorique(sid: str, id):
    res = (
        supabase
        .table("historique_chat")
        .delete()
        .eq("session_id", sid)
        .eq("id", id)
        .execute()
    )

    return {"deleted": len(res.data or [])}

def deleteAllHistorique(sid: str):
    res = (
        supabase
        .table("historique_chat")
        .delete()
        .eq("session_id", sid)
        .execute()
    )
    
    return {"deleted": len(res.data or [])}