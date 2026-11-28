@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (py -3 scripts\bootstrap.py & goto :end)
where python >nul 2>nul && (python scripts\bootstrap.py & goto :end)
echo Python 3.10+ is required. Install it from https://www.python.org/downloads/
exit /b 1
:end
endlocal
