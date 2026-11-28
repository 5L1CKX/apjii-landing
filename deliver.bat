@echo off
setlocal
cd /d "%~dp0"
where py >nul 2>nul && (py -3 scripts\deliver.py & goto :end)
where python >nul 2>nul && (python scripts\deliver.py & goto :end)
echo Python 3.10+ is required.
exit /b 1
:end
endlocal
