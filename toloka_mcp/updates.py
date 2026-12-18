"""Read public release metadata only. Never download or run an update."""
from importlib.metadata import PackageNotFoundError, version
import json
import os
from pathlib import Path
import re
from tempfile import NamedTemporaryFile
from threading import Thread
from time import time
import tomllib

import httpx

API = "https://api.github.com/repos/OTanTalum/toloka-mcp/releases/latest"
RELEASES = "https://github.com/OTanTalum/toloka-mcp/releases/latest"
CACHE = Path.home()/".toloka-mcp"/"release-check.json"
TTL = 900


def installed():
    source = Path(__file__).resolve().parent.parent/"pyproject.toml"
    if source.is_file():
        return tomllib.loads(source.read_text(encoding="utf8"))["project"]["version"]
    return version("toloka-mcp")


def stable(tag):
    if isinstance(tag,str) and re.fullmatch(r"v?[0-9]{1,6}\.[0-9]{1,6}\.[0-9]{1,6}",tag):
        return tag.removeprefix("v")
    return None


def fetch():
    response = httpx.get(API,timeout=2,follow_redirects=False)
    if response.status_code == 404:
        return ""
    response.raise_for_status()
    data = response.json()
    if not isinstance(data,dict) or data.get("draft") or data.get("prerelease"):
        return None
    return stable(data.get("tag_name"))


def cached():
    try:
        data = json.loads(CACHE.read_text(encoding="utf8"))
        if 0 <= time()-data["checked"] < TTL:
            tag = data["release"]
            return tag if tag=="" else stable(tag)
    except (OSError,KeyError,ValueError,TypeError):
        pass
    return None


def save(tag):
    tmp = None
    try:
        CACHE.parent.mkdir(mode=0o700,parents=True,exist_ok=True)
        with NamedTemporaryFile("w",dir=CACHE.parent,delete=False) as f:
            tmp = Path(f.name)
            json.dump({"checked":time(),"release":tag},f)
        tmp.replace(CACHE)
    except OSError:
        if tmp:
            try:
                tmp.unlink(missing_ok=True)
            except OSError:
                pass


def enabled():
    return os.getenv("TOLOKA_CHECK_UPDATES","1") != "0"


def check(force=False):
    if not force and not enabled():
        return ""
    unavailable = "Не вдалося перевірити версію. Спробуйте пізніше." if force else ""
    try:
        current = stable(installed())
        if not current:
            return unavailable
        latest = None if force else cached()
        if latest is None:
            latest = fetch()
            if latest is None:
                return unavailable
            save(latest)
        if not latest:
            return f"Toloka MCP {current} · стабільних релізів на GitHub ще немає." if force else ""
        if tuple(map(int,latest.split("."))) > tuple(map(int,current.split("."))):
            return f"Доступне оновлення Toloka MCP {current} → {latest} · {RELEASES}"
        return f"Toloka MCP {current} · новіших стабільних релізів немає." if force else ""
    except (httpx.HTTPError, OSError, ValueError, KeyError, PackageNotFoundError):
        return unavailable


class StartupNotice:
    def __init__(self):
        self.message = ""

    def start(self):
        if enabled():
            Thread(target=self._load,daemon=True).start()

    def _load(self):
        self.message = check()

    def take(self):
        msg = self.message
        self.message = ""
        return msg
