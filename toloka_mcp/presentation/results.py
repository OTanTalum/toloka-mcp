"""One release row for both MCP Markdown and terminal rendering."""
import re
from concurrent.futures import ThreadPoolExecutor
from urllib.parse import quote

import httpx
from toloka_mcp.search.releases import describe, norm
from toloka_mcp.search.public_cache import PublicCache

SCORES = PublicCache(512, 3600)

HEADERS = ("Трекер", "Назва", "Рік", "Додано", "Якість", "Розмір, ГБ", "IMDb", "Посилання")
YEAR = re.compile(r"(?<!\d)(?:19|20)\d{2}(?!\d)")
LINK = re.compile(r"https://(?:toloka\.to/t\d+|utp\.to/torrents/\d+|mazepa\.to/topic-[a-zA-Z0-9_-]+-t=\d+\.html)")


def metadata(node):
    fields = {}
    text = node.get_text(" ",strip=True)
    size = re.search(r"(?<![\d.])(\d+(?:[.,]\d+)?)\s*([KMGTКМГТ])([iі]?)[BБ]\b",text,re.I)
    if size:
        unit = size[2].upper().translate(str.maketrans("КМГТ","KMGT"))
        base = 1024 if size[3] else 1000
        fields["size"] = round(float(size[1].replace(",","."))*base**("KMGT".index(unit)+1))
    ids = {m[1] for a in node.select("a[href]") if (m:=re.match(
        r"https?://(?:www\.)?imdb\.com/title/(tt\d{6,10})\b",a["href"]))}
    if len(ids)==1:
        fields["imdb"] = ids.pop()
    return fields


def lookup(key):
    cached = SCORES.get(key)
    if cached is not None:
        return cached
    ident,name,year,kind = key
    try:
        if not ident:
            url = "https://v3-cinemeta.strem.io/catalog/movie/top/search="+quote(name,safe="")+".json"
            items = httpx.get(url,timeout=3).raise_for_status().json()["metas"]
            ids = {m.get("id") for m in items if norm(m.get("name"))==norm(name)
                   and str(m.get("releaseInfo"))==year}
            if len(ids)!=1:
                return None
            ident = ids.pop()
        if not re.fullmatch(r"tt\d{6,10}",ident or ""):
            return None
        canonical = (ident,"","",kind)
        cached = SCORES.get(canonical)
        if cached is not None:
            return SCORES.put(key,cached)
        url = f"https://v3-cinemeta.strem.io/meta/{kind}/{ident}.json"
        value = float(httpx.get(url,timeout=3).raise_for_status().json()["meta"]["imdbRating"])
        if 0 < value <= 10:
            SCORES.put(canonical,value)
            return SCORES.put(key,value)
        return None
    except (httpx.HTTPError,ValueError,TypeError,KeyError,AttributeError):
        return None


def clean(value):
    return " ".join(re.sub(r"[\x00-\x1f\x7f]", " ",str(value or "")).split())


def row(topic,film):
    t = describe(topic)
    raw = clean(t["title"])
    year = re.search(r"(?<=[(\[])(?:19|20)\d{2}(?=[)\]])",raw) or YEAR.search(raw,1)
    name = raw[:year.start()].rstrip(" ([.-") if year else raw
    year = str(film.get("year") or (year[0] if year else ""))
    kind = "series" if re.search(r"\b(?:сезон\w*|season|s\d{1,2}(?:e\d+)?)\b",raw,re.I) else "movie"
    ident = film.get("imdb") or t.get("imdb")
    query = film.get("en") or film.get("title") or name.split("/")[-1].strip()
    season = re.search(r"\b(?:сезон\w*\s*[:№]?\s*\d+(?:[-–]\d+)?|season\s*\d+|s\d{1,2}(?:e\d+)?)\b",raw,re.I)
    if season and season[0] not in name:
        name += " · "+season[0]
    key = (ident,"","",kind) if ident else None
    if not key and year and kind=="movie" and query and t.get("evidence")!="sitemap_only":
        key = (None,query,year,kind)
    quality = " · ".join(v for v in (t["quality"],t["source"],t["codec"],t["hdr"],t["edition"],
                         t["audio"] if t["audio"]!="Не вказано" else "") if v and v!="—")
    if t.get("evidence")=="sitemap_only":
        name += " (за адресою)"
        quality = ""
    url=t.get("url","")
    return dict(tracker=t.get("tracker","Toloka"),title=name or raw,year=year,added_on=t.get("added_on"),quality=quality,
                size_gb=t["size"]/1e9 if t.get("size") else None,imdb_rating=film.get("rating"),
                url=url if LINK.fullmatch(url) else "",_key=key)


def cells(r):
    size = r["size_gb"]
    weight = "" if not size else ("<0,01" if size<.01 else f"{size:.2f}".replace(".",","))
    score = f'{r["imdb_rating"]:.1f}'.replace(".",",") if r["imdb_rating"] else ""
    return [clean(v) or "—" for v in (r["tracker"],r["title"],r["year"],r["added_on"],r["quality"],weight,score,r["url"])]


def finish(data,pairs,notes=()):
    pairs = list(pairs)
    films = [film for _,film in pairs]
    rows = [row(topic,film) for topic,film in pairs]
    # Reuse an unambiguous IMDb ID across variants of the same film.
    known = {}
    for r,film in zip(rows,films):
        if film and r["_key"] and r["_key"][0]:
            known.setdefault(id(film),set()).add(r["_key"])
    for r,film in zip(rows,films):
        ids = known.get(id(film),set())
        if len(ids)==1:
            r["_key"] = next(iter(ids))
    keys = list(dict.fromkeys(r["_key"] for r in rows if r["_key"] and not r["imdb_rating"]))[:12]
    with ThreadPoolExecutor(max_workers=5) as pool:
        scores = dict(zip(keys,pool.map(lookup,keys)))
    for r in rows:
        key = r.pop("_key")
        r["imdb_rating"] = r["imdb_rating"] or scores.get(key)
    return render(data,rows,notes)


def navigation(data,items,kind):
    rows = [dict(tracker="Toloka",title=f"{kind} · {clean(t['title'])}",year="",added_on=None,quality="",
                 size_gb=None,imdb_rating=None,url=t["url"]) for t in items]
    return render(data,rows)


def render(data,rows,notes=()):
    lines = ["| "+" | ".join(HEADERS)+" |","|---|---|---:|---|---|---:|---:|---|"]
    for r in rows:
        values = [re.sub(r"([\\|*_\x60\[\]<>])",r"\\\1",v) for v in cells(r)]
        if r["url"]:
            values[-1] = f'[Відкрити]({r["url"]})'
        lines.append("| "+" | ".join(values)+" |")
    messages = list(dict.fromkeys(clean(n) for n in notes if n))
    if data.get("next_offset") is not None:
        messages.append(f'Продовження · offset={data["next_offset"]}')
    if data.get("catalog",{}).get("path"):
        messages.append("Каталог · "+clean(data["catalog"]["path"]))
    if not rows:
        messages.insert(0,"Немає результатів для показу.")
    if messages:
        lines.extend(["",*messages])
    return {**data,"rows":rows,"notes":messages,"summary":"\n".join(lines)}


def display(data):
    from rich.console import Console
    from rich.table import Table
    from rich.text import Text
    console = Console()
    if not console.is_terminal:
        print(data["summary"])
        return
    table = Table(header_style="bold cyan",show_lines=True,padding=(0,1) if console.width>=100 else 0)
    for i,label in enumerate(HEADERS):
        table.add_column(label,justify="right" if i in (2,5,6) else "left",ratio=3 if i in (1,4) else None)
    for r in data["rows"]:
        values = [Text(v,overflow="fold") for v in cells(r)]
        if r["url"] and console.is_terminal:
            values[-1] = Text("Відкрити",style="underline cyan link "+r["url"])
        table.add_row(*values)
    console.print(table)
    for message in data["notes"]:
        console.print(Text(message))
