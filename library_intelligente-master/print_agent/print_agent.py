import json
import os
import re
import subprocess
import sys
import tempfile
import time
import urllib.error
import urllib.request

API_URL = os.environ.get("PRINT_API_URL", "").rstrip("/")
AGENT_KEY = os.environ.get("PRINT_AGENT_KEY", "")
SUMATRA = os.environ.get("SUMATRA_PATH", r"C:\Program Files\SumatraPDF\SumatraPDF.exe")
PRINTER = os.environ.get("PRINTER_NAME", "")
INTERVAL = 5
PRINT_TIMEOUT = 300

CODE_RE = re.compile(r"^[A-HJ-NP-Z2-9]{6}$")
RANGE_RE = re.compile(r"^\d{1,3}(-\d{1,3})?(,\d{1,3}(-\d{1,3})?)*$")


def request(method, path, data=None):
    body = json.dumps(data).encode() if data is not None else None
    req = urllib.request.Request(API_URL + path, data=body, method=method)
    req.add_header("X-Agent-Key", AGENT_KEY)
    if body is not None:
        req.add_header("Content-Type", "application/json")
    with urllib.request.urlopen(req, timeout=30) as res:
        return res.read()


def set_status(code, status, error=None):
    payload = {"status": status}
    if error:
        payload["error"] = error
    request("POST", f"/api/print/agent/{code}/status", payload)


def check_job(job):
    copies = job.get("copies")
    page_range = job.get("page_range")
    if not isinstance(job.get("code"), str) or not CODE_RE.match(job["code"]):
        return "Code invalide."
    if isinstance(copies, bool) or not isinstance(copies, int) or not 1 <= copies <= 20:
        return "Nombre de copies invalide."
    if page_range is not None and (not isinstance(page_range, str) or not RANGE_RE.match(page_range)):
        return "Plage de pages invalide."
    if not isinstance(job.get("color"), bool):
        return "Réglage couleur invalide."
    return None


def print_settings(job):
    parts = []
    if job["page_range"]:
        parts.append(job["page_range"])
    parts.append("color" if job["color"] else "monochrome")
    if job["copies"] > 1:
        parts.append(f"{job['copies']}x")
    return ",".join(parts)


def print_pdf(path, job):
    target = ["-print-to", PRINTER] if PRINTER else ["-print-to-default"]
    cmd = [SUMATRA, *target, "-print-settings", print_settings(job), "-silent", "-exit-when-done", path]
    result = subprocess.run(cmd, capture_output=True, timeout=PRINT_TIMEOUT)
    if result.returncode != 0:
        raise RuntimeError(f"SumatraPDF a retourné le code {result.returncode}.")


def handle(job):
    code = job.get("code")
    problem = check_job(job)
    if problem:
        set_status(code, "printing")
        set_status(code, "failed", problem)
        return
    try:
        set_status(code, "printing")
    except urllib.error.HTTPError as e:
        if e.code == 409:
            return
        raise
    path = None
    try:
        content = request("GET", f"/api/print/agent/{code}/file")
        if not content.startswith(b"%PDF-"):
            raise RuntimeError("Le fichier reçu n'est pas un PDF.")
        fd, path = tempfile.mkstemp(suffix=".pdf")
        with os.fdopen(fd, "wb") as f:
            f.write(content)
        print_pdf(path, job)
        set_status(code, "done")
        print(f"{code} : imprimé")
    except Exception as e:
        print(f"{code} : échec ({e})")
        try:
            set_status(code, "failed", str(e)[:300])
        except Exception as e2:
            print("statut non envoyé :", e2)
    finally:
        if path and os.path.exists(path):
            os.remove(path)


def main():
    if os.name != "nt":
        sys.exit("Cet agent fonctionne uniquement sous Windows (SumatraPDF).")
    if not API_URL or len(AGENT_KEY) < 16:
        sys.exit("Définissez PRINT_API_URL et PRINT_AGENT_KEY (16 caractères minimum).")
    if not os.path.isfile(SUMATRA):
        sys.exit(f"SumatraPDF introuvable : {SUMATRA}")
    print("Agent d'impression démarré.")
    while True:
        try:
            data = json.loads(request("GET", "/api/print/agent/next"))
            job = data.get("job")
            if job:
                handle(job)
                continue
        except Exception as e:
            print("connexion à l'API :", e)
        time.sleep(INTERVAL)


if __name__ == "__main__":
    main()
