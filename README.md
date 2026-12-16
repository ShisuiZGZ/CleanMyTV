# TV Cleaner

Programa para Windows, con interfaz gráfica, para limpiar tu Android TV (Sony Bravia), quitarle el bloatware y darle un aspecto propio. Controla la tele por **ADB a través de la red**; incluye además un **launcher propio** (TV Cleaner Home) que se instala en la tele.

## Qué hace

**Programa de PC**
- **Conexión:** conecta por IP, busca la tele en la red, empareja con código (depuración inalámbrica) y descarga ADB oficial de Google si no lo tienes.
- **Limpieza:** borra la caché de todas las apps, cierra procesos en segundo plano y cierra siempre las apps que marques. Muestra antes y después.
- **Bloatware:** desactiva y reactiva apps (reversible). Apps críticas protegidas; las del sistema sin catalogar solo en modo avanzado.
- **Extras:** mando en pantalla, DNS privado anti-anuncios, velocidad de animaciones y reinicio.
- **Mensajes:** envía un mensaje que sale en la pantalla de la tele, y una **página web local** para mandarlos desde el móvil (protegida con PIN).
- **Herramientas:** instalar APK y copias de seguridad / restauración de tu estado y ajustes.
- **Launcher:** instala y configura TV Cleaner Home (temas, color, filas, orden de apps, reloj, modo reposo).

**TV Cleaner Home (launcher de la tele)**
Pantalla de inicio propia, sin anuncios ni recomendaciones: 7 temas, color de acento, forma de las apps, filas que tú organizas, reloj y fecha, saludo, modo reposo con reloj grande y mensajes en pantalla. Se configura desde el PC.

## Requisitos

1. **Python 3** de [python.org](https://www.python.org/downloads/) (marca *Add python.exe to PATH*; incluye tkinter).
2. **En la tele:** Opciones de desarrollador y depuración por red (o *Depuración inalámbrica*) activadas. Tele y PC en la misma red.

## Uso

1. Doble clic en `run.bat` (o `python main.py`).
2. **Conexión:** *Descargar ADB* (solo la primera vez), IP de la tele y *Conectar* (o *Buscar tele en la red*). Acepta el aviso en la tele y marca *Permitir siempre*.
3. Usa el resto de pestañas.

Para un `.exe` portable: `build.bat` (crea `dist\TVCleaner.exe`).

## Compilar el launcher (GitHub Actions)

El launcher está en `launcher/` y lo compila GitHub automáticamente, sin instalar nada:

1. Sube el proyecto al repositorio (`git push`).
2. En GitHub: pestaña **Actions** → *Compilar launcher*. Se lanza solo al subir cambios en `launcher/` o a mano con *Run workflow*.
3. Cuando acabe (unos minutos), entra en la ejecución y descarga el artefacto **tvcleaner-home-apk** (un ZIP con `tvcleaner-home.apk`).
4. Guarda `tvcleaner-home.apk` junto a `main.py` (o elígelo cuando el programa lo pida).
5. En el programa: pestaña **Launcher** → *Instalar launcher…* → *Cargar apps de la tele* → diseña → *Enviar a la tele* → *Usar como inicio*.

Si el workflow falla, abre el paso que salió en rojo y copia el error: es lo que hace falta para corregirlo.

## Volver al launcher original

- En el programa: *Launcher → Volver al original*.
- Si la tele no responde bien: con la tele conectada por ADB, ejecuta `adb shell cmd role add-role-holder --user 0 android.app.role.HOME <paquete original>` (el programa guarda cuál era en `config.json`, clave `launcher_state`).
- O desde la tele: Ajustes → Aplicaciones → Aplicaciones predeterminadas.

El programa **nunca desactiva** el launcher original, y si la tele no acepta el nuevo como inicio, lo deja todo como estaba.

## Seguridad

- Bloatware: apps críticas (Android, Google Play Services, launcher, MediaTek…) protegidas; todo nombre de paquete se valida antes de enviarlo a la tele.
- Mensajes web: solo acepta peticiones JSON, exige PIN, limita la velocidad y bloquea tras 5 PIN erróneos. Quien tenga el enlace y el PIN puede mandar mensajes a tu tele; detén la página cuando no la uses.
- El launcher solo acepta configuración y mensajes de `adb shell`. Los mensajes viajan codificados en base64 (nada se interpreta como comando).
- La clave de firma del launcher (`launcher/signing/tvhome.jks`) es pública a propósito: sirve para poder instalar versiones nuevas encima de las anteriores y no da acceso a nada.
- Instala solo APK de fuentes de confianza.

## Estructura

```
main.py                       punto de entrada
tvcleaner/                    programa de PC (Python + tkinter)
  adb.py  parsers.py          ADB y lectura de salidas
  cleaner.py  debloat.py      limpieza y bloatware
  extras.py  apkinstall.py    extras de la tele e instalación de APK
  backup.py                   copias de seguridad
  discovery.py                buscar la tele en la red
  messenger.py  notify.py     página web de mensajes y envío a la tele
  launcher.py                 instalar y controlar el launcher
  launcher_config.py          contrato de configuración PC <-> tele
  config.py                   config.json
  gui.py  gui_tabs.py         interfaz
launcher/                     TV Cleaner Home (Kotlin + Jetpack Compose)
.github/workflows/            compilación automática del launcher
tests/                        pruebas (python -m unittest discover -s tests)
```

Tus ajustes viven en `config.json` y las copias en `copias/` (no se suben a Git). En `config.json` puedes ampliar a mano `extra_protected` (apps que nunca se tocan) y `extra_safe` (apps que consideras seguras de quitar).

## Estado de las pruebas

- Programa de PC: 49 pruebas automáticas con una tele simulada, más una prueba de la interfaz completa en un entorno virtual.
- **Pendiente de probar en tu Bravia real**: los comandos de limpieza, el cambio de pantalla de inicio y el launcher. El launcher aún no se ha compilado en un entorno real: si GitHub Actions da algún error de compilación, hay que corregirlo.

## Ideas siguientes

Tiempo (Open-Meteo), fondos de pantalla propios o fondo del día, carpetas de apps, bloqueo con PIN, limpieza programada, perfiles con nombre, lista de bloatware por modelo.
