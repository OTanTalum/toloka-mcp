import re


def norm(s):
    return " ".join(re.findall(r"[^\W_]+", (s or "").casefold()))


def matches(film, title):
    year = re.search(r"(?<=[(\[])(?:19|20)\d{2}(?=[)\]])", title) or re.search(r"\b(?:19|20)\d{2}\b", title)
    if not year or year[0] != str(film["year"]):
        return False
    aliases = {norm(film.get(k)) for k in ("title","en","query")} - {""}
    return any(norm(t) in aliases for t in title[:year.start()].split("/"))


def describe(topic):
    text = topic["title"].casefold()
    audio, _, subs = re.split(r"\b(subs?|субтитри)\b",text,maxsplit=1) if re.search(r"\b(?:subs?|субтитри)\b",text) else (text,"","")
    uk = r"(?<![a-zа-я])(?:\d+x)?(?:ukr|укр|українськ\w*)\b"
    voice = "Не вказано"
    if re.search(uk,audio):
        voice = "Дубляж UKR" if re.search(r"\b(?:ukr|укр|український)\s*[(\[]?(?:dub|дубляж)\b|\bдубляж\s+українською",audio) else "Аудіо UKR"
    elif re.search(uk,subs):
        voice = "Субтитри UKR"
    quality = next((q for q,rx in [("4K",r"\b(?:2160[pi]?|4k|uhd)\b"),("1080p",r"\b1080p?\b"),("720p",r"\b720p?\b"),("SD",r"\b(?:480p|576p|dvdrip)\b")] if re.search(rx,text)),"—")
    def tag(options):
        return next((label for label, pattern in options if re.search(
            r"\b(?:" + pattern + r")\b", text)), "")

    source = tag([("BDRemux",r"bd[ .-]?remux|blu[ -]?ray remux"), ("Remux","remux"),
                  ("BDRip",r"bd[ .-]?rip"), ("Blu-ray",r"blu[ -]?ray"),
                  ("WEB-DL",r"web[ .-]?dl"), ("WEBRip",r"web[ .-]?rip"),
                  ("HDTV","hdtv"), ("DVDRip","dvdrip"), ("CAM","camrip|hdcam|cam")])
    codec = tag([("HEVC",r"[hx][ .-]?265|hevc"), ("AVC",r"[hx][ .-]?264|avc"), ("AV1","av1")])
    hdr = tag([("Dolby Vision","dolby vision|dovi|dv"), ("HDR10+",r"hdr10(?=\+)"),
               ("HDR10","hdr10"), ("HDR","hdr"), ("SDR","sdr")])
    edition = tag([("Director’s Cut",r"director['’]?s cut|режисерська версія"),
                   ("Extended",r"extended|розширена версія"), ("IMAX","imax"),
                   ("Theatrical","theatrical|театральна версія")])
    return dict(topic,audio=voice,quality=quality,source=source,codec=codec,hdr=hdr,edition=edition)


def rank(t):
    return (["Не вказано","Субтитри UKR","Аудіо UKR","Дубляж UKR"].index(t["audio"]),
            ["—","SD","720p","1080p","4K"].index(t["quality"]),
            "remux" in t["title"].casefold())


def group(film,page):
    if page["status"] != "ok":
        return page
    hits = [describe(t) for t in page["topics"] if t.get("evidence") != "sitemap_only" and matches(film,t["title"])]
    hits.sort(key=rank,reverse=True)
    return {**page,"topics":hits,"qualities":list(dict.fromkeys(t["quality"] for t in hits)),"matches":len(hits),"best":hits[0] if hits else None}


def series_page(page,season):
    if page["status"]!="ok":
        return page
    result = {}
    for topic in page["topics"]:
        text=topic["title"].casefold()
        match=re.search(r"\b(?:s|season\s*|сезони?\s*[:№]?\s*)(\d{1,2})(?:\s*[-–]\s*s?(\d{1,2}))?(?=e\d|\b)",text)
        if not match:
            continue
        a,b=int(match[1]),int(match[2] or match[1])
        if season is not None and not a<=season<=b:
            continue
        key=str(a) if a==b else f"{a}–{b}"
        result.setdefault(key,[]).append(describe(topic))
    return {"status":"ok","first_page_only":True,"seasons":{k:sorted(v,key=rank,reverse=True)[:6] for k,v in result.items()}}


def variant_label(topic):
    return " · ".join(x for x in (
        topic.get("tracker"), topic["quality"], topic["source"], topic["codec"], topic["hdr"],
        topic["edition"], topic["audio"],
        f'{topic["size"]/2**30:.2f} GiB' if "size" in topic else "",
        f'сіди {topic["seeders"]}' if "seeders" in topic else "") if x)


def variant_lines(page):
    return [f'  - {variant_label(t)} · {t.get("url", "")}' for t in page["topics"]]
