@echo off
setlocal
cd /d "%~dp0"
set "PATH=%PATH%;%LOCALAPPDATA%\Microsoft\WinGet\Links"
where uv.exe >nul 2>&1
if errorlevel 1 for /d %%G in ("%LOCALAPPDATA%\Microsoft\WinGet\Packages\astral-sh.uv_*") do if exist "%%G\uv.exe" set "PATH=%%G;%PATH%"
uv run --frozen python kit.py start
if errorlevel 1 pause
