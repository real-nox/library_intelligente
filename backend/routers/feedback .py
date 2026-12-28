import os
import secrets
from datetime import datetime, timezone
from uuid import UUID

from fastapi import APIRouter, Header, HTTPException
from pydantic import BaseModel, Field

from data.db import supabase

router = APIRouter(prefix="/api/feedback", tags=["feedback"])


class Avis(BaseModel):
    visiteur_id: UUID
    cle: str = Field(min_length=1, max_length=32)
    conversation_id: str = Field(max_length=100)
    question: str = Field(max_length=4000)
    reponse: str = Field(max_length=20000)
    utile: bool
    commentaire: str | None = Field(default=None, max_length=500)


@router.post("")
def enregistrer(avis: Avis):
    ligne = avis.model_dump(mode="json")
    ligne["modifie_le"] = datetime.now(timezone.utc).isoformat()
    try:
        supabase.table("avis_chatbot").upsert(ligne, on_conflict="visiteur_id,cle").execute()
    except Exception as e:
        print("avis:", e)
        raise HTTPException(status_code=500, detail="Avis non enregistré")
    return {"ok": True}


@router.get("/{visiteur_id}")
def lister(visiteur_id: UUID):
    try:
        res = (supabase.table("avis_chatbot")
               .select("cle,question,reponse,utile,commentaire,conversation_id,modifie_le")
               .eq("visiteur_id", str(visiteur_id))
               .execute())
    except Exception as e:
        print("avis:", e)
        raise HTTPException(status_code=500, detail="Avis indisponibles")
    return res.data


admin_router = APIRouter(prefix="/api/admin/avis", tags=["admin"])


@admin_router.get("")
def tous_les_avis(x_cle_admin: str = Header(default="")):
    attendue = os.getenv("ADMIN_AVIS_CLE", "")
    if not attendue or not secrets.compare_digest(x_cle_admin.encode(), attendue.encode()):
        raise HTTPException(status_code=401, detail="Accès refusé")
    try:
        res = (supabase.table("avis_chatbot").select("*")
               .order("modifie_le", desc=True).limit(500).execute())
    except Exception as e:
        print("avis:", e)
        raise HTTPException(status_code=500, detail="Avis indisponibles")
    return res.data
