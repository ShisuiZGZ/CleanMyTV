@echo off
rem Genera dist\TVCleaner.exe (un solo archivo, sin necesitar Python para ejecutarlo)
cd /d "%~dp0"
py -3 -m pip install --upgrade pyinstaller -r requirements.txt || goto :error
py -3 -m PyInstaller --noconsole --onefile --collect-data sv_ttk --name TVCleaner main.py || goto :error
echo.
echo Listo: dist\TVCleaner.exe
pause
exit /b 0
:error
echo Algo ha fallado. Revisa los mensajes de arriba.
pause
exit /b 1
