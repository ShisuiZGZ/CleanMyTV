# TV Cleaner

Programa para Windows, con interfaz gráfica, que limpia tu Android TV (Sony Bravia) y gestiona su bloatware enviando comandos **ADB por la red**. No instala nada en la tele.

## Qué hace (v0.1)

- **Conexión:** conecta por IP, empareja con código (depuración inalámbrica), descarga ADB oficial de Google si no lo tienes y muestra modelo, RAM y almacenamiento.
- **Limpieza:** borra la caché de todas las apps (`pm trim-caches`), cierra procesos en segundo plano (`am kill-all`) y cierra siempre las apps que marques. Muestra el antes y el después.
- **Bloatware:** lista las apps, y desactiva/reactiva (`pm disable-user` / `pm enable`). Es **reversible**: el programa recuerda lo que ha desactivado y tiene el botón *Restaurar todo lo que desactivé*.
- **Registro:** todo queda en la pestaña Registro y en `tvcleaner.log`.

## Requisitos

1. **Python 3** de [python.org](https://www.python.org/downloads/) (incluye tkinter). Marca *Add python.exe to PATH*.
2. **ADB:** no hace falta instalarlo; el botón *Descargar ADB* lo baja en la carpeta del programa.
3. **En la tele:** Opciones de desarrollador activadas y depuración por red (o *Depuración inalámbrica*) activada. Tele y PC en la misma red.

## Uso

1. Doble clic en `run.bat` (o `python main.py`).
2. Pestaña **Conexión**: escribe la IP de la tele y pulsa *Conectar*. La primera vez, acepta el aviso en la tele y marca *Permitir siempre*.
3. Usa las pestañas **Limpieza** y **Bloatware**.

Para generar un `.exe` portable: `build.bat` (crea `dist\TVCleaner.exe`).

## Seguridad del gestor de bloatware

- Las apps críticas (Android, Google Play Services, el launcher, los componentes de MediaTek, etc.) están **protegidas** y el programa no las desactiva nunca.
- Las apps del sistema que no están catalogadas solo aparecen en **Modo avanzado** y piden una confirmación extra: desactivar una esencial podría dejar la tele sin imagen o sin arrancar bien.
- Todo nombre de paquete se valida antes de enviarlo a la tele.
- Si algo va mal: *Restaurar todo lo que desactivé*, o en la tele *Ajustes → Aplicaciones* para reactivar a mano.

## Estructura (para seguir mejorándolo)

```
main.py                 punto de entrada
tvcleaner/
  adb.py                ejecuta adb, conecta/empareja, descarga platform-tools
  parsers.py            interpreta meminfo, df, pm list (funciones puras)
  cleaner.py            lógica de limpieza y medición antes/después
  debloat.py            catálogo, protegidas, listar/desactivar/reactivar
  config.py             config.json (IP, opciones, apps desactivadas, historial)
  gui.py                interfaz tkinter
tests/test_core.py      pruebas con una tele simulada (python -m unittest discover -s tests)
```

Tus configuraciones viven en `config.json` (no se sube a Git). Puedes ampliar a mano:

- `extra_protected`: paquetes que el programa nunca debe tocar.
- `extra_safe`: paquetes que consideras seguros de quitar (aparecen sin el modo avanzado).

## Ideas para siguientes versiones

Limpieza programada, perfiles con nombre, desinstalar apps de usuario, instalar APKs, captura de pantalla, monitor de RAM en vivo, lanzar apps, exportar/importar la lista de apps desactivadas.

## Nota

Probado con una tele simulada y la interfaz en un entorno virtual. Los comandos de limpieza (`pm trim-caches`, `am kill-all`) dependen de la versión de Android de cada tele: si alguno falla, el programa lo indica en el resultado y en el Registro.
