@echo off
rem Arranca TV Cleaner (sin ventana de consola)
cd /d "%~dp0"
where pyw >nul 2>nul && (start "" pyw main.py & exit /b)
where py >nul 2>nul && (py -3 main.py & exit /b)
where python >nul 2>nul && (python main.py & exit /b)
echo No encuentro Python. Instala Python 3 desde https://www.python.org/downloads/ (marca "Add python.exe to PATH").
pause
