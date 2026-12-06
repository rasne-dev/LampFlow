@echo off
setlocal enabledelayedexpansion

cd /d "%~dp0"

set "DRY_RUN=0"
set "BUMP=0"
set "TARGET_VER="

:parse_args
if "%~1"=="" goto args_done
if /I "%~1"=="--dry-run" set "DRY_RUN=1"
if /I "%~1"=="--bump" set "BUMP=1"
if /I "%~1"=="--version" (
    set "TARGET_VER=%~2"
    shift
)
shift
goto parse_args

:args_done
for /f "usebackq delims=" %%v in (`python scripts\version_util.py get`) do set "CUR_VER=%%v"
if "%CUR_VER%"=="" (
    echo [ERROR] Could not read __version__ from lampflow\__init__.py
    exit /b 1
)

if "%TARGET_VER%"=="" (
    if "%BUMP%"=="1" (
        for /f "usebackq delims=" %%v in (`python scripts\version_util.py next`) do set "TARGET_VER=%%v"
    ) else (
        set "TARGET_VER=%CUR_VER%"
    )
)

echo ========================================
echo  LampFlow Release Build
echo  Current Version : %CUR_VER%
echo  Target Version  : %TARGET_VER%
echo  Dry Run         : %DRY_RUN%
echo ========================================

if "%DRY_RUN%"=="1" (
    echo [DRY-RUN] Checking Python syntax...
    python -m compileall -q .
    if errorlevel 1 exit /b 1
    echo [DRY-RUN] Checking PyInstaller availability...
    python -m PyInstaller --version
    if errorlevel 1 (
        echo [ERROR] PyInstaller is not installed. Run: pip install pyinstaller
        exit /b 1
    )
    echo [DRY-RUN] Would sync version to %TARGET_VER%, ensure assets\lampflow.ico, and build dist\LampFlow.exe
    exit /b 0
)

if not "%TARGET_VER%"=="%CUR_VER%" (
    echo [1/4] Syncing version to %TARGET_VER%...
    python scripts\version_util.py set %TARGET_VER%
    if errorlevel 1 exit /b 1
)

echo [2/4] Verifying syntax and icon...
python -m compileall -q .
if errorlevel 1 exit /b 1

if not exist "assets\lampflow.ico" (
    python scripts\make_icon.py
    if errorlevel 1 exit /b 1
)

echo [3/4] Building standalone dist\LampFlow.exe...
if exist "dist\LampFlow.exe" del /f /q "dist\LampFlow.exe"
python -m PyInstaller --noconfirm --clean --onefile --windowed --name LampFlow --icon "assets\lampflow.ico" main.py
if errorlevel 1 (
    echo [ERROR] PyInstaller build failed.
    exit /b 1
)

echo [4/4] Verifying artifact...
if not exist "dist\LampFlow.exe" (
    echo [ERROR] dist\LampFlow.exe was not produced.
    exit /b 1
)

for %%A in ("dist\LampFlow.exe") do echo [OK] Built %%~fA (%%~zA bytes)
exit /b 0
