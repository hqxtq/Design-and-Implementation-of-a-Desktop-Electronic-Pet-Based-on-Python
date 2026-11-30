@echo off
rem ===========================================================
rem  DeskPet launcher  (ASCII only on purpose - see README)
rem  First run: creates .venv and installs PySide6
rem ===========================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title DeskPet

set "PYEXE=.venv\Scripts\python.exe"

if exist "%PYEXE%" goto have_env

rem ---- pick an interpreter: py launcher first, then python on PATH ----
set "BASE=py -3"
py -3 --version >nul 2>nul
if errorlevel 1 set "BASE=python"
%BASE% --version >nul 2>nul
if errorlevel 1 goto no_python

echo [*] First run: creating virtual environment .venv ...
%BASE% -m venv .venv
if errorlevel 1 goto venv_failed

echo [*] Installing PySide6 (about 250 MB, this takes a few minutes) ...
"%PYEXE%" -m pip install --upgrade pip -q
"%PYEXE%" -m pip install -r requirements.txt
if errorlevel 1 goto pip_failed

:have_env
if not exist "assets\pet.gif" (
    echo [*] Missing asset, generating placeholder pet.gif ...
    "%PYEXE%" build_assets.py
)

rem ---- launch with pythonw.exe so NO console window stays open ----
rem  python.exe keeps a console attached for the whole session;
rem  pythonw.exe has no console at all, so the cmd window can close at once.
set "PYWEXE=.venv\Scripts\pythonw.exe"
if not exist "%PYWEXE%" set "PYWEXE=%PYEXE%"

start "" "%PYWEXE%" main.py
exit /b 0

:no_python
echo.
echo [x] Python was not found.
echo     Install Python 3.9+ from https://www.python.org/downloads/
echo     IMPORTANT: tick "Add python.exe to PATH" during setup.
echo.
pause
exit /b 1

:venv_failed
echo.
echo [x] Failed to create the virtual environment.
echo     Try deleting the .venv folder and running this again.
echo.
pause
exit /b 1

:pip_failed
echo.
echo [x] Failed to install dependencies.
echo     If you are behind a firewall, try a mirror, e.g.:
echo         .venv\Scripts\python.exe -m pip install -r requirements.txt -i https://pypi.tuna.tsinghua.edu.cn/simple
echo.
pause
exit /b 1
