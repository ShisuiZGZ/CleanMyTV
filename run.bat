@echo off
rem Arranca TV Cleaner. Si algo falla, la ventana se queda abierta con el mensaje.
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py -3
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY goto nopython
%PY% -c "import tkinter" >nul 2>nul || goto notk
rem Aspecto moderno (opcional): si no hay internet o falla, el programa sigue funcionando con el aspecto clasico.
%PY% -c "import sv_ttk, PIL" >nul 2>nul || (
  echo Instalando complementos de aspecto ^(solo la primera vez^)...
  %PY% -m pip install --disable-pip-version-check -q -r requirements.txt
)
%PY% main.py
if errorlevel 1 (
  echo.
  echo TV Cleaner se ha cerrado con un error. Copia el mensaje de arriba.
  pause
)
exit /b
:nopython
echo No encuentro Python. Instala Python 3 desde https://www.python.org/downloads/
echo y marca la casilla "Add python.exe to PATH" durante la instalacion.
pause
exit /b 1
:notk
echo Tu Python no incluye tkinter (la libreria de ventanas).
echo Reinstala Python desde https://www.python.org/downloads/ con la opcion "tcl/tk and IDLE" activada.
pause
exit /b 1
