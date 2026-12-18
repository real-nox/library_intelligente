from .db import supabase

def saveBotHistorique(sid: str, question: str, reponse: str):
    res = (supabase
               .table("historique_chat")
               .insert({"session_id": sid, "question": question, "reponse": reponse})
               .execute()
               )
    return True

def getCurrentHistorique():
    res = supabase.table("historique_chat").select().execute()
    return res