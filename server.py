import os
import re
from threading import Lock
from time import monotonic
from urllib.parse import urlencode

import httpx
from bs4 import BeautifulSoup
from defusedxml import ElementTree
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from pydantic import Field
from typing import Annotated, Literal

domain = os.getenv("RENDER_EXTERNAL_HOSTNAME") or os.getenv("PUBLIC_HOST")
mcp = FastMCP("Toloka", host="0.0.0.0" if domain else "127.0.0.1",
              port=int(os.getenv("PORT", "8000")), stateless_http=True, json_response=True,
              transport_security=TransportSecuritySettings(
                  enable_dns_rebinding_protection=True,
                  allowed_hosts=[domain] if domain else ["localhost:*", "127.0.0.1:*"],
                  allowed_origins=["https://" + domain] if domain else ["http://localhost:*","http://127.0.0.1:*"]))
cache = {}
lock = Lock()
base = "https://toloka.to/"

def read(feed):
    with lock:
        expiry, rows = cache.get(feed, (0, []))
        if monotonic() < expiry:
            if not rows:
                raise ValueError("Толока тимчасово недоступна")
            return rows
        cache[feed] = monotonic()+30, []
        response = httpx.get(base + ("rss.php?t=1" if feed else ""), timeout=10,
                             headers={"User-Agent":"Toloka-MCP/0.1"})
        response.raise_for_status()
        if feed:
            items = ElementTree.fromstring(response.content).findall("./channel/item")
            pairs = [(i.findtext("title"), i.findtext("link")) for i in items]
        else:
            links = BeautifulSoup(response.content, "html.parser").select("a.forumlink[href]")
            pairs = [(a.get_text(strip=True), base+a["href"][1:]) for a in links if a["href"].startswith("/")]
        rows = [{"title":t[:500],"url":u} for t,u in pairs if t and re.fullmatch(r"https://toloka\.to/[tf]\d+",u or "")]
        if not rows:
            raise ValueError("Не вдалося прочитати дані Толоки")
        cache[feed] = monotonic()+300, rows
        return rows

Limit = Annotated[int, Field(ge=1, le=50)]

@mcp.tool()
def get_latest(limit: Limit = 10) -> list[dict]:
    """Нові теми з публічної RSS-стрічки Толоки."""
    return read(True)[:limit]

@mcp.tool()
def get_categories() -> list[dict]:
    """Розділи на головній сторінці Толоки."""
    return read(False)

@mcp.tool()
def search(query: Annotated[str, Field(min_length=1,max_length=150)], limit: Limit = 10) -> dict:
    """Пошук у назвах останніх тем RSS та посилання на пошук на трекері."""
    words = query.casefold().split()
    if not words:
        raise ValueError("Введіть запит")
    rows = read(True)
    return {"rss_matches":[r for r in rows if all(w in r["title"].casefold() for w in words)][:limit],
            "rss_count":len(rows),"tracker_url":base+"tracker.php?"+urlencode({"nm":query})}

@mcp.tool()
def tracker_search_link(
    query: Annotated[str, Field(min_length=1, max_length=150)],
    forum_id: Annotated[int, Field(gt=0)] | None = None,
    sort: Literal["date", "title", "section", "views", "size"] = "date",
    days: Literal[-1, 1, 3, 7, 14, 30, 90, 180, 360] = -1,
    author_only: bool = False,
) -> dict:
    """Створює посилання на пошук Толоки. Відкрийте його після входу.
    Результати не передаються в MCP. Для всього періоду задайте days=-1.
    forum_id — число з адреси підфоруму /f123.
    """
    if not query.strip():
        raise ValueError("Введіть запит")
    order = {"date":1, "title":2, "section":3, "views":6, "size":7}
    params = {"nm":query.strip(), "o":order[sort], "tm":days}
    if forum_id is not None:
        params["f[]"] = forum_id
    if author_only:
        params["sds"] = 4
    return {"url":base + "tracker.php?" + urlencode(params), "requires_login":True}


from catalog import films
from transfer import import_search_results, upload


@mcp.tool()
def search_by_director(director: Annotated[str, Field(min_length=1, max_length=100)]) -> dict:
    """Фільмографія Wikidata за повним ім’ям або QID. Покажіть batches для розширення Toloka MCP.
    Попросіть код після попереднього перегляду. Лише import_search_results підтверджує збіги на трекері.
    """
    return films(director)


if os.getenv("TRANSPORT") == "streamable-http":
    mcp.custom_route("/results", methods=["POST"])(upload)
    mcp.tool()(import_search_results)


if __name__ == "__main__":
    mcp.run(transport=os.getenv("TRANSPORT","stdio"))
