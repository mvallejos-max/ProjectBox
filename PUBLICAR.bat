@echo off
chcp 65001 >nul
cd /d "%~dp0"
py -m pip install -q -r requisitos.txt
py publicar.py
if errorlevel 1 echo No se publico nada.
pause
