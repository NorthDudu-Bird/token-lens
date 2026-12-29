@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "PYTHON=%~dp0.venv\Scripts\python.exe"
if defined TOKEN_LENS_PYTHON set "PYTHON=%TOKEN_LENS_PYTHON%"
chcp 65001 >nul
choice /C YN /N /M "Remove Token Lens and its local marketplace? [Y/N] "
if errorlevel 2 exit /b
if not errorlevel 1 exit /b
"%PYTHON%" -B -X utf8 manage.py remove
pause
