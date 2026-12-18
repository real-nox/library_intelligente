from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from data.db import supabase

from routers import books, admin,chat,search

app = FastAPI()

app.add_middleware(
CORSMiddleware,
    allow_origins=["http://localhost:5500", "http://127.0.0.1:5000", "https://libraryintelligente.vercel.app"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(books.router)
app.include_router(chat.router)

@app.get("/")
async def root():
    try:
        res = supabase.table("produits").select("*").execute()
        return res.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))