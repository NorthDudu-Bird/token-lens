@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "PYTHON=%~dp0.venv\Scripts\python.exe"
if defined TOKEN_LENS_PYTHON set "PYTHON=%TOKEN_LENS_PYTHON%"
set "APP=%~dp0plugins\token-lens\app\lens.py"
set "CHOME=%USERPROFILE%\.codex"
if defined CODEX_HOME set "CHOME=%CODEX_HOME%"
if exist "%CHOME%\plugins\cache\token-lens-local\token-lens\1.0.0\app\lens.py" set "APP=%CHOME%\plugins\cache\token-lens-local\token-lens\1.0.0\app\lens.py"
"%PYTHON%" -B -X utf8 "%APP%" open --tab fingerprint
if errorlevel 1 pause
