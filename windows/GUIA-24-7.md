# Tu canal 24/7: películas y comerciales

Esta guía explica, de principio a fin, cómo dejar Nebula programando solo un canal
con películas y comerciales, y cómo empezar a emitir. Está escrita para la versión de
Windows 10 y 11 de TVPLAYOUT-PROPY.

> ¿Buscas el **manual completo** (todos los menús, botones Take/CUE, OBS, panel CasparCG, anuncios, problemas)? Léelo en [MANUAL-DE-USUARIO.md](MANUAL-DE-USUARIO.md).

## 1. Qué hace cada pieza

| Pieza | Para qué sirve |
| --- | --- |
| **Nebula** (la web en <http://localhost:4455>) | Biblioteca de vídeos, parrilla y controles de emisión. |
| **Servicios de Nebula** | `watch` descubre los archivos nuevos, `meta` los analiza, `conv` hace las copias ligeras y `play` manda la emisión. Se ven en **System → Services**. |
| **CasparCG Server** | Es el que genera el vídeo y el audio de verdad. Nebula le envía las órdenes. **Va incluido y se arranca con Nebula.** |
| **OBS o vMix** | Reciben la señal de CasparCG (NDI o UDP) para verla o retransmitirla. |

Nebula abre y vigila CasparCG por ti. Si en su ventana «Motor de emisión (CasparCG)»
aparece en rojo, o en `logs\worker.log` ves `Unable to connect amcp`, mira
`logs\casparcg.log` (el motor) y `logs\nebula.log` (el lanzador).

## 2. Instalar y abrir por primera vez

1. Instala la última release (`Nebula-…-Setup.exe`) y elige una carpeta de datos con
   espacio. En esta guía damos por hecho que es `C:\Nebula` (el botón
   **Datos y registros** de la ventana de Nebula la abre).
2. Arranca Nebula y entra en <http://localhost:4455> con `admin` / `nebula`.
3. **Cambia la contraseña** en tu perfil. La de fábrica es pública: no dejes el
   acceso así, y menos aún si marcaste «Permitir el acceso desde otros equipos».

## 3. CasparCG ya va incluido

El instalador de Nebula trae **CasparCG Server 2.5.1**. No tienes que descargarlo,
instalarlo ni copiar archivos de configuración: la ventana de Nebula lo arranca al
abrirse, lo vigila y lo para al cerrarse. El servicio **play** también arranca solo.

- En la ventana de Nebula debe aparecer **Motor de emisión (CasparCG) · Funcionando**.
- Nebula escribe la configuración de CasparCG en
  `C:\Nebula\casparcg\casparcg.config` (dentro de la carpeta de datos), con las rutas
  correctas. La plantilla está en `windows\casparcg.config` del repositorio.
- Para la salida **NDI** (vMix, OBS con DistroAV) hace falta NDI Runtime:
  `winget install NDI.NDIRuntime`. Si no está, Nebula deja sólo la salida UDP.
- CasparCG necesita una tarjeta gráfica con OpenGL 4.5 y drivers actualizados.
- No abras otro `casparcg.exe` por tu cuenta: el puerto 5250 es del que arranca
  Nebula. Si otro programa lo ocupa, la ventana de Nebula lo avisará.

El canal está configurado a **25 fps**.

## 4. Añadir películas y comerciales

El botón **Carpeta de medios** de la ventana de Nebula abre
`C:\Nebula\storages\nebula_01\media.dir`. Dentro:

- `movies\` → películas.
- `commercials\` → comerciales / publicidad.

Copia ahí los archivos (MP4, MKV…). El servicio `watch` los descubre y `meta` los
analiza; cuando terminan, el vídeo queda **Online** y ya se puede programar. Si
acabas de copiar una película de varios GB, espera un poco antes de programarla.

Notas para bibliotecas grandes:

- Solo entran en la **Parrilla 24/7** los vídeos que ya están **Online**. Los que
  siguen analizándose no se usan.
- Un disco local es mucho más rápido y fiable que una carpeta de red. Si tus
  películas están en otra máquina, configura un almacenamiento `samba` como se
  explica en el [README](README.md#configurar). No pongas dentro de `media.dir`
  accesos directos simbólicos a recursos de red: si la red falla, el análisis se
  atasca.
- Puedes ver el estado de los servicios y sus mensajes en `C:\Nebula\logs`
  (`worker.log` es el más útil para `watch`, `meta` y `play`).
- El servicio `watch` recorre `commercials` antes que `movies`: así los anuncios
  locales aparecen aunque la biblioteca de películas esté en una carpeta de red
  lenta. Si acabas de copiar comerciales, espera a que `meta` los analice (estado
  **Online**) antes de generar la parrilla.

## 5. Crear la parrilla 24/7 en un clic

1. En la barra superior entra en **Scheduler** (Programación).
2. Pulsa el botón nuevo **Parrilla 24/7**.
3. En el diálogo elige:

   | Campo | Qué significa |
   | --- | --- |
   | **Empezar desde** | Día en el que empieza la parrilla. |
   | **Días a programar** | Cuántos días se cubren de una vez (1 a 31). |
   | **Qué programar** | **Películas** (se barajan) o **Series** (episodios en orden). |
   | **Películas / Episodios** | Carpeta de la que salen las películas o los episodios. |
   | **Comerciales** | Carpeta de comerciales (normalmente *Commercial*) o «Sin comerciales». |
   | **Comerciales por película** | Cuántos comerciales van detrás de cada película. |
   | **Corte comercial cada (min)** | Cada cuántos minutos parte la película para meter publicidad (0 = sin cortes). |
   | **Anuncios por corte** | Cuántos comerciales van en cada corte intermedio: **1 o 2**. |
   | **Barajar el orden** | Mezcla las películas. Si lo apagas, siguen el orden de la biblioteca. |
   | **Sustituir lo ya programado en ese rango** | Borra los eventos que hubiera en esas fechas antes de generar. |
   | **Mantener la parrilla siempre programada** | Piloto automático: ver más abajo. |

4. Pulsa **Generar parrilla** y espera. Verás un aviso del tipo
   «Parrilla creada: 14 bloques (… elementos)».

Si activas **Corte comercial cada (min)**, la película o el episodio se parte a intervalos y en cada corte se emiten los **Anuncios por corte** elegidos (**1 o 2**) y luego continúa la película. Al terminar se pone la tanda normal de **Comerciales por película**. El piloto automático también añade esos cortes a los bloques nuevos.

Cada bloque es **una película (con sus cortes) seguida de sus comerciales**, y el siguiente bloque empieza exactamente cuando acaba el anterior. La parrilla usa las películas y
comerciales **Online** de esas carpetas, rotándolos (si hay pocos, repite).

La hora de inicio es la del comienzo del día del canal, `06:00` de fábrica
(`day_start` en `settings\channels.py`). Si eliges una fecha en la que esa hora ya
pasó, la parrilla empieza en el minuto siguiente. Si ya hay eventos programados en
el rango recibirás un aviso: activa **Sustituir lo ya programado en ese rango** y
vuelve a intentarlo.

### El piloto automático

Con **Mantener la parrilla siempre programada** activado, Nebula guarda la receta en
`C:\Nebula\storages\nebula_01\.nx\autoschedule\1.json` y, mientras el servidor
falte menos de los «Días a programar» elegidos, añade bloques nuevos él solo. No
hace falta dejar la pestaña del navegador abierta: basta con la ventana de Nebula.

- Para **desactivarlo**, genera otra vez la parrilla con esa casilla apagada, o
  borra el archivo `.nx\autoschedule\1.json`.
- Si lo desactivas, cuando acabe lo programado el reproductor repetirá el último
  bloque hasta que vuelvas a programar.

### Programar series (con comerciales)

En el mismo diálogo, en **Qué programar** elige **Series**:

- Elige en **Episodios** una carpeta con episodios **Online**.
- Solo entran los que tengan relleno el campo **Serie** de sus metadatos. Si además
  tienen **Season** y **Episode**, se ordenan por serie, temporada y episodio (no se
  barajan).
- Elige la carpeta de **Comerciales** y «Comerciales por episodio»: cada bloque es
  **un episodio + sus comerciales**, igual que con las películas.
- Al acabar la lista de episodios empieza otra vez por el principio. **Mantener la
  parrilla siempre programada** funciona igual que con las películas.

Para asignar los datos de serie: abre cada episodio en la web y rellena en sus
metadatos **Serie** (el mismo valor para todos los de la serie), **Season** (temporada)
y **Episode** (episodio).

También existe el planificador clásico: en **Scheduler**, mantén **Ctrl** mientras
arrastras un episodio al calendario para abrir **Schedule series** y programar los
episodios por frecuencia. Ese crea un evento por episodio **sin comerciales**.

## 6. Arrancar la emisión

1. Con Nebula abierto, CasparCG y el servicio **play** arrancan solos (ventana:
   **Motor de emisión (CasparCG) · Funcionando**).
2. Entra en **Rundown** y activa los botones **Edit** y **Control**.
3. Elige el día de hoy. Localiza el bloque cuya hora ya empezó (o el siguiente).
4. Haz doble clic en su primer elemento para prepararlo (queda *cued*) y pulsa
   **Take**. Ese primer elemento sale al aire.
5. Ya está: la lista avanza sola. Tras la película salen sus comerciales, después el
   siguiente bloque, etc. En la zona de **Control** ves la hora, lo que está al aire
   y lo siguiente.

Puedes hacer *Take* unos minutos antes de la hora de inicio para que empiece ya, o
prepararlo y hacer *Take* justo a la hora.

Después de reiniciar el PC, abre Nebula otra vez: CasparCG y `play` arrancan solos.
Sólo hay que hacer *Take* sobre el bloque que toque; la emisión no se reanuda por
sí sola tras un reinicio.

## 7. Ver la señal en OBS o vMix

| Programa | Cómo recibirla |
| --- | --- |
| vMix | Add Input → NDI → `EQUIPO (Nebula)`. |
| OBS, por NDI | Con [DistroAV](https://github.com/DistroAV/DistroAV): fuente NDI → `EQUIPO (Nebula)`. |
| OBS, sin complementos | Fuente multimedia, desactiva «Archivo local» y pon `udp://127.0.0.1:9710`. |

La salida NDI sólo se activa si el runtime de NDI está instalado; sin él queda la
salida UDP. Prueba la señal antes de dejarla sola, y recuerda que NDI puede llegar
con audio ligeramente desfasado si el equipo va justo de CPU/GPU.

### Título al aire (EPG) en OBS

El instalador incluye `overlays\epg_poller.py`. Este ayudante lee cada segundo el
estado del servicio `play` y guarda el título actual en
`<carpeta de datos>\overlays\ahora.txt`.

Si al instalar marcaste **Iniciar Nebula al entrar en Windows**, el acceso directo
**Nebula EPG** lo arranca solo. Si no, ejecuta manualmente:
`"<carpeta de Nebula>\python\pythonw.exe" "<carpeta de Nebula>\overlays\epg_poller.py"`.

Para mostrarlo en OBS:

1. En la escena de la señal (p. ej. **NEBULA 24/7**), pulsa **+** en Fuentes y elige
   **Texto (GDI+)**. Ponle de nombre **EPG · AHORA**.
2. Marca **Leer de archivo** y elige `<carpeta de datos>\overlays\ahora.txt`.
3. Usa una fuente como Segoe UI negrita, tamaño 40, blanco con contorno negro, y
   mueve el texto a una esquina.
4. Listo: al cambiar lo que está al aire, el archivo cambia y OBS actualiza el texto
   solo. Muestra `AHORA · título`; cuando no hay nada al aire queda vacío o `AHORA · —`.

### Anuncio automático sobreimpreso en CasparCG

En **System → CasparCG**, bloque **Anuncio automático sobreimpreso**, puedes poner un anuncio pequeño en una esquina (capa 20) cada cierto tiempo. Elige la carpeta de comerciales, **Cada cuántos minutos**, marca **Activar anuncio automático** y pulsa **Guardar**. **Probar ahora** lo lanza al momento; **Quitar anuncio** lo saca. Solo actúa cuando hay algo al aire (si dejas esa opción marcada). No es un corte a pantalla completa: usa el corte comercial de la Parrilla para eso.

## 8. Si algo va mal

| Síntoma | Qué mirar |
| --- | --- |
| «No hay películas listas para emitir…» | Espera a que el análisis las ponga **Online**, o elige otra carpeta. Si antes estaban Online, comprueba que el almacenamiento de red siga conectado (una caída las marca Offline). **Los proxies no son necesarios** para crear la parrilla ni para emitir. Mira `logs\worker.log`. |
| «No hay comerciales listos…» | Mira que los archivos estén **Online** en la web; si los acabas de copiar, espera un poco y reintenta. Comprueba `logs\worker.log`. O pon 0 comerciales por película. |
| «Ya hay N eventos programados…» | Activa **Sustituir lo ya programado en ese rango** o cambia la fecha. |
| No sale imagen / no hay señal | Mira «Motor de emisión (CasparCG)» en la ventana de Nebula y `logs\casparcg.log`. Si en `logs\worker.log` dice `Unable to connect amcp`, el motor no escucha en el puerto 5250: puede faltar una tarjeta con OpenGL 4.5 o que otro `casparcg.exe` ocupe el puerto. |
| El canal se quedó repitiendo la última película | Se acabó la parrilla: vuelve a pulsar **Parrilla 24/7** (o activa el piloto automático). |
| Se queda sin programa después de días | ¿Existe `.nx\autoschedule\1.json`? ¿Nebula estuvo abierta? El piloto revisa la parrilla cada minuto. |
| Va lento al analizar miles de películas | Tener los medios en red es lento. Copia a un disco local o deja que termine. |

## 9. Seguridad, copias y actualización

- Nebula no tiene cifrado: la conexión web es HTTP. Si activas «Permitir el acceso
  desde otros equipos de la red», hazlo solo en una red de confianza y nunca abras
  el puerto 4455 a Internet.
- **Copia de seguridad:** cierra Nebula y copia la carpeta de datos entera. Así
  guardas también la parrilla, la base de datos y `.nx\autoschedule`.
- **Actualizar:** instala el Setup nuevo encima. No toca tus datos ni tu parrilla.
- Para conservar películas y comerciales no los borres desde Explorer mientras
  Nebula los usa.
- Manual completo de la instalación Windows: [README](README.md).
