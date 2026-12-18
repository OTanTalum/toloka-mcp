"""Console entry point. Keep interactive prompts separate from MCP stdio."""
from importlib.metadata import version
from pathlib import Path
import shutil
import subprocess
import sys

from .updates import check
import questionary
from questionary import Choice
from rich.console import Console
from rich.panel import Panel

APP = Path(__file__).resolve().parent / "app"
if not (APP / "kit.py").is_file():
    APP = APP.parent.parent  # editable checkout
console = Console()
SERVICES = {"toloka":"Толока","utp":"Утопія"}
VERSION = version("toloka-mcp")


def run(*args, script="kit.py", quiet=False):
    return subprocess.call([sys.executable, str(APP/script), *args],
                           stdout=subprocess.DEVNULL if quiet else None,
                           stderr=subprocess.DEVNULL if quiet else None)


def select(prompt, items):
    return questionary.select(prompt, choices=[Choice(label,value=key) for key,label in items.items()],
                              instruction="↑ ↓  Enter").ask()


def skills():
    for service in SERVICES:
        name = "auth-"+service
        src = APP/".agents"/"skills"/name/"SKILL.md"
        dest = Path.home()/".agents"/"skills"/name
        marker = dest/".toloka-mcp"
        if dest.exists() and (dest.is_symlink() or not marker.is_file()):
            console.print(f"Пропущено наявний скіл {name}")
            continue
        dest.mkdir(parents=True, exist_ok=True)
        target = dest/"SKILL.md"
        if target.is_symlink() or marker.is_symlink():
            continue
        if target.exists() and marker.read_bytes() != target.read_bytes():
            console.print(f"Збережено локальні зміни {name}")
            continue
        shutil.copyfile(src,target)
        shutil.copyfile(src,marker)
        console.print(f"✓ {name}")


def login(site):
    return run("login",site,"--terminal")


def register():
    if run("codex")==0:
        return True
    command = None
    if sys.platform=="win32" and shutil.which("winget"):
        command = ["winget","install","--id","OpenAI.Codex","-e"]
    if sys.platform=="darwin" and shutil.which("brew"):
        command = ["brew","install","--cask","codex"]
    if command and not shutil.which("codex") and questionary.confirm(
            "Встановити Codex CLI через "+command[0]+"?",default=False).ask():
        return subprocess.call(command)==0 and run("codex")==0
    return False


def setup():
    console.print(Panel(f"Toloka MCP  {VERSION}  ·  Налаштування",border_style="cyan"))
    choices = questionary.checkbox("Що підключити? Mazepa доступна без входу.",
        choices=[Choice("Толока",value="toloka",checked=True),Choice("Утопія",value="utp"),
                 Choice("Codex CLI · додати або оновити toloka",value="codex",checked=True),
                 Choice("Скіли авторизації для Codex",value="skills",checked=True)],
        instruction="↑ ↓  Пробіл — вибір, Enter — далі").ask()
    if choices is None:
        return 1
    if run(script="smoke.py",quiet=True):
        console.print("[red]Перевірка MCP не пройшла.[/red]")
        return 1
    console.print("✓ MCP · 11 інструментів")
    failed = []
    selected = [s for s in SERVICES if s in choices]
    if selected and subprocess.call([sys.executable,"-m","playwright","install","chromium"]):
        failed.append("Chromium")
    else:
        for site in selected:
            if run("status",site,quiet=True)==0:
                console.print(f"✓ {SERVICES[site]} · сесія активна")
            elif login(site)!=0:
                failed.append(SERVICES[site])
    if "skills" in choices:
        skills()
    if "codex" in choices:
        if not register():
            failed.append("Codex CLI")
        else:
            console.print("✓ Codex · перезапустіть клієнт і перевірте /mcp")
    if failed:
        console.print("Не завершено · "+", ".join(failed))
        return 1
    console.print("Готово. Для меню введіть toloka")
    return 0


def menu():
    console.print(Panel(f"Toloka MCP  {VERSION}  ·  Толока   Утопія   Mazepa",border_style="cyan"))
    while True:
        action = select("Виберіть дію",{"search":"Пошук","login":"Увійти",
            "doctor":"Перевірити сесії","check-update":"Перевірити оновлення","setup":"Налаштування","start":"Запустити Codex",
            "logout":"Вийти з трекера","exit":"Завершити"})
        if action in (None,"exit"):
            return 0
        if action=="check-update":
            console.print(check(force=True),markup=False)
        elif action=="setup":
            setup()
        elif action=="search":
            query=questionary.text("Назва фільму або серіалу").ask()
            if query and query.strip():
                tracker=select("Джерело",{"auto":"Усі підключені",**SERVICES,"mazepa":"Mazepa"})
                if tracker:
                    run("search","--tracker",tracker,"--",query.strip())
        elif action in ("login","logout"):
            site=select("Сервіс",SERVICES)
            if site and action=="login":
                mode=select("Вхід",{"terminal":"У терміналі","browser":"У браузері · CAPTCHA або 2FA"})
                if mode:
                    run("login",site,"--"+mode)
            elif site and questionary.confirm("Завершити сесію "+SERVICES[site]+"?",default=False).ask():
                run("logout",site)
        else:
            run(action)


def main():
    args = sys.argv[1:]
    if args == ["check-update"]:
        print(check(force=True))
        return 0
    if args in (["--version"],["-V"]):
        print(VERSION)
        return 0
    if args in (["--help"],["-h"]):
        print("toloka [setup | search НАЗВА [--year РІК] | login [toloka|utp|both] | status [toloka|utp] | doctor | check-update | logout СЕРВІС | codex | config | start | serve]")
        return 0
    if args==["serve"]:
        return run(script="server.py")
    if args in ([],["setup"],["login"],["logout"]):
        if notice := check():
            console.print(notice,style="yellow",markup=False)
        if not sys.stdin.isatty():
            console.print("Для меню відкрийте інтерактивний термінал.")
            return 1
        if not args:
            return menu()
        if args==["setup"]:
            return setup()
        site=select("Сервіс",SERVICES)
        if not site:
            return 1
        if args==["logout"] and not questionary.confirm("Завершити сесію?",default=False).ask():
            return 1
        return login(site) if args==["login"] else run("logout",site)
    if args == ["status"]:
        return run("doctor")
    if len(args)==2 and args[0]=="login" and args[1] in (*SERVICES,"both"):
        return login(args[1])
    return run(*args)
