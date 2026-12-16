@echo off
rem Genera dist\TVCleaner.exe (un solo archivo, sin necesitar Python para ejecutarlo)
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller || goto :error
py -3 -m PyInstaller --noconsole --onefile --name TVCleaner main.py || goto :error
echo.
echo Listo: dist\TVCleaner.exe
pause
exit /b 0
:error
echo Algo ha fallado. Revisa los mensajes de arriba.
pause
exit /b 1
