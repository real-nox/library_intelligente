from .db import supabase

def getAllProduits():
    res = supabase.table("produits").select().execute()

    return res.data