from datetime import datetime, timezone
from .db import supabase

def save_session(sid: str):
    try:
        supabase.table("sessions").upsert(
            {"sid": sid, "updated_at": datetime.now(timezone.utc).isoformat()},
            on_conflict="sid",
        ).execute()
    except Exception as e:
        print("save_session:", e)