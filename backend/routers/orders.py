"""Commandes : POST /api/orders (créer) et GET /api/orders/{code} (suivi).
À brancher dans main.py : app.include_router(orders.router)
supabase_admin = client avec la clé secrète, côté serveur uniquement."""
import logging
import secrets
from decimal import Decimal
from typing import Literal, Optional

from fastapi import APIRouter, HTTPException
from postgrest.exceptions import APIError
from pydantic import BaseModel, EmailStr, Field, conint, constr, field_validator

from data.db import supabase_admin as supabase

router = APIRouter(prefix="/api/orders", tags=["orders"])
log = logging.getLogger(__name__)

FRAIS_LIVRAISON = 20                             # frais de livraison
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"     # sans 0, O, 1, I, L pour éviter les confusions
QTE_MAX = 50                                     # quantité maximale par article
ESSAIS = 5                                       # nombre d'essais


class Item(BaseModel):
    id: str
    quantite: conint(ge=1, le=QTE_MAX)


class Client(BaseModel):
    nom: Optional[constr(strip_whitespace=True, min_length=3, max_length=80)] = None
    email: Optional[EmailStr] = None
    telephone: Optional[constr(strip_whitespace=True, pattern=r"^(\+212|0)[5-7]\d{8}$")] = None
    adresse: Optional[constr(strip_whitespace=True, min_length=8, max_length=200)] = None

    # Un champ vide "" (ou des espaces) devient None avant validation
    @field_validator("*", mode="before")
    @classmethod
    def vide_vers_none(cls, v):
        if isinstance(v, str) and not v.strip():
            return None
        return v


class OrderIn(BaseModel):
    mode: Literal["librairie", "livraison"]      # retrait à la librairie ou livraison
    client: Client = Field(default_factory=Client)
    items: list[Item] = Field(min_length=1, max_length=40)


def lire_produit(pid: str) -> Optional[dict]:
    """Renvoie le produit, ou None s'il n'existe pas."""
    data = (supabase.table("produits").select("id,titre,prix,quantite")
            .eq("id", pid).limit(1).execute().data)
    return data[0] if data else None


def changer_stock(pid: str, ancien: int, nouveau: int) -> bool:
    """Modifie le stock seulement s'il vaut encore la valeur lue."""
    r = (supabase.table("produits").update({"quantite": nouveau})
         .eq("id", pid).eq("quantite", ancien).execute())
    return bool(r.data)


def take_stock(pid: str, qty: int) -> dict:
    """Diminue le stock et renvoie le produit (le prix vient de la base)."""
    for _ in range(ESSAIS):
        p = lire_produit(pid)
        if p is None:
            raise HTTPException(404, f"Produit introuvable : {pid}.")
        stock = p["quantite"] or 0
        if stock < qty:
            raise HTTPException(409, f"Stock insuffisant pour « {p['titre']} ».")
        if changer_stock(pid, stock, stock - qty):
            return p
        # Une autre commande a modifié le stock entre-temps : on réessaie
    raise HTTPException(409, "Stock modifié par une autre commande, réessayez.")


def release_stock(pid: str, qty: int) -> None:
    """Remet la quantité en stock si la commande échoue."""
    try:
        for _ in range(ESSAIS):
            p = lire_produit(pid)
            if p is None:
                break
            stock = p["quantite"] or 0
            if changer_stock(pid, stock, stock + qty):
                return
        log.error("Stock non restauré : produit %s, quantité %s", pid, qty)
    except Exception:
        # On continue : les autres produits doivent aussi être restitués
        log.exception("Stock non restauré : produit %s, quantité %s", pid, qty)


def creer_commande(valeurs: dict) -> dict:
    """Enregistre la commande avec un code aléatoire ; change de code s'il est déjà pris."""
    for _ in range(ESSAIS):
        code = "".join(secrets.choice(ALPHABET) for _ in range(6))
        try:
            return supabase.table("commandes").insert({**valeurs, "code": code}).execute().data[0]
        except APIError as e:
            if e.code != "23505":                # 23505 = valeur en double (contrainte unique)
                raise
    raise HTTPException(503, "Impossible de générer un code, réessayez.")


def supprimer_commande(commande_id) -> None:
    """Supprime une commande incomplète (enregistrée sans ses articles)."""
    try:
        supabase.table("commande_items").delete().eq("commande_id", commande_id).execute()
        supabase.table("commandes").delete().eq("id", commande_id).execute()
    except Exception:
        log.exception("Commande incomplète non supprimée : %s", commande_id)


@router.post("", status_code=201)
def create_order(o: OrderIn):
    # 1. En livraison, toutes les coordonnées sont obligatoires
    c = o.client
    if o.mode == "livraison" and not all([c.nom, c.email, c.telephone, c.adresse]):
        raise HTTPException(422, "Nom, e-mail, téléphone et adresse sont obligatoires pour la livraison.")

    # 2. Produit répété : on additionne les quantités et on vérifie le total
    merged: dict[str, int] = {}
    for i in o.items:
        merged[i.id] = merged.get(i.id, 0) + i.quantite
    if any(q > QTE_MAX for q in merged.values()):
        raise HTTPException(422, f"Quantité maximale par article : {QTE_MAX}.")

    taken: list[tuple[dict, int]] = []           # stock déjà retiré
    commande = None
    try:
        # 3. Réserver le stock
        for pid, qty in merged.items():
            taken.append((take_stock(pid, qty), qty))

        # 4. Calcul avec Decimal pour éviter les erreurs d'arrondi
        frais = FRAIS_LIVRAISON if o.mode == "livraison" else 0
        total = float(round(sum(Decimal(str(p["prix"])) * q for p, q in taken) + frais, 2))

        # 5. Enregistrer la commande puis ses articles
        commande = creer_commande({"mode": o.mode, "frais": frais, "total": total,
                                   **c.model_dump(exclude_none=True)})
        supabase.table("commande_items").insert([
            {"commande_id": commande["id"], "produit_id": p["id"], "titre": p["titre"],
             "quantite": q, "prix_unitaire": float(round(Decimal(str(p["prix"])), 2))}
            for p, q in taken]).execute()
    except Exception:
        # 6. Toute erreur : supprimer la commande incomplète et restituer le stock
        if commande:
            supprimer_commande(commande["id"])
        for p, qty in taken:
            release_stock(p["id"], qty)
        raise

    return {"code": commande["code"], "total": total}


@router.get("/{code}")
def track_order(code: str):
    code = code.strip().upper()
    # Code mal formé : inutile d'interroger la base
    if len(code) != 6 or any(ch not in ALPHABET for ch in code):
        raise HTTPException(404, "Commande introuvable.")
    r = (supabase.table("commandes").select("code,mode,statut,total,created_at")
         .eq("code", code).limit(1).execute().data)
    if not r:
        raise HTTPException(404, "Commande introuvable.")
    return r[0]                                  # aucune donnée personnelle