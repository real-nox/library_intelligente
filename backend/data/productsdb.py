from .db import supabase

def getAllProduits():
    res = supabase.table("produits").select("*").execute()
    return res.data

def getProduitsByType(type: str):
    res = supabase.table("produits").select("*").eq("type", type).execute()
    return res.data
