"""Local stdio only. Never read or export browser credentials."""
import re
from pathlib import Path
from threading import Lock
from time import sleep
from urllib.parse import urlencode

from bs4 import BeautifulSoup
from playwright.sync_api import sync_playwright, Error
from toloka_mcp.trackers.auth_status import blocked, browser_error, explain
from toloka_mcp.trackers.dates import release_date

BASE = "https://toloka.to/"
PROFILE = Path.home() / ".toloka-mcp" / "chromium"
gate = Lock()


def session_state(html):
    soup = BeautifulSoup(html, "html.parser")
    if soup.select_one("input[type=password]"):
        return "login_required"
    if any(re.search(r"^(?:Вихід|Вийти|Logout|Log out)(?:$|\s*\[)", a.get_text(strip=True) or a.get("title",""), re.I)
           or re.search(r"login\.php\?.*\blogout=true",a["href"]) for a in soup.select("a[href]")):
        return "signed_in"
    if soup.select_one('input[type=password], a[href*="login.php"]:not([href*="logout"])'):
        return "login_required"
    return "unexpected_page"


def parse(html):
    state = session_state(html)
    if state == "unexpected_page":
        return {"status":state}
    if state == "login_required":
        return {"status":"login_required", "message":"Виконайте uv run kit.py login у папці проєкту"}
    soup = BeautifulSoup(html, "html.parser")
    topics = {}
    for a in soup.select("tr a.genmed[href]"):
        match = re.fullmatch(r"(?:https://toloka\.to/|/)?t([1-9]\d{0,9})/?(?:[?#].*)?", a["href"])
        title = " ".join(a.get_text().split())[:300]
        if match and title:
            from toloka_mcp.presentation.results import metadata
            row = a.find_parent("tr")
            topic = {"title":title, "url":BASE+"t"+match[1], **metadata(row)}
            # The tracker's results table puts «Додано» in column 13.
            cell = row.select_one(":scope > td:nth-child(13)")
            if cell:
                stamp = cell.select_one("time[datetime]")
                date = release_date(stamp["datetime"]) if stamp else None
                if added_on := date or release_date(cell.get_text(" ", strip=True)):
                    topic["added_on"] = added_on
            topics[match[1]] = topic
    text = " ".join(soup.stripped_strings)
    if not topics and not re.search("нічого не знайдено|Пошук дав 0 результат", text, re.I):
        return {"status":"unexpected_page"}
    return {"status":"ok", "first_page_only":True, "topics":list(topics.values())}


def check_session(page):
    response = page.goto(BASE+"tracker.php",wait_until="domcontentloaded",timeout=15000)
    if not page.url.startswith(BASE):
        return "unexpected_redirect"
    return blocked(response,page) or session_state(page.content())


def browse(terms, login=False, logout=False, terminal=False, probe=False):
    try:
        return _browse(terms,login,logout,terminal,probe)
    except Error as exc:
        code = browser_error(exc)
        if login or logout:
            raise SystemExit(explain("toloka",code)) from None
        return [{"status":code}]


def _browse(terms,login,logout,terminal,probe):
    with gate, sync_playwright() as pw:
        if not (login or logout) and not PROFILE.exists():
            return [{"status":"login_required","message":"Виконайте uv run kit.py login"}]
        PROFILE.mkdir(parents=True, exist_ok=True, mode=0o700)
        ctx = pw.chromium.launch_persistent_context(str(PROFILE), channel="chromium", headless=(login and terminal) or not (login or logout),
                                                    accept_downloads=False, service_workers="block")
        try:
            page = ctx.new_page()
            if probe:
                state = check_session(page)
                return [{"status":"ok" if state=="signed_in" else state}]
            if logout:
                page.goto(BASE, wait_until="domcontentloaded")
                input("Натисніть «Вихід» на Толоці, потім Enter у терміналі. ")
                return
            if login:
                response = page.goto(BASE+"login.php", wait_until="domcontentloaded")
                if terminal and (problem := blocked(response,page)):
                    raise SystemExit(explain("toloka",problem))
                if terminal:
                    from toloka_mcp.trackers.utopia import hidden
                    from urllib.parse import urljoin
                    form = page.locator('form[name="login"]')
                    if (not page.url.startswith(BASE) or form.count() != 1 or
                            urljoin(page.url, form.get_attribute("action") or "") != BASE+"login.php" or
                            (form.get_attribute("method") or "").lower() != "post"):
                        if page.url.startswith(BASE) and session_state(page.content()) == "signed_in":
                            return "signed_in"
                        raise SystemExit("Форма недоступна. Спробуйте uv run kit.py login toloka --browser")
                    page.route("**/*", lambda route: route.continue_()
                               if route.request.url.startswith(BASE) else route.abort())
                    username = input("Логін Толоки: ").strip()
                    if not username:
                        raise SystemExit("Введіть логін Толоки.")
                    password = hidden("Пароль Толоки: ")
                    if not password:
                        raise SystemExit("Порожній пароль. Запит не надіслано.")
                    form.locator('[name=username]').fill(username)
                    form.locator('[name=autologin]').check()
                    form.locator('[name=password]').fill(password)
                    del password
                    form.locator('[name=login]').click()
                else:
                    input("Увійдіть на Толоці. Для наступних запусків виберіть «Запам’ятати». Потім Enter тут. ")
                state = check_session(ctx.new_page())
                print(f"Стан сесії Толоки: {state}")
                return state
            page.route("**/*", lambda route: route.continue_() if
                       route.request.resource_type == "document" and
                       route.request.url.startswith((BASE+"tracker.php?",BASE+"login.php")) else route.abort())
            results = []
            for term in terms:
                if results:
                    sleep(1.25)
                try:
                    response = page.goto(BASE+"tracker.php?"+urlencode({"nm":term}),
                                         wait_until="domcontentloaded", timeout=10000)
                    issue = blocked(response,page)
                    row = {"status":issue} if issue else parse(page.content())
                except Error as exc:
                    row = {"status":browser_error(exc)}
                results.append(row)
                if row["status"] != "ok":
                    break
            return results
        finally:
            ctx.close()


if __name__ == "__main__":
    browse([], login=True)
