@echo off
chcp 65001 >nul
cd /d "%~dp0"
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
echo.>> log.txt
echo ===== %DATE% %TIME% =====>> log.txt
where py >nul 2>&1
if %ERRORLEVEL%==0 (
    py -3 automatico.py >> log.txt 2>&1
) else (
    python automatico.py >> log.txt 2>&1
)
