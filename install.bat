@echo off
setlocal
cd /d "%~dp0"
set "PYTHONUTF8=1"
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WinGet\Links"
where uv.exe >nul 2>&1
if errorlevel 1 (
  choice /M "Install uv with WinGet"
  if errorlevel 2 goto fail
  winget install --id astral-sh.uv -e
  if errorlevel 1 goto fail
)
where uv.exe >nul 2>&1
if errorlevel 1 for /d %%G in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_*") do if exist "%%G\uv.exe" set "PATH=%%G;%PATH%"
uv run --frozen python -m playwright install chromium
if errorlevel 1 goto fail
uv run --frozen python kit.py status
if errorlevel 1 (
  uv run --frozen python kit.py login toloka --terminal
  if errorlevel 1 goto fail
)
choice /C YN /M "Connect UTP.to in the console"
if errorlevel 2 goto register
uv run --frozen python kit.py status utp
if not errorlevel 1 goto register
uv run --frozen python kit.py login utp --terminal
if errorlevel 1 echo UTP setup incomplete. Try uv run kit.py login utp --browser for manual verification.
:register
choice /M "Register or update toloka in Codex CLI"
if errorlevel 2 goto other
uv run --frozen python kit.py codex
if not errorlevel 1 goto done
choice /M "Install Codex CLI with WinGet and retry"
if errorlevel 2 goto fail
winget install --id OpenAI.Codex -e
uv run --frozen python kit.py codex
if errorlevel 1 goto fail
:done
echo Ready. Restart Codex or open start.bat.
pause
exit /b 0
:other
uv run --frozen python kit.py config
if errorlevel 1 goto fail
pause
exit /b 0
:fail
echo Setup incomplete. Check the messages above.
pause
exit /b 1
