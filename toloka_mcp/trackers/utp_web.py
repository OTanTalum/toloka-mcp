"""UTP browser profile, independent of Toloka and API tokens."""
import re
from contextlib import contextmanager
from threading import Lock
from time import sleep
from urllib.parse import urlencode, urlsplit

from bs4 import BeautifulSoup
from playwright.sync_api import Error, sync_playwright

from toloka_mcp.trackers.utopia import MARKER, hidden
from toloka_mcp.trackers.auth_status import blocked, browser_error, explain
from toloka_mcp.trackers.dates import release_date

BASE = "https://utp.to"
PROFILE = MARKER.parent / "utp-chromium"
SEARCH = 'input#name, input[name="name"], input[wire\\:model\\.live="name"]'
gate = Lock()


@contextmanager
def browser(headless):
    PROFILE.mkdir(mode=0o700, parents=True, exist_ok=True)
    with gate, sync_playwright() as pw:
        ctx = pw.chromium.launch_persistent_context(
            str(PROFILE), channel="chromium", headless=headless,
            accept_downloads=False, service_workers="block")
        try:
            yield ctx
        finally:
            ctx.close()


def topics(html):
    soup = BeautifulSoup(html, "html.parser")
    result = {}
    for a in soup.select("a[href]"):
        match = re.fullmatch(r"(?:https://utp\.to)?/torrents/([1-9]\d{0,11})/?(?:[?#].*)?",a["href"])
        if not match or a.find_parent(["nav","aside","header","footer"]):
            continue
        text = " ".join(a.stripped_strings)[:300]
        if not text or text.isdigit():
            continue
        ident = match[1]
        if ident in result and len(result[ident]["title"]) >= len(text):
            continue
        item = dict(title=text,url=f"{BASE}/torrents/{ident}",tracker="UTP")
        row = a.find_parent("tr")
        if row:
            from toloka_mcp.presentation.results import metadata
            item.update(metadata(row))
            stamp = row.select_one(".torrent-search--list__age time[datetime]")
            if stamp and (added_on := release_date(stamp["datetime"])):
                item["added_on"] = added_on
            seeds = row.select_one(".torrent-listings__seeders, .torrent__seeders, td.seeders")
            if seeds and seeds.get_text(strip=True).isdigit():
                item["seeders"] = int(seeds.get_text(strip=True))
            size = re.search(r"(\d+(?:[.,]\d+)?)\s*([KMGT])iB\b", row.get_text(" ",strip=True),re.I)
            if size:
                item["size"] = int(float(size[1].replace(",","."))*1024**("KMGT".index(size[2].upper())+1))
        result[ident] = item
    return list(result.values())


def visit(page, term=None):
    url = BASE+"/torrents"
    if term is not None:
        url += "?"+urlencode({"name":term})
    response = page.goto(url,wait_until="domcontentloaded",timeout=20000)
    if not page.url.startswith(BASE+"/"):
        return {"status":"unexpected_redirect"}
    if issue := blocked(response,page):
        return {"status":issue}
    if urlsplit(page.url).path.startswith("/login") or page.locator("input[type=password]").count():
        return {"status":"login_required"}
    field = page.locator(SEARCH).first
    if not field.count():
        return {"status":"unexpected_page"}
    if term is None:
        return {"status":"ok"}
    if field.input_value() != term:
        try:
            page.wait_for_function("([s,t]) => document.querySelector(s)?.value === t",
                                   arg=[SEARCH,term], timeout=4000)
        except Error:
            return {"status":"filter_unconfirmed"}
    rows = topics(page.content())
    if not rows and not re.search(r"no (?:torrents|results|records)|нічого не знайдено|не знайдено торентів|0 результат",page.inner_text("body"),re.I):
        return {"status":"unexpected_page"}
    return {"status":"ok","first_page_only":True,"topics":rows}


def fill_login(page, login, password):
    if page.url.split("?")[0] != BASE+"/login":
        return False
    form = page.locator('form:has(input[type=password])')
    if form.count()!=1 or not form.evaluate(
            "f => f.method === 'post' && f.action === 'https://utp.to/login'"):
        return False
    user = form.locator('input[name=username], input[name=email]').first
    if not user.count():
        return False
    user.fill(login,timeout=3000)
    remember = form.locator('input[name=remember][type=checkbox]')
    if remember.count() and remember.is_visible():
        remember.check(timeout=3000)
    form.locator("input[type=password]").fill(password,timeout=3000)
    with page.expect_navigation(wait_until="domcontentloaded",timeout=20000):
        form.evaluate("f => f.requestSubmit()")
    return True


def probe():
    try:
        with browser(True) as ctx:
            return visit(ctx.new_page())["status"]
    except Error as exc:
        return browser_error(exc)


def credential(action, manual=False):
    try:
        if action == "logout":
            with browser(True) as ctx:
                ctx.clear_cookies()
            MARKER.unlink(missing_ok=True)
            print("UTP вимкнено. Cookie окремого профілю очищено.")
            return
        if action == "login":
            fallback = "Для ручного входу виконайте uv run kit.py login utp --browser"
            if not manual:
                login = input("UTP · логін: ").strip()
                if not login:
                    raise SystemExit("Введіть логін UTP.")
                password = hidden("UTP · пароль: ")
                if not password:
                    raise SystemExit("Порожній пароль. Запит не надіслано.")
            with browser(not manual) as ctx:
                page = ctx.new_page()
                response = page.goto(BASE+"/login", wait_until="domcontentloaded",timeout=30000)
                if not manual and (issue := blocked(response,page)):
                    raise SystemExit(explain("utp",issue))
                if manual:
                    input("У Chromium завершіть вхід і 2FA, увімкніть «Запам’ятати». Потім Enter тут. ")
                else:
                    try:
                        if not fill_login(page,login,password):
                            if visit(page)["status"] != "ok":
                                raise SystemExit("UTP · форму не знайдено. "+fallback)
                    except Error:
                        raise SystemExit("UTP · не вдалося завершити відправлення форми. "+fallback) from None
                    finally:
                        del password
                state = visit(page)["status"]
                if state != "ok":
                    raise SystemExit(f"UTP · {state}. Вхід не підтверджено. "+fallback)
        state = probe()
        if state != "ok":
            raise SystemExit(explain("utp","session_lost" if action=="login" and state=="login_required" else state))
        if action == "login":
            MARKER.write_text("browser",encoding="ascii")
        print("UTP · сесію підтверджено після перезапуску.")
    except Error as exc:
        raise SystemExit(explain("utp",browser_error(exc))) from None


def browse(terms):
    results = []
    try:
        with browser(True) as ctx:
            page = ctx.new_page()
            for term in terms:
                if results:
                    sleep(1.25)
                results.append(visit(page,term))
                if results[-1]["status"] != "ok":
                    break
    except Error as exc:
        results.append({"status":browser_error(exc)})
    return results
