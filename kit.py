"""Interactive setup is separate from the MCP process."""
import argparse
import json
from pathlib import Path
import shutil
import subprocess
import sys

from local_search import browse

ROOT = Path(__file__).resolve().parent


def config():
    uv = shutil.which("uv")
    if not uv:
        raise SystemExit("Встановіть uv і повторіть команду.")
    return {"command":uv, "args":["--directory",str(ROOT),"run","--frozen","server.py"]}


def main():
    parser = argparse.ArgumentParser(description="Toloka MCP Kit")
    parser.add_argument("action", choices=["setup","login","status","logout","config","codex"])
    action = parser.parse_args().action
    if action == "config":
        print(json.dumps({"mcpServers":{"toloka":config()}}, indent=2, ensure_ascii=False))
        return
    if action == "codex":
        cfg = config()
        subprocess.run(["codex","mcp","add","toloka","--",cfg["command"],*cfg["args"]],check=True)
        return
    if action == "setup":
        subprocess.run([sys.executable,"-m","playwright","install","chromium"],check=True)
    if action in ("login","setup","logout"):
        browse([], login=action!="logout", logout=action=="logout")
    # Reopen the profile to test persistence, without reading cookies.
    state = browse(["Кобзар"])[0]["status"]
    if state == "ok":
        print("Сесію підтверджено після перезапуску браузера.")
        if action == "logout":
            raise SystemExit("Сесія досі активна. Повторіть вихід.")
        if action == "setup":
            print("Для Codex CLI виконайте uv run kit.py codex. Для інших клієнтів — uv run kit.py config.")
    elif state == "login_required":
        print("Активної сесії немає.")
        if action != "logout":
            raise SystemExit("Виконайте uv run kit.py login та виберіть «Запам’ятати».")
    else:
        raise SystemExit(f"Не вдалося перевірити сесію ({state}).")


if __name__ == "__main__":
    main()
