"""Guest search over Mazepa's published sitemap and public topic titles."""
from pathlib import Path
from toloka_mcp.search.public_cache import PublicCache
import re
from tempfile import NamedTemporaryFile
from threading import Lock
from time import sleep, time

import httpx
from bs4 import BeautifulSoup
from defusedxml.ElementTree import fromstring

BASE = "https://mazepa.to/"
CACHE = Path.home()/".toloka-mcp"/"mazepa-index.txt"
TOPIC = re.compile(r"https://mazepa\.to/topic-([a-zA-Z0-9_-]+)-t=([1-9]\d{0,10})\.html")
MAP = re.compile(r"https://mazepa\.to/sitemap/sitemap_dynamic(?:_\d+)?\.xml")
LOCK = Lock()
TITLES = PublicCache(512, 900)
UA = str.maketrans(dict(zip("абвгґдеєжзиіїйклмнопрстуфхцчшщьюя",
    "a b v g g d e je zh z y i ji j k l m n o p r s t u f h c ch sh shch _ ju ja".split())))


def slug(text):
    text = text.casefold().translate(UA).replace("_","").replace("’","").replace("'","")
    return "-".join(re.findall("[a-z0-9]+",text))


def locations(client,url):
    res = client.get(url)
    res.raise_for_status()
    root = fromstring(res.content)
    return [node.text.strip() for node in root.findall("./*/{*}loc") if node.text]


def index(client):
    with LOCK:
        if CACHE.exists() and time()-CACHE.stat().st_mtime < 86400:
            return CACHE.read_text(encoding="utf8").splitlines()
        parts = [u for u in locations(client,BASE+"sitemap.xml") if MAP.fullmatch(u)]
        if not 1 <= len(parts) <= 32:
            raise ValueError("unexpected sitemap")
        urls = {}
        for part in parts:
            for url in locations(client,part):
                match = TOPIC.fullmatch(url)
                if match:
                    urls[match[2]] = url
        if not urls:
            raise ValueError("empty sitemap")
        values = list(reversed(urls.values()))
        CACHE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with NamedTemporaryFile("w",encoding="utf8",dir=CACHE.parent,delete=False) as f:
            f.write("\n".join(values))
        Path(f.name).replace(CACHE)
        return values


def title(client,url):
    res = client.get(url)
    res.raise_for_status()
    from toloka_mcp.presentation.results import metadata
    soup = BeautifulSoup(res.content,"html.parser")
    tag = soup.title
    text = tag.get_text(strip=True) if tag else ""
    name, sep, _ = text.partition(" - Мазепа Торент")
    if not sep or name.casefold() in ("увійти","помилка","інформація"):
        raise ValueError("unexpected topic")
    size = soup.find(string=re.compile(r"^\s*Розмір\s*:\s*$",re.I))
    info = metadata(soup)
    info.pop("size",None)
    if size and size.find_parent("tr"):
        info.update(metadata(size.find_parent("tr")))
    return {"title":name[:300],**info}


def browse(terms):
    with httpx.Client(timeout=12,follow_redirects=False) as client:
        try:
            urls = index(client)
        except Exception:
            return [{"status":"index_unavailable"} for _ in terms]
        candidates = []
        for term in terms:
            key = slug(term)
            matches = []
            if key:
                for url in urls:
                    if key in url and (m := TOPIC.fullmatch(url)) and "-"+key+"-" in "-"+m[1]+"-":
                        matches.append(url)
                        if len(matches)==51:
                            break
            candidates.append(matches)
        # Share a bounded title lookup budget fairly between films.
        checked = {}
        for group in candidates:
            for url in group[:50]:
                cached = TITLES.get(url)
                if cached is not None:
                    checked[url] = cached
        requests = 0
        stop = False
        for pos in range(50):
            for group in candidates:
                if len(group)<=pos or group[pos] in checked:
                    continue
                if requests:
                    sleep(0.6)
                requests += 1
                url = group[pos]
                try:
                    checked[url] = TITLES.put(url,title(client,url))
                except httpx.HTTPStatusError as exc:
                    stop = exc.response.status_code in (403,429) or exc.response.status_code >= 500
                    checked[url] = None
                except httpx.RequestError:
                    stop = True
                    checked[url] = None
                except ValueError:
                    checked[url] = None
                if stop or requests >= 18:
                    break
            if stop or requests >= 18:
                break
        pages = []
        for term,group in zip(terms,candidates):
            rows = []
            for url in group[:50]:
                info = checked.get(url)
                fallback = TOPIC.fullmatch(url)[1].replace("-"," ").replace(" sezon "," сезон ")
                rows.append(dict(**(info or {"title":fallback}),url=url,tracker="Mazepa",
                                 evidence="page_title" if info else "sitemap_only"))
            pages.append(dict(status="ok" if slug(term) else "unsupported_query",
                              topics=rows,truncated=len(group)>50))
        return pages
