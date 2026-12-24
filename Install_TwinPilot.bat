@echo off
chcp 65001 >nul
title TwinPilot v2 Installer

echo ==========================================
echo      TwinPilot v2 Auto-Installer
echo ==========================================
echo.

where python >nul 2>nul
if %errorlevel% neq 0 (
    echo [ERROR] Python 3.10+ not found. Please install from https://www.python.org/downloads/
    pause
    exit /b 1
)

echo [1/4] Installing dependencies (PyQt6 + WebEngine + Voice)...
python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller
if %errorlevel% neq 0 (
    echo [WARN] Retrying without PyAudio...
    python -m pip install PyQt6 PyQt6-WebEngine mss Pillow pyautogui pyperclip keyboard requests SpeechRecognition pyinstaller
)

echo.
echo [2/4] Building TwinPilot.exe with HTML UI and custom icon...
python -m PyInstaller --noconsole --onefile --name TwinPilot --icon "assets\twinpilot.ico" --hidden-import=PIL.WebPImagePlugin --add-data "assets;assets" --add-data "ui;ui" --add-data "core;core" main.py
if %errorlevel% neq 0 (
    echo [ERROR] Build failed!
    pause
    exit /b 1
)

echo.
echo [3/4] Installing to LocalAppData...
set "INSTALL_DIR=%LOCALAPPDATA%\TwinPilot"
if not exist "%INSTALL_DIR%" mkdir "%INSTALL_DIR%"
copy /Y "dist\TwinPilot.exe" "%INSTALL_DIR%\TwinPilot.exe" >nul
copy /Y "assets\twinpilot.ico" "%INSTALL_DIR%\twinpilot.ico" >nul

echo.
echo [4/4] Creating Desktop shortcut...
powershell -NoProfile -Command "$ws = New-Object -ComObject WScript.Shell; $sc = $ws.CreateShortcut([Environment]::GetFolderPath('Desktop') + '\TwinPilot.lnk'); $sc.TargetPath = '%INSTALL_DIR%\TwinPilot.exe'; $sc.WorkingDirectory = '%INSTALL_DIR%'; $sc.IconLocation = '%INSTALL_DIR%\twinpilot.ico'; $sc.Description = 'TwinPilot v2 AI Assistant'; $sc.Save()"

echo.
echo ==========================================
echo  Done! TwinPilot shortcut is on your Desktop!
echo ==========================================
pause
