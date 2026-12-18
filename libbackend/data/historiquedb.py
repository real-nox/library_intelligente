from .db import supabase

def saveBotHistorique(sid: str, question: str, reponse: str):
    res = (supabase
               .table("historique_chat")
               .insert({"session_id": sid, "question": question, "reponse": reponse})
               .execute()
               )
    return True

def getHistorique(sid: str, isAdmin: bool):
    res = supabase.table("historique_chat").select()

    if not isAdmin:
           res.eq("session_id", sid)
           
    res.execute()
    return res