@echo off
rem HOAForecaster test catalogue - double-click to see every test described.
rem
rem Rebuilds the catalogue page from tests\catalogue and the tests as they are now (a few
rem seconds), then opens it in your browser. The page is build\test-catalogue\index.html;
rem it is made fresh each time, so it never shows an old list.
rem
rem It runs without updating the Python packages (--no-sync), so it works while the app is
rem running; the very first time, with no .venv yet, it installs them as "uv run" does. The
rem screens' packages it never installs - the page also lists the screens' tests, so run
rem "npm ci" in the web folder once first.

setlocal
cd /d "%~dp0"
title HOAForecaster test catalogue

where uv >nul 2>nul
if errorlevel 1 (
    echo The test catalogue needs uv, which is not installed or not on the PATH.
    echo Install it from https://docs.astral.sh/uv/ and double-click this file again.
    echo.
    pause
    exit /b 1
)

if not exist "web\node_modules\" (
    echo The test catalogue also lists the screens' tests, which need the screens' packages.
    echo Run "npm ci" in the web folder once, then double-click this file again.
    echo.
    pause
    exit /b 1
)

echo Building the test catalogue...
if exist ".venv\" (
    uv run --no-sync python tools\catalogue.py
) else (
    uv run python tools\catalogue.py
)
set code=%errorlevel%
if not "%code%"=="0" (
    echo.
    echo The catalogue could not be built - the message above says why.
    echo If a package is missing, stop the app and run "uv sync", then try again.
    echo.
    pause
    exit /b 1
)

start "" "%~dp0build\test-catalogue\index.html"
rem leave the summary line on screen for a moment
timeout /t 3 >nul 2>nul
endlocal
