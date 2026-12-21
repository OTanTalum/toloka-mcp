"""UTP.to UNIT3D API. Only public release metadata leaves this module."""
from getpass import getpass, GetPassWarning
from pathlib import Path
import re
import warnings
from time import sleep

import httpx
import keyring
from keyring.errors import KeyringError
from toloka_mcp.trackers.dates import release_date

SERVICE = "toloka-mcp:utp.to"
MARKER = Path.home() / ".toloka-mcp" / "utp-enabled"
API = "https://utp.to/api/torrents"


def hidden(prompt):
    with warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            return getpass(prompt)
        except GetPassWarning:
            raise SystemExit("Відкрийте інтерактивний термінал без запису вводу.") from None


def request(client, name=None):
    params = {"perPage": 1 if name is None else 100}
    if name is not None:
        params["name"] = name
    try:
        response = client.get(API if name is None else API+"/filter", params=params)
        if response.status_code == 401:
            return {"status":"login_required"}
        if response.status_code == 403:
            return {"status":"access_denied"}
        if response.status_code == 429:
            return {"status":"rate_limited"}
        if response.status_code != 200:
            return {"status":"http_error"}
        rows = response.json()["data"]
        if not isinstance(rows, list):
            return {"status":"unexpected_page"}
        topics = []
        for row in rows:
            a = row["attributes"]
            title = a["name"]
            ident = str(row.get("id",""))
            match = re.fullmatch(r"https://utp\.to/torrents/(\d+)/?(?:\?.*)?", a.get("details_link") or "")
            if match:
                ident = match[1]
            if not re.fullmatch("[1-9][0-9]{0,11}", ident) or not isinstance(title,str):
                continue
            t = {"title":title[:300], "url":"https://utp.to/torrents/"+ident, "tracker":"UTP"}
            if added_on := release_date(a.get("created_at")):
                t["added_on"] = added_on
            imdb = str(a.get("imdb_id","")).removeprefix("tt")
            if re.fullmatch("[1-9][0-9]{4,9}|0[0-9]{6,9}",imdb):
                t["imdb"] = "tt"+imdb.zfill(7)
            for field in ("size","seeders"):
                if re.fullmatch("[0-9]{1,18}",str(a.get(field))):
                    t[field] = int(a[field])
            topics.append(t)
        if rows and not topics:
            return {"status":"unexpected_page"}
        return {"status":"ok", "topics":topics, "first_page_only":True}
    except httpx.HTTPError:
        return {"status":"network_error"}
    except (ValueError, TypeError, KeyError, AttributeError):
        return {"status":"unexpected_page"}


def client_for(token):
    return httpx.Client(headers={"Authorization":"Bearer "+token,"Accept":"application/json"},
                        timeout=10, follow_redirects=False)


def credential(action):
    try:
        if action == "logout":
            MARKER.unlink(missing_ok=True)
            if keyring.get_password(SERVICE,"api"):
                keyring.delete_password(SERVICE,"api")
            print("UTP вимкнено. Локальний ключ видалено.")
            return
        if action == "login":
            token = hidden("UTP.to → My Settings → API Key. Вставте ключ і натисніть Enter: ").strip()
        else:
            token = keyring.get_password(SERVICE,"api") if MARKER.exists() else None
        if not token or not token.isascii() or not token.isprintable():
            raise SystemExit("UTP потребує API-ключа. Виконайте uv run kit.py login utp")
        with client_for(token) as client:
            state = request(client)["status"]
        if state != "ok":
            raise SystemExit(f"UTP · {state}. Перевірте доступ до API та ключ.")
        if action == "login":
            MARKER.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
            keyring.set_password(SERVICE,"api",token)
            MARKER.write_text("api",encoding="ascii")
        print("UTP · доступ до API підтверджено.")
    except (KeyringError, OSError, RuntimeError):
        raise SystemExit("Перевірте доступ до системного сховища ключів.") from None


def web_mode():
    return MARKER.exists() and MARKER.read_text(encoding="ascii") == "browser"


def browse(terms):
    if not MARKER.exists():
        return [{"status":"login_required"}]
    if web_mode():
        from toloka_mcp.trackers import utp_web
        return utp_web.browse(terms)
    try:
        token = keyring.get_password(SERVICE,"api")
    except Exception:
        return [{"status":"keyring_unavailable"}]
    if not token:
        return [{"status":"login_required"}]
    pages = []
    with client_for(token) as client:
        for term in terms:
            if pages:
                sleep(1)
            pages.append(request(client,term))
            if pages[-1]["status"] != "ok":
                break
    return pages
