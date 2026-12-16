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
- **Inicio:** fondo de fotos, tiempo junto al reloj, fila de usadas recientemente y dock de cristal con las apps que elijas.
- **Arte:** tus fotos + arte de dominio público (Art Institute of Chicago) para el fondo y el salvapantallas. Se envían a la tele por ADB.
- **Películas:** catálogo de TMDB (clave gratis) según vuestras plataformas, para la «Noche de cine» de la tele.

**TV Cleaner Home (launcher de la tele)**
Pantalla de inicio propia, sin anuncios ni recomendaciones:
- **Ahora suena (Spotify y otros):** tarjeta en el inicio con carátula y controles, y una píldora de cristal arriba al centro que aparece sobre cualquier app al cambiar de canción (o fija mientras suena). Se configura en Inicio → Música y necesita dar el permiso una vez.
- **Inicio estilo galería:** fondo de fotos que rota, reloj gigante translúcido, tiempo y fecha, tarjeta de cristal con el último mensaje y un único dock de cristal (degradado suave al enfocar): tus favoritas, Noche de cine, Todas las apps y Ajustes.
- **Todas las apps:** las filas de siempre (7 temas, color de acento, forma de las apps, orden a tu gusto).
- **Mensajes:** tarjeta de cristal que entra por la derecha encima de cualquier app, con el nombre de quien escribe y una barra de cuenta atrás.
- **Reposo / salvapantallas:** fotos de arte con fundido y zoom lento, hora y título de la obra.
- **Noche de cine:** para elegir película entre dos. *Preguntas por turnos* (cada uno responde en secreto), *deslizar tipo Tinder* (coinciden = ganan) e *historial* (lo visto o descartado no vuelve a salir). Funciona con una lista básica de ~150 películas y, con tu clave gratuita de TMDB, con catálogo y pósters de tus plataformas.

Todo se configura desde el PC.

## Requisitos

1. **Python 3** de [python.org](https://www.python.org/downloads/) (marca *Add python.exe to PATH*; incluye tkinter).
2. **En la tele:** Opciones de desarrollador y depuración por red (o *Depuración inalámbrica*) activadas. Tele y PC en la misma red.

## Uso

1. Doble clic en `run.bat` (o `python main.py`).
2. **Conexión:** *Descargar ADB* (solo la primera vez), IP de la tele y *Conectar* (o *Buscar tele en la red*). Acepta el aviso en la tele y marca *Permitir siempre*.
3. Usa el resto de pestañas.

Para un `.exe` portable: `build.bat` (crea `dist\TVCleaner.exe`).

## Aspecto moderno del programa

`run.bat` instala solo la primera vez dos complementos (`sv-ttk` para el tema oscuro y `Pillow` para miniaturas de fotos). Si no hay internet, el programa funciona igual con el aspecto clásico. A mano: `pip install -r requirements.txt`.

## Película, arte y tiempo: de dónde salen los datos

- **Películas:** [TMDB](https://www.themoviedb.org). Necesitas una cuenta gratuita y una *clave de API* (Ajustes → API); se pega en la pestaña Películas y se guarda solo en tu PC. *Este producto usa la API de TMDB pero no está respaldado ni certificado por TMDB.*
- **Arte:** obras de dominio público del [Art Institute of Chicago](https://www.artic.edu/open-access). Tus propias fotos van en la carpeta `arte/` (jpg, png, webp).
- **Tiempo:** [Open-Meteo](https://open-meteo.com) (sin clave). La tele consulta el tiempo cada 30 minutos y el PC solo busca tu ciudad una vez.
- La descarga de fotos y pósters se hace **desde el PC** y se copia a la tele con ADB; la tele solo necesita internet para el tiempo.
- La fila «Usadas recientemente» usa el permiso de *uso de apps*, que el programa concede por ADB al instalar el launcher.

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
  art.py  movies.py           fotos de arte, catálogo de películas (TMDB) y envío a la tele
  weather.py  netutil.py      buscar ciudad (Open-Meteo) y descargas con límites
  theme.py                    tema oscuro y barra lateral
  launcher.py                 instalar y controlar el launcher
  launcher_config.py          contrato de configuración PC <-> tele
  config.py                   config.json
  gui.py  gui_tabs.py         interfaz
  gui_media.py                pestañas Inicio, Arte y Películas
launcher/                     TV Cleaner Home (Kotlin + Jetpack Compose)
.github/workflows/            compilación automática del launcher
tests/                        pruebas (python -m unittest discover -s tests)
```

Tus ajustes viven en `config.json` y las copias en `copias/` (no se suben a Git). En `config.json` puedes ampliar a mano `extra_protected` (apps que nunca se tocan) y `extra_safe` (apps que consideras seguras de quitar).

## Estado de las pruebas

- Programa de PC: pruebas automáticas con una tele simulada y red simulada (TMDB, Art Institute y Open-Meteo no se llaman en las pruebas), más una prueba de la interfaz completa en un entorno virtual.
- **Pendiente de probar en tu Bravia real**: el nuevo inicio, la «Noche de cine», los mensajes de cristal y el salvapantallas. El código Kotlin nuevo se compila por primera vez en GitHub Actions: si falla, copia el error y se corrige.
- Algunas Sony ignoran el salvapantallas de terceros; por eso el inicio de TV Cleaner también pasa las fotos solo cuando la tele lleva un rato sin usarse.

## Ideas siguientes

Carpetas de apps, widgets de calendario, bloqueo con PIN, limpieza programada, perfiles con nombre, lista de bloatware por modelo.
