import os
import re
import secrets
import time
from datetime import datetime, timedelta, timezone
from decimal import ROUND_HALF_UP, Decimal
from io import BytesIO

from pypdf import PdfReader
from supabase import create_client

from data.db import SUPABASE_URL, supabase
from utils.data import get_rates

BUCKET = "print-files"
MAX_SIZE = 20 * 1024 * 1024
MAX_PAGES = 200
MAX_COPIES = 20
MAX_UPLOADS_PER_HOUR = 10
CODE_TTL = timedelta(hours=24)
CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
CODE_RE = re.compile(r"^[A-HJ-NP-Z2-9]{6}$")
RANGE_RE = re.compile(r"^\d{1,3}(-\d{1,3})?(,\d{1,3}(-\d{1,3})?)*$")

_last_cleanup = 0.0

# Clé secrète (serveur uniquement) : permet de garder la table et le bucket fermés au public.
_secret = os.getenv("SUPABASE_PUBLISHABLE_KEY")
print_db = create_client(SUPABASE_URL, _secret) if _secret else supabase


class PrintError(Exception):
    def __init__(self, message: str, status: int = 422):
        super().__init__(message)
        self.message = message
        self.status = status


def jobs():
    return print_db.table("print_jobs")


def storage():
    return print_db.storage.from_(BUCKET)


def read_pdf(content: bytes) -> int:
    if not content:
        raise PrintError("Le fichier est vide.")
    if len(content) > MAX_SIZE:
        raise PrintError("Le fichier dépasse 20 Mo.", 413)
    if not content.startswith(b"%PDF-"):
        raise PrintError("Le fichier n'est pas un PDF valide.")
    try:
        reader = PdfReader(BytesIO(content))
        if reader.is_encrypted:
            raise PrintError("Les PDF protégés par mot de passe sont refusés.")
        total = len(reader.pages)
    except PrintError:
        raise
    except Exception:
        raise PrintError("Le fichier PDF est illisible ou corrompu.")
    if total < 1:
        raise PrintError("Le PDF ne contient aucune page.")
    if total > MAX_PAGES:
        raise PrintError("Le document dépasse 200 pages.")
    return total


def parse_copies(value) -> int:
    if isinstance(value, bool):
        raise PrintError("Nombre de copies invalide.")
    try:
        n = int(str(value).strip())
    except (TypeError, ValueError):
        raise PrintError("Nombre de copies invalide.")
    if not 1 <= n <= MAX_COPIES:
        raise PrintError("Le nombre de copies doit être entre 1 et 20.")
    return n


def parse_color(value) -> bool:
    if isinstance(value, bool):
        return value
    text = str(value).strip().lower()
    if text == "true":
        return True
    if text == "false":
        return False
    raise PrintError("Réglage noir et blanc ou couleur invalide.")


def parse_pages(value, total: int) -> tuple[str | None, int]:
    text = re.sub(r"\s+", "", str(value or ""))
    if not text:
        return None, total
    if len(text) > 100 or not RANGE_RE.match(text):
        raise PrintError("Plage de pages invalide (exemple : 1-3,5).")
    selected = set()
    for part in text.split(","):
        start, _, end = part.partition("-")
        a = int(start)
        b = int(end) if end else a
        if a < 1 or a > b or b > total:
            raise PrintError(f"Plage de pages invalide : le document a {total} pages.")
        selected.update(range(a, b + 1))
    return text, len(selected)


def printer_config() -> dict:
    rows = print_db.table("printer_config").select("*").eq("id", 1).limit(1).execute().data or []
    return rows[0] if rows else {"name": None, "duplex": False, "detected": [], "seen_at": None}


def save_printer(changes: dict) -> None:
    print_db.table("printer_config").upsert({"id": 1, **changes}, on_conflict="id").execute()


def quote(total: int, pages, copies, color, duplex=False) -> dict:
    page_range, count = parse_pages(pages, total)
    n = parse_copies(copies)
    is_color = parse_color(color)
    rates = get_rates()
    if not rates:
        raise PrintError("Tarifs d'impression indisponibles.", 503)
    unit = Decimal(str(rates["print_color" if is_color else "print_bw"]))
    is_duplex = str(duplex).strip().lower() == "true"
    if is_duplex and not printer_config()["duplex"]:
        raise PrintError("Le recto-verso n'est pas disponible sur l'imprimante.")
    total_price = unit * count * n
    if is_duplex and count > 1:
        total_price *= 1 - Decimal(str(rates["duplex_discount_pct"])) / 100
    price = total_price.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)
    return {"page_range": page_range, "pages": count, "copies": n, "color": is_color, "duplex": is_duplex, "price": float(price)}


def clean_name(name: str | None) -> str:
    base = re.split(r"[\\/]", str(name or ""))[-1]
    base = re.sub(r"[\x00-\x1f\x7f]", "", base).strip()[:120]
    return base or "document.pdf"


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value)


def is_expired(row: dict) -> bool:
    return parse_time(row["expires_at"]) <= datetime.now(timezone.utc)


def find_job(code) -> dict | None:
    text = str(code or "").strip().upper()
    if not CODE_RE.match(text):
        return None
    rows = jobs().select("*").eq("code", text).limit(1).execute().data or []
    return rows[0] if rows else None


def check_quota(ip: str) -> None:
    since = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
    rows = jobs().select("id").eq("client_ip", ip).gte("created_at", since).execute().data or []
    if len(rows) >= MAX_UPLOADS_PER_HOUR:
        raise PrintError("Trop d'envois. Réessayez plus tard.", 429)


def create_job(content: bytes, file_name: str, total: int, q: dict, ip: str) -> dict:
    now = datetime.now(timezone.utc)
    for _ in range(5):
        code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))
        if find_job(code):
            continue
        path = f"{code}.pdf"
        try:
            storage().upload(path, content, {"content-type": "application/pdf"})
        except Exception as e:
            print("print upload:", e)
            raise PrintError("Enregistrement du fichier impossible.", 500)
        row = {
            "code": code, "status": "pending", "file_name": clean_name(file_name), "file_path": path,
            "file_size": len(content), "pages_total": total, "page_range": q["page_range"],
            "copies": q["copies"], "color": q["color"], "duplex": q["duplex"], "price": q["price"], "client_ip": ip,
            "created_at": now.isoformat(), "expires_at": (now + CODE_TTL).isoformat(),
        }
        try:
            jobs().insert(row).execute()
        except Exception as e:
            print("print insert:", e)
            try:
                storage().remove([path])
            except Exception:
                pass
            if "duplicate" in str(e).lower():
                continue
            raise PrintError("Enregistrement de la demande impossible.", 500)
        return row
    raise PrintError("Impossible de générer un code, réessayez.", 503)


def job_out(row: dict) -> dict:
    return {
        "code": row["code"], "status": row["status"], "file_name": row["file_name"],
        "pages_total": row["pages_total"], "page_range": row["page_range"], "copies": row["copies"],
        "color": row["color"], "duplex": bool(row.get("duplex")), "price": float(row["price"]), "created_at": row["created_at"],
        "expires_at": row["expires_at"], "has_file": bool(row.get("file_path")), "error": row.get("error"),
    }


def read_file(row: dict) -> bytes:
    if not row.get("file_path"):
        raise PrintError("Le fichier n'est plus disponible.", 410)
    try:
        return storage().download(row["file_path"])
    except Exception as e:
        print("print download:", e)
        raise PrintError("Le fichier n'est plus disponible.", 410)


def remove_file(row: dict) -> None:
    if not row.get("file_path"):
        return
    try:
        storage().remove([row["file_path"]])
    except Exception as e:
        print("print remove:", e)
        return
    jobs().update({"file_path": None}).eq("id", row["id"]).execute()


def cleanup_expired(force: bool = False) -> None:
    global _last_cleanup
    if not force and time.monotonic() - _last_cleanup < 60:
        return
    _last_cleanup = time.monotonic()
    now = datetime.now(timezone.utc).isoformat()
    try:
        jobs().update({"status": "expired"}).in_("status", ["pending", "released"]).lt("expires_at", now).execute()
        rows = jobs().select("id, file_path").lt("expires_at", now).execute().data or []
        for r in rows:
            remove_file(r)
    except Exception as e:
        print("cleanup_expired:", e)
