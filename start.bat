@echo off
chcp 65001 >nul
title DS GameZone - by iceroot404
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
    echo.
    echo  Python is not installed.
    echo  Download it: https://www.python.org/downloads/
    echo  IMPORTANT: tick "Add python.exe to PATH" during installation.
    echo.
    pause
    exit /b 1
)

echo Installing / updating dependencies...
python -m pip install -q --disable-pip-version-check -r requirements.txt

rem Window (GUI) version. No tkinter -> falls back to the console wizard.
python -c "import tkinter" >nul 2>nul
if errorlevel 1 (
    python bot.py
    pause
    exit /b
)
where pythonw >nul 2>nul
if errorlevel 1 (
    python gui.py
) else (
    start "" pythonw gui.py
)
