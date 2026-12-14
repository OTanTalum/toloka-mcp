import base64
import json
import re
import webbrowser
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from tempfile import NamedTemporaryFile

import httpx


def rating(ident):
    try:
        response=httpx.get(f"https://v3-cinemeta.strem.io/meta/movie/{ident}.json",timeout=4)
        value=float(response.raise_for_status().json()["meta"]["imdbRating"])
        return value if 0<value<=10 else None
    except (httpx.HTTPError,ValueError,KeyError,TypeError):
        return None


def enrich(rows):
    valid=[r for r in rows if re.fullmatch(r"tt[0-9]{6,10}",r.get("imdb") or "")]
    with ThreadPoolExecutor(max_workers=5) as pool:
        for row,value in zip(valid,pool.map(rating,[r["imdb"] for r in valid])):
            row["rating"]=value


def poster(ident):
    if not re.fullmatch(r"tt[0-9]{6,10}",ident or ""):
        return None
    try:
        with httpx.stream("GET",f"https://images.metahub.space/poster/small/{ident}/img",timeout=5) as response:
            mime=response.headers.get("content-type","").split(";")[0]
            if response.status_code!=200 or mime not in ("image/jpeg","image/png","image/webp"):
                return None
            buf=bytearray()
            for chunk in response.iter_bytes():
                buf.extend(chunk)
                if len(buf)>1_000_000:
                    return None
            return f"data:{mime};base64,"+base64.b64encode(buf).decode()
    except httpx.HTTPError:
        return None


def export(name,rows,launch):
    directory=Path.home()/".toloka-mcp"/"catalogs"
    directory.mkdir(parents=True,exist_ok=True,mode=0o700)
    template=Path(__file__).with_name("gallery.html").read_text(encoding="utf-8")
    with ThreadPoolExecutor(max_workers=5) as pool:
        images=pool.map(poster,[r.get("imdb") for r in rows])
        rows=[dict(r,poster=img) for r,img in zip(rows,images)]
    data=json.dumps({"name":name,"films":rows},ensure_ascii=False).replace("<","\\u003c")
    with NamedTemporaryFile(mode="w",encoding="utf-8",dir=directory,prefix="toloka-",suffix=".html",delete=False) as f:
        f.write(template.replace("/*DATA*/",data))
    path=Path(f.name)
    opened=False
    if launch:
        try:
            opened=webbrowser.open(path.as_uri())
        except (webbrowser.Error,OSError):
            pass
    return {"path":str(path),"opened":opened}
