from typing import Annotated
from fastapi import APIRouter, Query
from data.productsdb import getAllProduits

router = APIRouter(prefix="/api/books")

@router.get("")
def getBooks(type: Annotated[str | None, Query()] = None):
    res = getAllProduits()
    return res