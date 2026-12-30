@echo off
cd /d "%~dp0"
py -m pip install -q -r requisitos.txt
py construir.py
if errorlevel 1 (echo No se pudo crear el programa) else (echo Listo: el programa esta en la carpeta salida)
pause
