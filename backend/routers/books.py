from typing import Annotated
from fastapi import APIRouter, Query
from data.productsdb import getProduitsByType
from models.search_engine import type_code

router = APIRouter(prefix="/api/books")


@router.get("")
def getBooks(type: Annotated[str | None, Query()] = None):
    res = getProduitsByType(type)
    return res