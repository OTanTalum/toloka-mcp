"""Interactive setup is separate from the MCP process."""
import argparse
import os
import json
from pathlib import Path
import shutil
import subprocess
import sys

from toloka_mcp.trackers.local_search import browse
from toloka_mcp.trackers.auth_status import explain

ROOT = Path(__file__).resolve().parent


def uvx_config(uvx):
    """Register a durable launch command instead of a disposable uvx interpreter."""
    from importlib.metadata import distribution
    from urllib.parse import urlsplit
    from urllib.request import url2pathname
    import hashlib
    dist = distribution("toloka-mcp")
    direct = dist.read_text("direct_url.json")
    if not direct:
        return {"command":uvx,"args":[f"toloka-mcp@{dist.version}","serve"]}
    source = urlsplit(json.loads(direct)["url"])
    if source.scheme!="file" or source.netloc or not source.path.endswith(".whl"):
        raise SystemExit("Для реєстрації через uvx використайте локальний wheel або пакет PyPI.")
    wheel = Path(url2pathname(source.path))
    content = wheel.read_bytes()
    folder = Path.home()/".toloka-mcp"/"packages"/hashlib.sha256(content).hexdigest()
    folder.mkdir(mode=0o700,parents=True,exist_ok=True)
    target = folder/wheel.name
    if not target.exists() or target.read_bytes()!=content:
        target.write_bytes(content)
    return {"command":uvx,"args":["--from",target.as_uri(),"toloka-mcp","serve"]}


def config():
    if not (ROOT/"pyproject.toml").exists():
        uvx = shutil.which("uvx")
        if uvx and any(p.startswith("archive-v") for p in Path(sys.prefix).parts):
            return uvx_config(uvx)
        return {"command":sys.executable,"args":[str(ROOT/"server.py")]}
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("Встановіть uv і повторіть команду.")
    return {"command":uv, "args":["--directory",str(ROOT),"run","--frozen","server.py"]}


def find_codex():
    command = shutil.which("codex.exe" if os.name=="nt" else "codex")
    if command:
        return command
    if sys.platform == "darwin":
        raise SystemExit("Codex CLI не знайдено. Виконайте brew install --cask codex")
    for key in ("LOCALAPPDATA","ProgramFiles"):
        if not os.getenv(key):
            continue
        root=Path(os.environ[key])/("Microsoft/WinGet" if key=="LOCALAPPDATA" else "WinGet")
        for exe in root.glob("Packages/OpenAI.Codex_*/codex-*-pc-windows-msvc.exe"):
            if exe.is_file():
                return str(exe)
    raise SystemExit("Codex CLI не знайдено. Виконайте winget install --id OpenAI.Codex -e")


def check_both(login=False,manual=False):
    from toloka_mcp.trackers import utopia
    from toloka_mcp.trackers import utp_web
    failures = []
    for site in ("toloka","utp"):
        try:
            if site == "toloka":
                state = browse([],probe=True)[0]["status"]
                if login and state=="login_required":
                    before = browse([],login=True,terminal=not manual)
                    state = browse([],probe=True)[0]["status"]
                    if state=="login_required" and before=="signed_in":
                        state = "session_lost"
                if state!="ok":
                    raise SystemExit(explain(site,state))
                print(explain(site,state))
            elif utopia.MARKER.exists() and not utopia.web_mode():
                utopia.credential("status")
            else:
                state = utp_web.probe() if utopia.MARKER.exists() else "not_configured"
                if state=="ok":
                    print(explain(site,state))
                    continue
                if not login or state not in ("login_required","not_configured"):
                    raise SystemExit(explain(site,state))
                utp_web.credential("login",manual=manual)
        except SystemExit as exc:
            print(str(exc))
            failures.append(site)
    if failures:
        raise SystemExit(1)


def main():
    if sys.argv[1:2] == ["search"]:
        import logging
        logging.getLogger("httpx").setLevel(logging.WARNING)
        from toloka_mcp.presentation.results import display
        from server import search, search_movies, Movie
        cli = argparse.ArgumentParser(prog="kit.py search")
        cli.add_argument("query")
        cli.add_argument("--year",type=int)
        cli.add_argument("--tracker",choices=["auto","utp","toloka","mazepa"],default="auto")
        opts = cli.parse_args(sys.argv[2:])
        data = (search_movies([Movie(title=opts.query,year=opts.year)],tracker=opts.tracker)
                if opts.year else search(opts.query,tracker=opts.tracker))
        if "rows" not in data:
            cli.error("Уточніть назву або ім’я.")
        display(data)
        return
    parser = argparse.ArgumentParser(description="Toloka MCP Kit")
    parser.add_argument("action", choices=["doctor","search","setup","login","status","logout","config","codex","start"])
    parser.add_argument("site", nargs="?", choices=["toloka","utp","both"], default="toloka")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--terminal", action="store_true")
    mode.add_argument("--api", action="store_true")
    mode.add_argument("--browser", action="store_true")
    args = parser.parse_args()
    action = args.action
    if args.api and (args.site != "utp" or action != "login"):
        parser.error("--api доступний для login utp")
    if (args.terminal or args.browser) and action not in ("login","setup"):
        parser.error("--terminal та --browser доступні для login і setup")
    if action=="doctor" or args.site=="both":
        if action not in ("doctor","status","login"):
            parser.error("Для обох трекерів виберіть login або status")
        return check_both(action=="login",args.browser)
    if args.site == "utp":
        if action not in ("login","status","logout"):
            parser.error("UTP підтримує login, status, logout")
        from toloka_mcp.trackers import utopia
        if action != "login" and not utopia.MARKER.exists():
            raise SystemExit("UTP не підключено. Виконайте uv run kit.py login utp")
        if action != "login" and (args.api or args.browser):
            parser.error("--api та --browser доступні для login")
        if action == "login" and utopia.MARKER.exists() and args.api == utopia.web_mode():
            raise SystemExit("Для зміни способу входу спочатку виконайте uv run kit.py logout utp")
        if not args.api and (action == "login" or utopia.web_mode()):
            from toloka_mcp.trackers import utp_web
            utp_web.credential(action,manual=args.browser)
        else:
            utopia.credential(action)
        return
    if action == "config":
        print(json.dumps({"mcpServers":{"toloka":config()}}, indent=2, ensure_ascii=False))
        return
    if action == "start":
        raise SystemExit(subprocess.call([find_codex()]))
    if action == "codex":
        cfg = config()
        subprocess.run([find_codex(),"mcp","add","toloka","--",cfg["command"],*cfg["args"]],check=True)
        return
    if action == "setup":
        subprocess.run([sys.executable,"-m","playwright","install","chromium"],check=True)
    before = None
    if action in ("login","setup","logout"):
        terminal = action != "logout" and (args.terminal or (sys.platform == "win32" and not args.browser))
        before = browse([], login=action!="logout", logout=action=="logout", terminal=terminal)
    # Reopen the profile to test persistence, without reading cookies.
    state = browse([],probe=True)[0]["status"]
    if state == "ok":
        print("Сесію підтверджено після перезапуску браузера.")
        if action == "logout":
            raise SystemExit("Сесія досі активна. Повторіть вихід.")
        if action == "setup":
            print("Для Codex CLI виконайте uv run kit.py codex. Для інших клієнтів — uv run kit.py config.")
    elif state == "login_required":
        if action=="status":
            raise SystemExit(explain("toloka",state))
        if before == "signed_in":
            raise SystemExit("Вхід підтверджено, але після перезапуску Толока просить увійти знову. Перевірте «Запам’ятати».")
        print("Активної сесії немає.")
        if action != "logout":
            raise SystemExit("Перевірте логін і пароль. Для ручного входу виконайте uv run kit.py login toloka --browser.")
    else:
        raise SystemExit(explain("toloka",state))


if __name__ == "__main__":
    if sys.argv[1:2] == ["check-update"]:
        from toloka_mcp.updates import check
        print(check(force=True))
    else:
        if sys.argv[1:2] in (["search"],["start"],["setup"],["doctor"],["status"],["login"],["logout"]):
            from toloka_mcp.updates import check
            if notice := check():
                print(notice,file=sys.stderr)
        main()
