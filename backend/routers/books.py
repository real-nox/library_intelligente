from typing import Annotated
from fastapi import APIRouter, Query
from data.db import supabase

router = APIRouter(prefix="/api/books")

@router.get("")
def getBooks(type: Annotated[str | None, Query()] = None):
    res = (supabase
           .table("produits")
.select("id, type, niveau, titre, categorie, matiere:categorie, prix, quantite")
           .eq("type", type)
           .order("titre")
           .execute())
    return res.data