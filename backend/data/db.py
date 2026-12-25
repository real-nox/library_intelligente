import os
from supabase import create_client, Client
from dotenv import load_dotenv

load_dotenv()

SUPABASE_URL = os.getenv("SUPABASE_URL")
SUPABASE_KEY = os.getenv("SUPABASE_PUBLISHABLE_KEY")
SUPABASE_SECRET_KEY = os.getenv("SUPABASE_SECRET_KEY")

if not SUPABASE_URL or not SUPABASE_KEY or not SUPABASE_SECRET_KEY:
    raise RuntimeError("Missing SUPABASE_URL, SUPABASE_PUBLISHABLE_KEY or SUPABASE_SECRET_KEY in environment")

supabase: Client = create_client(SUPABASE_URL, SUPABASE_KEY)               # existing routes
supabase_admin: Client = create_client(SUPABASE_URL, SUPABASE_SECRET_KEY)  # server-only: orders, stock