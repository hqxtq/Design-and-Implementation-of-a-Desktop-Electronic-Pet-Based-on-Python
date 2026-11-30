@echo off
rem ===========================================================
rem  DeskPet builder  (ASCII only on purpose - see README)
rem  Output: dist\DeskPet\DeskPet.exe
rem  --onedir is used instead of --onefile: faster start, fewer
rem  false positives from antivirus. Ship the whole folder.
rem ===========================================================
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title DeskPet build

set "PYEXE=.venv\Scripts\python.exe"
if not exist "%PYEXE%" (
    echo [x] Environment not found. Run run.bat once first.
    pause
    exit /b 1
)

echo [*] Installing PyInstaller ...
"%PYEXE%" -m pip install -q pyinstaller
if errorlevel 1 (
    echo [x] Failed to install PyInstaller.
    pause
    exit /b 1
)

if not exist "assets\pet.gif" "%PYEXE%" build_assets.py

echo [*] Building ...
"%PYEXE%" -m PyInstaller ^
    --noconfirm --clean ^
    --windowed ^
    --name DeskPet ^
    --icon "assets\icon.ico" ^
    --add-data "assets;assets" ^
    --collect-all PySide6 ^
    main.py
if errorlevel 1 (
    echo [x] Build failed.
    pause
    exit /b 1
)

echo.
echo [OK] Done: dist\DeskPet\DeskPet.exe
echo      Ship the WHOLE dist\DeskPet folder, not just the exe.
echo      For an installer, wrap that folder with Inno Setup.
echo.
pause
endlocal
