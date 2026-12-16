@echo off
cd /d "%~dp0"

echo Starting YouTube Viewer in app mode...
echo (Server runs in the background; close the app window to stop it.)
where pythonw >nul 2>nul
if not errorlevel 1 goto appmode
where python >nul 2>nul
if not errorlevel 1 goto appmode
where py >nul 2>nul
if not errorlevel 1 goto usepy
echo Python 3 is required. Install it from python.org, then run this again.
pause
exit /b 1

:usepy
set "PYW=py -3"
goto runapp

:appmode
set "PYW=pythonw"
:runapp
start "" %PYW% app-launcher.pyw
exit /b 0
