from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from data.db import supabase

from routers import books, admin, chat, search, historique, admin_print, print_jobs, orders, feedback   

app = FastAPI()

app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://libraryintelligente.vercel.app",
                   "http://localhost:5500", "http://127.0.0.1:5500",
                   "http://localhost:5000", "http://127.0.0.1:5000",
                   "http://127.0.0.1:3000", "http://localhost:3000"],
    allow_credentials=True, 
    allow_methods=["GET", "POST", "DELETE", "PUT"],
    allow_headers=["*"],
)

app.include_router(books.router)
app.include_router(chat.router)
app.include_router(historique.router)
app.include_router(admin.router)
app.include_router(search.router)
app.include_router(admin_print.router)
app.include_router(print_jobs.router)
app.include_router(orders.router)
app.include_router(feedback.router)
app.include_router(feedback.admin_router)

@app.get("/api/")
async def root():
    try:
        res = supabase.table("produits").select("*").execute()
        return res.data
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))