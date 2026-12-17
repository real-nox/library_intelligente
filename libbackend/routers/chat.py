import json
import os
import re
from uuid import uuid4

import httpx
from fastapi import APIRouter, Request, Response
from pydantic import BaseModel

from algo.kmean_model import kmeans_reply
from algo.tf_idf_model import similar_products
from algo.spelling import correct_words, find_product
from utils.algorithme import (keywords,normalize, price_reply)
from utils.data import describe_print_answer, detect_print_intent, get_products, get_rates

from dotenv import load_dotenv

router = APIRouter(prefix="/chat")

load_dotenv()
GROQ_KEY = os.getenv("GROQ_KEY")
HISTORY_SIZE = 6
SESSIONS: dict[str, dict] = {} 

class ChatIn(BaseModel):
    message: str = ""

def money(v: float) -> str:
    return f"{v:,.2f}".replace(",", " ").replace(".", ",") + " DH"


def num(a: dict, key: str) -> float | None:
    try:
        v = a.get(key)
        return None if v in (None, "") or isinstance(v, bool) else float(v)
    except (TypeError, ValueError):
        return None


def groq(messages: list[dict], json_mode: bool = False) -> str | None:
    payload = {"model": "openai/gpt-oss-120b", "messages": messages, "reasoning_effort": "low"}
    if json_mode:
        payload["response_format"] = {"type": "json_object"}
    try:
        r = httpx.post("https://api.groq.com/openai/v1/chat/completions", json=payload,
                       headers={"Authorization": f"Bearer {GROQ_KEY}"}, timeout=20)
        return r.json()["choices"][0]["message"]["content"]
    except Exception as e:
        print("Groq:", e)
        return None


def write_reply(user: str, data: str, fallback: str, s: dict) -> str:
    system = ("Tu es l'assistant chaleureux d'une librairie-papeterie. Réponds dans la langue du dernier "
              "message du client (français, arabe, darija ou anglais), de façon courte. Pas de Markdown ni de tableau.\n"
              "Pour les produits, prix, stocks, totaux et tarifs, utilise UNIQUEMENT les DONNÉES ci-dessous : "
              "ne recalcule rien et n'invente rien (ni horaires, ni adresse, ni livraison, ni remise). "
              "Si l'information manque, propose de demander en magasin.\n"
              "Pour une liste, mets une ligne par produit et garde les numéros.\n\nDONNÉES :\n" + data)
    messages = [{"role": "system", "content": system}, *s["history"], {"role": "user", "content": user}]
    return groq(messages) or fallback


ORDINALS = {"premier": 1, "1er": 1, "deuxieme": 2, "second": 2, "troisieme": 3,
            "quatrieme": 4, "cinquieme": 5, "dernier": -1}
NUM = r"(\d+(?:[.,]\d+)?)"

def _f(v: str) -> float:
    return float(v.replace(",", "."))


def basic_analysis(msg: str) -> dict:
    """Secours si Groq ne répond pas."""
    t = normalize(msg)
    if m := re.search(r"\b(premier|1er|deuxieme|second|troisieme|quatrieme|cinquieme|dernier|[1-5] ?(?:e|eme))\b", t):
        w = m.group(1)
        return {"intent": "followup", "positions": [ORDINALS.get(w) or int(w[0])]}
    if re.search(r"\btop\b|meilleur|populaire|recommand", t):
        return {"intent": "top"}
    if m := re.search(rf"entre {NUM}\D+?{NUM}", t):
        a, b = _f(m[1]), _f(m[2])
        return {"intent": "search", "min_price": min(a, b), "max_price": max(a, b)}
    if m := re.search(rf"(?:moins de|budget|maximum|max)\D*?{NUM}", t):
        return {"intent": "search", "max_price": _f(m[1])}
    if m := re.search(rf"(?:plus de|a partir de|minimum)\D*?{NUM}", t):
        return {"intent": "search", "min_price": _f(m[1])}
    if m := re.search(rf"{NUM} ?(?:dh|dirham|mad)", t):
        return {"intent": "search", "target_price": _f(m[1])}
    if "moins cher" in t:
        return {"intent": "search", "sort": "price_asc"}
    if "plus cher" in t:
        return {"intent": "search", "sort": "price_desc"}
    return {"intent": "search", "keywords": [t]}


def analyze(msg: str, shown: list[dict], s: dict) -> dict:
    listing = "".join(f"{n}. {p['titre']}\n" for n, p in enumerate(shown, 1)) or "aucun\n"
    system = ("Analyse le dernier message d'un client d'une librairie-papeterie. Réponds uniquement par un objet JSON :\n"
              '{"intent":"search|top|followup|print|chat","keywords":[],"min_price":null,"max_price":null,'
              '"target_price":null,"sort":null,"positions":[],"quantity":null,"print_question":null}\n'
              "- search : produit, titre ou budget. keywords = mots du produit EN FRANÇAIS, au singulier, fautes corrigées.\n"
              "- top : recommandations ou meilleurs produits.\n"
              "- followup : parle des produits déjà affichés. positions = leurs numéros (-1 = dernier, [] = tous).\n"
              "- print : impression ou photocopie. print_question = question complète en français, avec le contexte précédent.\n"
              "- chat : salutation, remerciement ou autre.\n"
              "sort = price_asc, price_desc ou null. quantity = nombre d'exemplaires voulus.\n\n"
              "Produits affichés :\n" + listing)
    raw = groq([{"role": "system", "content": system}, *s["history"], {"role": "user", "content": msg}], json_mode=True)
    try:
        a = json.loads(raw) if raw else None
    except json.JSONDecodeError:
        a = None
    return a if isinstance(a, dict) and "intent" in a else basic_analysis(msg)


# ---------- Logique principale ----------
def handle(msg: str, s: dict) -> str:
    catalog = get_products()
    by_id = {p["id"]: p for p in catalog}
    shown = [by_id[i] for i in s["last_ids"] if i in by_id]
    t = normalize(msg)

    # --- Algorithmes (sans Groq) ---
    if re.search(r"k[- ]?means|segment|cluster", t):
        return kmeans_reply(catalog, find_product(msg, catalog))

    linear = bool(re.search(r"regression", t))
    forest = bool(re.search(r"random ?forest|foret aleatoire", t))
    neural = bool(re.search(r"neurone|neural|\bmlp\b|\breseau", t))
    if linear or forest or neural or re.search(r"\bestim", t):
        if not (linear or forest or neural):
            linear = forest = neural = True
        desc = re.sub(r"\b(estim\w*|regression|lineaire|random ?forest|foret aleatoire|reseaux?|neurones?|"
                      r"neural\w*|mlp|prix|avec|pour|d'un|de|des|du|le|la|un|une)\b", " ", t)
        desc = re.sub(r"\s+", " ", desc).strip()
        if not desc:
            return "Précisez le produit, par exemple « estime prix cahier 200p »."
        return price_reply(desc, catalog, linear, forest, neural)

    if re.search(r"similaire|semblable|alternative", t):
        p = find_product(msg, catalog) or (shown[0] if shown else None)
        if not p:
            return "Similaire à quel produit ?"
        found = similar_products(p, catalog)
        if not found:
            return f"Aucun produit similaire à « {p['titre']} » en stock."
        lines = [f"Produits similaires à {p['titre']} :"]
        for n, f in enumerate(found, 1):
            lines.append(f"{n}. {f['product']['titre']} : {money(float(f['product']['prix']))}"
                         f" (similarité {round(f['score'] * 100)} %)")
        s["last_ids"] = [f["product"]["id"] for f in found]
        return "\n".join(lines)

    # --- Analyse Groq ---
    a = analyze(msg, shown, s)
    intent = a["intent"]

    # --- Impression ---
    print_text = str(a.get("print_question") or "").lower()
    print_intent = detect_print_intent(msg.lower())
    if not print_intent and intent == "print" and print_text:
        print_intent = detect_print_intent(print_text)
    if print_intent:
        rates = get_rates()
        if not rates:
            return "Les tarifs d'impression ne sont pas disponibles pour le moment."
        s["last_ids"] = []
        plain = describe_print_answer(rates, print_intent)
        return write_reply(msg, "Tarifs d'impression :\n" + plain, plain, s)

    # --- Conversation ---
    if intent in ("chat", "print"):
        return write_reply(
            msg,
            "Tu peux : chercher un produit, filtrer par budget, proposer un top 5, calculer un total, "
            "donner les tarifs d'impression.",
            "Bonjour ! Cherchez un produit, demandez le « top 5 », un budget ou les tarifs d'impression.", s)

    # --- Sélection des produits ---
    sort = a.get("sort")
    price = lambda p: float(p["prix"])
    items: dict[int, dict] = {}

    if intent == "followup":
        if not shown:
            return "De quel produit parlez-vous ? Donnez son nom ou demandez le « top 5 »."
        positions = [int(p) for p in (a.get("positions") or []) if str(p).lstrip("-").isdigit()]
        for pos in positions or range(1, len(shown) + 1):
            pos = len(shown) if pos == -1 else pos
            if 1 <= pos <= len(shown):
                items[pos] = shown[pos - 1]
        if not items:
            return f"La liste contient {len(shown)} produit(s). Lequel voulez-vous ?"
        if sort in ("price_asc", "price_desc"):
            pick = (min if sort == "price_asc" else max)(items, key=lambda k: price(items[k]))
            items = {pick: items[pick]}
    else:
        lo, hi, target = num(a, "min_price"), num(a, "max_price"), num(a, "target_price")
        words = correct_words(keywords([str(w) for w in (a.get("keywords") or [])]), catalog)

        pool = [p for p in catalog if (lo is None or price(p) >= lo) and (hi is None or price(p) <= hi)]
        if not words:
            pool = [p for p in pool if int(p["quantite"]) > 0]
        else:
            patterns = [re.compile(r"(?<!\w)" + re.escape(w)) for w in words]
            scored = []
            for p in pool:
                text = normalize(p["titre"] + " " + (p.get("categorie") or ""))
                score = sum(1 for pat in patterns if pat.search(text))
                if score:
                    scored.append((score, p))
            scored.sort(key=lambda x: x[0], reverse=True)         # stable, comme arsort PHP 8
            if scored and sort:
                best = scored[0][0]
                scored = [x for x in scored if x[0] == best]
            pool = [p for _, p in scored]

        if sort == "price_asc":
            pool.sort(key=price)
        elif sort == "price_desc":
            pool.sort(key=price, reverse=True)
        elif target is not None:
            pool.sort(key=lambda p: abs(price(p) - target))
        elif intent == "top":
            pool.sort(key=lambda p: int(p["quantite"]), reverse=True)
        elif not words and hi is not None:
            pool.sort(key=price, reverse=True)
        elif not words:
            pool.sort(key=price)

        items = {n: p for n, p in enumerate(pool[:5], 1)}
        if not items:
            return "Je n'ai rien trouvé. Essayez un autre nom ou un autre budget."
        s["last_ids"] = [p["id"] for p in items.values()]       # un suivi ne change pas la liste

    # --- Lignes et total (calculés par Python, jamais par Groq) ---
    qty = max(1, min(1000, int(num(a, "quantity") or 1)))
    lines, total, orderable = [], 0.0, True
    for n, p in items.items():
        stock = int(p["quantite"])
        line = f"{n}. {p['titre']} : {money(price(p))}, {'disponible' if stock > 0 else 'épuisé'}"
        if qty > 1:
            line += f" | {qty} exemplaires = {money(qty * price(p))}"
            if stock < qty:
                line += " (stock insuffisant)"
                orderable = False
        total += qty * price(p)
        lines.append(line)
    if intent == "followup" and len(items) > 1:
        lines.append(f"Total de ces produits (x{qty}) : {money(total)}" + ("" if orderable else " (stock insuffisant)"))

    plain = "\n".join(lines)
    return write_reply(msg, "Produits :\n" + plain, plain, s)


@router.post("")
def chat(body: ChatIn, request: Request, response: Response):
    msg = body.message.strip()[:500]
    sid = request.cookies.get("sid") or uuid4().hex
    response.set_cookie("sid", sid, httponly=True, samesite="lax")
    if not msg:
        return {"reply": "Écrivez un produit, « top 5 », un budget ou « tarifs d'impression »."}

    s = SESSIONS.setdefault(sid, {"history": [], "last_ids": []})
    reply = handle(msg, s)
    s["history"] = (s["history"] + [{"role": "user", "content": msg},
                                    {"role": "assistant", "content": reply}])[-HISTORY_SIZE:]
    return {"reply": reply}