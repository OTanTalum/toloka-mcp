"""Launch a local, interactive login without sharing MCP stdio."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import shlex
import shutil
import subprocess
import sys

from toloka_mcp.trackers.auth_status import explain

ROOT = Path(__file__).resolve().parent
SITES = ("toloka","utp")
MODES = ("terminal","browser")


def probe(site):
    if site == "toloka":
        from toloka_mcp.trackers.local_search import browse
        return browse([],probe=True)[0]["status"]
    from toloka_mcp.trackers import utopia
    if not utopia.MARKER.exists():
        return "not_configured"
    if utopia.web_mode():
        from toloka_mcp.trackers import utp_web
        return utp_web.probe()
    # Keep API credentials and keyring errors outside the MCP response.
    result = subprocess.run([sys.executable,str(ROOT/"kit.py"),"status","utp"],
                            stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,timeout=25)
    return "ok" if result.returncode==0 else "api_unavailable"


def launch(site,mode):
    args = [sys.executable,str(ROOT/"service_auth.py"),site,mode]
    if sys.platform == "win32":
        subprocess.Popen(args,cwd=ROOT,creationflags=subprocess.CREATE_NEW_CONSOLE,
                         close_fds=True)
    elif sys.platform == "darwin":
        script = """on run argv
            tell application "Terminal"
                activate
                do script (item 1 of argv)
            end tell
        end run"""
        subprocess.run(["/usr/bin/osascript","-e",script,shlex.join(args)],
                       stdin=subprocess.DEVNULL,stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL,check=True,timeout=15)
    else:
        terminal = shutil.which("x-terminal-emulator") or shutil.which("xterm")
        if not terminal:
            raise OSError("terminal unavailable")
        subprocess.Popen([terminal,"-e",*args],stdin=subprocess.DEVNULL,
                         stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)


def authenticate(site,action,mode):
    if site not in SITES or mode not in MODES or action not in ("status","login"):
        raise ValueError("Невідомий режим авторизації")
    if action=="status":
        try:
            with ThreadPoolExecutor(max_workers=1) as pool:
                state = pool.submit(probe,site).result()
        except Exception:
            state = "check_failed"
        return {"service":site,"status":state,"message":explain(site,state)}
    if site=="utp":
        from toloka_mcp.trackers import utopia
        if utopia.MARKER.exists() and not utopia.web_mode():
            return {"service":site,"status":"api_configured",
                    "message":"UTP використовує API. Перевірте доступ через status. Ключ залишено без змін."}
    try:
        launch(site,mode)
    except (OSError,subprocess.SubprocessError):
        return {"service":site,"status":"manual_start",
                "message":f"У папці проєкту виконайте uv run --frozen python kit.py login {site} --{mode}"}
    return {"service":site,"status":"pending",
            "message":"Завершіть вхід у локальному вікні. Після цього перевірте status. Не надсилайте секрети в чат."}


def interactive(site,mode):
    if site not in SITES or mode not in MODES:
        raise SystemExit(2)
    print(f"Toloka MCP · {site} · {mode}",flush=True)
    code = subprocess.call([sys.executable,str(ROOT/"kit.py"),"login",site,"--"+mode],cwd=ROOT)
    input("Натисніть Enter, щоб завершити. ")
    return code


if __name__ == "__main__":
    raise SystemExit(interactive(*sys.argv[1:]))
