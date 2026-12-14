"""Local stdio only. Never read or export browser credentials."""
import re
from pathlib import Path
from threading import Lock
from time import sleep
from urllib.parse import urlencode

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright

BASE = "https://toloka.to/"
PROFILE = Path.home() / ".toloka-mcp" / "chromium"
gate = Lock()


def parse(html):
    soup = BeautifulSoup(html, "html.parser")
    if not any(re.search("Вихід|Вийти", a.get_text()+a.get("title",""), re.I)
               or "login.php?logout=true" in a["href"] for a in soup.select("a[href]")):
        return {"status":"login_required", "message":"Виконайте uv run kit.py login у папці проєкту"}
    topics = {}
    for a in soup.select("tr a.genmed[href]"):
        match = re.fullmatch(r"(?:https://toloka\.to/|/)?t([1-9]\d{0,9})/?(?:[?#].*)?", a["href"])
        title = " ".join(a.get_text().split())[:300]
        if match and title:
            topics[match[1]] = {"title":title, "url":BASE+"t"+match[1]}
    text = " ".join(soup.stripped_strings)
    if not topics and not re.search("нічого не знайдено|Пошук дав 0 результат", text, re.I):
        return {"status":"unexpected_page"}
    return {"status":"ok", "first_page_only":True, "topics":list(topics.values())}


def browse(terms, login=False, logout=False):
    with gate, sync_playwright() as pw:
        if not (login or logout) and not PROFILE.exists():
            return [parse("")]
        PROFILE.mkdir(parents=True, exist_ok=True, mode=0o700)
        ctx = pw.chromium.launch_persistent_context(str(PROFILE), headless=not (login or logout),
                                                    accept_downloads=False, service_workers="block")
        try:
            page = ctx.new_page()
            if logout:
                page.goto(BASE, wait_until="domcontentloaded")
                input("Натисніть «Вихід» на Толоці, потім Enter у терміналі. ")
                return
            if login:
                page.goto(BASE+"login.php", wait_until="domcontentloaded")
                input("Увійдіть на Толоці. Для наступних запусків виберіть «Запам’ятати». Потім Enter тут. ")
                return
            page.route("**/*", lambda route: route.continue_() if
                       route.request.resource_type == "document" and
                       route.request.url.startswith(BASE+"tracker.php?") else route.abort())
            results = []
            for term in terms:
                if results:
                    sleep(1.25)
                try:
                    response = page.goto(BASE+"tracker.php?"+urlencode({"nm":term}),
                                         wait_until="domcontentloaded", timeout=10000)
                    row = parse(page.content()) if response and response.ok else {"status":"http_error"}
                except Exception:
                    row = {"status":"navigation_failed", "message":"Перевірте з’єднання та вхід"}
                results.append(row)
                if row["status"] != "ok":
                    break
            return results
        finally:
            ctx.close()


if __name__ == "__main__":
    browse([], login=True)
