from datetime import datetime, timezone
from .db import supabase

def load_session(sid: str):
    try:
        res = supabase.table("sessions").select("sid").eq("sid", sid).limit(1).execute()
        if res.data:
            return res.data[0]
    except Exception as e:
        print("load_session:", e)
    return sid


def save_session(sid: str):
    try:
        supabase.table("sessions").upsert(
            {"sid": sid, "updated_at": datetime.now(timezone.utc).isoformat()},
            on_conflict="sid",
        ).execute()
    except Exception as e:
        print("save_session:", e)