"""Safe status codes shared by CLI and MCP. Never print browser exception details."""
from playwright.sync_api import TimeoutError as BrowserTimeout


def browser_error(exc):
    text = str(exc).lower()
    if "singleton" in text or "user data directory is already in use" in text:
        return "profile_busy"
    if "executable doesn't exist" in text:
        return "chromium_missing"
    if isinstance(exc, BrowserTimeout):
        return "timeout"
    if "net::err_" in text:
        return "network_error"
    if "target page, context or browser has been closed" in text:
        return "browser_closed"
    return "browser_error"


def blocked(response, page):
    if "just a moment" in page.title().lower():
        return "browser_check_required"
    if response is None:
        return "network_error"
    if response.status == 429:
        return "rate_limited"
    if response.status == 403:
        return "access_denied"
    if not response.ok and response.status != 401:
        return "http_error"
    return None


def explain(site, state):
    manual = f"uv run --frozen python kit.py login {site} --browser"
    advice = {
        "ok":"Сесія активна.",
        "login_required":f"Потрібен вхід. Виконайте uv run --frozen python kit.py login {site}",
        "browser_check_required":f"Сайт просить перевірку браузера. Виконайте {manual}",
        "access_denied":f"Сайт відмовив у доступі. Перевірте вхід через {manual}",
        "profile_busy":"Закрийте інші сеанси MCP та вікна входу цього трекера і повторіть.",
        "chromium_missing":"Виконайте uv run --frozen python -m playwright install chromium",
        "network_error":"Перевірте з’єднання із сайтом.",
        "timeout":"Сайт не відповів вчасно. Повторіть перевірку пізніше.",
        "rate_limited":"Забагато запитів. Зачекайте перед повторною перевіркою.",
        "browser_closed":"Не закривайте вікно входу до завершення перевірки.",
        "unexpected_page":"Сторінку не розпізнано. Стан входу невідомий.",
        "session_lost":f"Після перезапуску сесія зникла. Виберіть «Запам’ятати» через {manual}",
        "not_configured":"UTP ще не підключено. Виконайте uv run --frozen python kit.py login utp",
    }
    return f"{site} · {state} · "+advice.get(state,"Не вдалося перевірити доступ.")
