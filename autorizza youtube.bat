@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
where py >nul 2>&1
if %ERRORLEVEL%==0 (
    py -3 autorizza.py
) else (
    python autorizza.py
)
pause
