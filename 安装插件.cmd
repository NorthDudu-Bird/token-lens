@echo off
setlocal
cd /d "%~dp0"
set "PYTHON=python.exe"
if exist "%~dp0.venv\Scripts\python.exe" set "PYTHON=%~dp0.venv\Scripts\python.exe"
if defined TOKEN_LENS_PYTHON set "PYTHON=%TOKEN_LENS_PYTHON%"
chcp 65001 >nul
"%PYTHON%" -B -X utf8 manage.py install
pause
