import time
from typing import Literal, Optional
from fastapi import APIRouter
from pydantic import BaseModel, Field

from models.search_engine import MATIERE_INDEX, SEARCH_THRESHOLD, build_index, load_items_pg, prepare, search_index

router = APIRouter(prefix="/api/search")

_cache = {"index": None, "at": 0.0}
TTL = 60

def get_index() -> dict:
    if _cache["index"] is None or time.time() - _cache["at"] > TTL:
        _cache["index"] = build_index(load_items_pg())
        _cache["at"] = time.time()
    return _cache["index"]

class SearchIn(BaseModel):
    query: str = Field(min_length=1, max_length=200)
    maxPrice: Optional[float] = Field(None, ge=0)
    type: Optional[Literal["livre", "papeterie"]] = None
    matiere: Optional[Literal[tuple(MATIERE_INDEX)]] = None
    niveau: Optional[int] = Field(None, ge=1, le=6) 
    onlyAvailable: bool = False

@router.post("")
def search(body: SearchIn):
    results = search_index(
        get_index(), body.query,
        max_price=body.maxPrice,
        type=body.type,
        matiere=body.matiere or "",
        niveau=body.niveau,
        only_available=body.onlyAvailable,
    )
    return {"query": body.query, "normalized": prepare(body.query),
            "threshold": SEARCH_THRESHOLD, "count": len(results), "results": results}