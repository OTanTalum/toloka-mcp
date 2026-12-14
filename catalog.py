"""Public Wikidata metadata only. No access to Toloka sessions."""
import re
from urllib.parse import urlencode

import httpx

HEADERS = {"User-Agent": "TolokaMCP/0.2 (https://github.com/OTanTalum/toloka-mcp)"}


ARONOFSKY = re.compile(r"\b(?:ар[ао]нофс[ь]?к(?:і|и|ий|ій|ого)|aronofsky)\b", re.I)


def director_query(text):
    if ARONOFSKY.search(text):
        return "Q192762"
    match = re.search(r"(?:фільм(?:и|ів|ографія)|режисер(?:а|ом)?)\s+(?:по |від )?(.+)", text, re.I)
    return match[1].strip(" ?!.") if match else None


def lookup(name):
    name = name.strip()
    if ARONOFSKY.search(name) or name == "Q192762":
        return [{"id":"Q192762", "label":"Darren Aronofsky"}]
    if re.fullmatch(r"Q[1-9][0-9]{0,11}", name):
        return [{"id": name}]
    if not name:
        raise ValueError("Вкажіть ім’я та прізвище")
    lang = "uk" if re.search("[а-яіїєґ]", name.lower()) else "en"
    response = httpx.get("https://www.wikidata.org/w/api.php", headers=HEADERS, timeout=12,
                         params=dict(action="wbsearchentities", search=name,
                                     language=lang, format="json", limit=5))
    items = response.raise_for_status().json()["search"]
    return [{k: x.get(k) for k in ("id", "label", "description")} for x in items
            if re.fullmatch(r"Q[1-9][0-9]{0,11}", x["id"])]


def films(director, actor=False):
    candidates = lookup(director)
    if len(candidates) != 1:
        return {"candidates": candidates, "next": "Уточніть повне ім’я або передайте QID особи"}
    person = candidates[0]
    query = """SELECT ?film ?en ?uk ?article ?imdb (MIN(YEAR(?d)) AS ?year) WHERE {
      ?film wdt:P57 wd:PERSON; wdt:P31 wd:Q11424; wdt:P577 ?d.
      OPTIONAL {?film wdt:P345 ?imdb}
      OPTIONAL {?film rdfs:label ?uk FILTER(LANG(?uk)="uk")}
      OPTIONAL {?film rdfs:label ?en FILTER(LANG(?en)="en")}
      OPTIONAL { ?article schema:about ?film; schema:isPartOf ?wiki.
        VALUES ?wiki { <https://en.wikipedia.org/> <https://uk.wikipedia.org/> } }
    } GROUP BY ?film ?en ?uk ?article ?imdb ORDER BY ?year LIMIT 101""".replace("PERSON", person["id"])
    if actor:
        query = query.replace("wdt:P57 wd:", "wdt:P161 wd:")
    response = httpx.get("https://query.wikidata.org/sparql", headers=HEADERS,
                         params={"format":"json", "query":query}, timeout=25)
    rows = response.raise_for_status().json()["results"]["bindings"]
    result, missing, review, seen = [], [], [], set()
    for row in rows[:100]:
        data = {k: v["value"] for k,v in row.items()}
        ident = data["film"].split("/")[-1]
        if ident in seen:
            continue
        seen.add(ident)
        title = data.get("uk") or data.get("en")
        if not title:
            missing.append(ident)
            continue
        if not data.get("article"):
            review.append({"id":ident, "title":title, "year":data["year"]})
            continue
        term = " ".join(title.split())[:140]
        if len(term) < 4:
            term += " " + data["year"]
        result.append(dict(id=ident, imdb=data.get("imdb"), title=title, en=data.get("en"), year=data["year"], article=data["article"],
                           query=term, url="https://toloka.to/tracker.php?"+urlencode({"nm":term})))
    return {("actor" if actor else "director"):person, "films":result,
            "check_manually_no_uk_or_en_article":review, "missing_labels":missing,
            "truncated":len(rows)>100, "source":"Wikidata. Наявність на Толоці не перевірено."}
