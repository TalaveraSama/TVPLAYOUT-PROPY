# Manual de usuario — Nebula TV Playout 24/7 (Windows)

**Versión:** 6.2.0-windows.14 · **Web:** <http://localhost:4455> · **Datos por defecto:** <code>C:\Nebula</code>

Este manual es la guía completa para operar un canal 24/7 con Nebula, CasparCG, OBS/vMix y anuncios. Si solo quieres poner una película ahora mismo, ve directamente a la sección 2.

## Contenido

1. Mapa del sistema
2. **Dar PLAY a una película: paso a paso**
3. Arrancar Nebula y entrar
4. Los menús de Nebula
5. Añadir vídeos y prepararlos (Assets)
6. Programar: Scheduler y Parrilla 24/7
7. Editar la parrilla a mano
8. Entender y usar el Rundown
9. Botones de emisión: Take, Freeze, Retake, Abort...
10. Ver y oír la emisión en OBS o vMix
11. Título al aire (EPG) en OBS
12. Panel CasparCG (SYSTEM → CASPARCG)
13. Anuncios y cortes comerciales
14. Rutina diaria del operador y lista rápida
15. Problemas frecuentes y qué hacer
16. Rutas, puertos, copias, seguridad y actualización
17. Glosario
18. Chuleta imprimible

---

## 1. Mapa del sistema

| Pieza | Para qué sirve |
| --- | --- |
| **Ventana de Nebula** (launcher) | Arranca y vigila todo. Debe seguir abierta, aunque esté minimizada. Si la cierras, se detiene la emisión. |
| **Nebula web** (http://localhost:4455) | Biblioteca, parrilla, Rundown y controles. Es donde trabaja el operador. |
| **watch / meta / conv** | Servicios internos: watch descubre archivos nuevos, meta los analiza y conv prepara las copias ligeras (proxies). |
| **play** | Servicio que manda la emisión: sabe qué está al aire y lo que sigue. |
| **CasparCG Server 2.5.1** | El motor que genera el vídeo y el audio reales. Va incluido en el instalador y arranca con Nebula. |
| **OBS / vMix** | Reciben la señal de CasparCG (UDP o NDI) para verla o retransmitirla. |
| **EPG poller** | Escribe el título al aire en <code>overlays\ahora.txt</code> para que OBS lo muestre. |

Recorrido de una película:

~~~text
media.dir → watch → meta (Online) → Scheduler → Rundown → play → CasparCG → UDP/NDI → OBS/vMix
~~~

Comprobación rápida de que todo está en marcha:

- En la ventana de Nebula: **Motor de emisión (CasparCG) · Funcionando**.
- En **SYSTEM → SERVICES**: broker, watch, meta, conv y play en **Running**.
- En **SYSTEM → CASPARCG**: estado **Funcionando** y la sección **En aire** con contenido.

---

## 2. Dar PLAY a una película: paso a paso

### Pregunta: «¿Cómo hago para darle Play y empezar la película?»

> **No existe un botón llamado «Play».** En este playout se usan dos botones, en este orden:
>
> **CUE** = preparar la película (cargarla sin emitirla). **TAKE** = sacar al aire lo que está preparado.

### Los pasos exactos

1. Comprueba que la ventana de Nebula está abierta y dice **Motor de emisión (CasparCG) · Funcionando**.
2. En la web entra en **RUNDOWN** (barra de arriba).
3. En la esquina superior derecha pulsa **Control**. Si no ves los botones Take/Freeze/…, es que Control está apagado. También puedes encender **Edit**; Control es el importante para emitir.
4. Elige la fecha de hoy con las flechas de fecha (o el calendario). Ojo: el «día de canal» empieza a las **06:00**; la fecha del día en curso es la que corresponde a la parrilla.
5. Busca el bloque cuya hora **ya empezó** (o el siguiente que quieras lanzar). El primer elemento del bloque es la película.
6. Haz **doble clic en la fila de la película** (en el título de la película, no en la cabecera del bloque). Eso envía la orden **CUE**.
7. Espera a que arriba, en la zona de Control, aparezca **NXT: el título de la película**. En ese momento está *cued* (preparada). Si la película está en una carpeta de red puede tardar **minutos**; no vuelvas a hacer clic repetidamente.
8. Pulsa **Take**. Ahora **CUR: título de la película** y la barra de progreso empiezan a avanzar: la película ya está al aire.
9. No hay que hacer nada más. Al acabar la película se emiten sus comerciales y después el siguiente bloque; el Rundown avanza solo.

### Resumen de una línea

**RUNDOWN → Control → hoy → doble clic en la película → esperar a NXT → Take.**

### Cosas que conviene saber

- También puedes preparar la siguiente con los botones **Cue next** / **Cue prev** (mueven el elemento preparado) y luego pulsar **Take**.
- **Take sin CUE**: si no hay nada preparado, mira arriba: debe aparecer un NXT. Haz doble clic en una fila y espera.
- **Después de reiniciar el PC**: CasparCG y play arrancan solos, pero **la emisión no se reanuda sola**. Hay que repetir estos pasos (doble clic + Take).
- **Para lanzar una película ahora fuera de horario**: haz doble clic en un elemento de una película Online (o en el primer elemento del bloque que toque) y pulsa Take. Se emitirá ese elemento y la lista seguirá desde ahí.
- Si el primer elemento está en una carpeta de red que no responde, el cue puede fallar con *404 LOADBG FAILED / File not found*. Mira la sección 15: normalmente el archivo está marcado Offline o la carpeta de red está caída.
- La fila al aire se marca en la lista (ONAIR) y el título también aparece en **En aire** del panel CasparCG y en el EPG de OBS.

---

## 3. Arrancar Nebula y entrar

1. Abre la **ventana de Nebula** (acceso directo del escritorio o instalador). La primera vez tarda más porque prepara la base de datos y los servicios.
2. Entra en <http://localhost:4455> desde el navegador de este PC.
3. Usuario inicial: **admin**; contraseña inicial: **nebula**. **Cámbiala en tu perfil** en cuanto entres.
4. Deja la ventana de Nebula abierta (puede estar minimizada). Cerrarla detiene todo.
5. Si ves un aviso de red o «Motor de emisión» en rojo, mira la sección 15.

El acceso desde otros equipos de la red es opcional: se activa con **Permitir el acceso desde otros equipos de la red** en la ventana de Nebula. La conexión es HTTP sin cifrar: úsalo solo en una red de confianza y nunca lo publiques en Internet.

---

## 4. Los menús de Nebula

| Menú | Qué hay |
| --- | --- |
| **ASSETS** | Biblioteca de vídeos: búsqueda, estado Online/Offline, metadatos, vista previa, subida. |
| **SCHEDULER** | Calendario de programación, botón **Parrilla 24/7** y programación manual. |
| **RUNDOWN** | La lista del día y los controles de emisión (**Edit**, **Control**). Es donde se da CUE y TAKE. |
| **JOBS** | Trabajos en curso y terminados: análisis de medios, proxies, miniaturas, etc. |
| **SYSTEM** | **Services** (estado de los servicios), **Storages**, **Users** y **CasparCG** (panel del motor). |

Arriba a la derecha hay un selector de fecha con flechas para cambiar de día (útil en Scheduler y en Rundown). El «día de canal» empieza a las **06:00** de fábrica; por eso a las 02:00 todavía puede ser el día de programación anterior.

---

## 5. Añadir vídeos y prepararlos (Assets)

### Copiar archivos

El botón **Carpeta de medios** de la ventana de Nebula abre:

<code>C:\Nebula\storages\nebula_01\media.dir</code>

Dentro hay carpetas por tipo: <code>movies</code>, <code>episodes</code>, <code>commercials</code>, <code>stories</code>, <code>songs</code>, <code>fill</code>, <code>trailers</code>, <code>jingles</code>, <code>graphics</code>.

1. Copia tus vídeos (MP4, MKV…) en la carpeta que corresponda. Las películas van en **movies**; los anuncios en **commercials**; los episodios en **episodes**.
2. El servicio **watch** los descubre y **meta** los analiza. Espera a que su estado sea **Online** en ASSETS.
3. En **ASSETS** puedes abrir un vídeo, editar sus metadatos y ver su ficha. También puedes subir archivos con **Upload media**.

### Estados y vista previa

- **Online**: ya está analizado y se puede programar/emitir.
- **Offline**: no se puede usar (archivo movido, borrado o almacenamiento sin conexión).
- La **vista previa** del navegador usa una copia ligera que prepara **conv** (proxy). Si en el editor dice **No proxy available**, espera a que termine la conversión; mira **JOBS**. El vídeo original puede tardar mucho en prepararse.
- Las miniaturas también se generan en segundo plano; si faltan, puede ser que la generación esté en cola.

### Proxies y CPU: no son obligatorios para emitir

El **proxy** es solo una copia ligera (H.264, 640×360) que prepara **conv** para el **Preview dentro de Nebula** (ASSETS → abrir un vídeo → Preview). **No se usa para la Parrilla 24/7, ni para Cue/Take, ni para la señal de OBS**: la emisión usa el archivo original y la salida de OBS viene por UDP de CasparCG.

Generar proxies de miles de vídeos puede saturar el CPU. En esta versión **conv no se arranca automáticamente**. Para pausarlo: **SYSTEM → SERVICES**, fila **conv** → apaga **Auto start** y pulsa **Stop** (si queda en *Stopping*, pulsa **Kill**). Para generar un Preview puntual, pulsa **Start** en esa fila y vuelve a pararlo al terminar. Si en **JOBS** hay una cola grande de proxies, no hace falta esperarla para programar ni para emitir.

En este equipo, cuando se activa conv, el proxy está configurado con **h264_nvenc** (GPU NVIDIA RTX 2060) en <code>C:\Nebula\settings\actions\proxy.xml</code>.

### Series

Para programar episodios por serie, abre cada episodio y rellena en sus metadatos:

- **Serie**: el mismo nombre para todos los episodios de la serie.
- **Season**: número de temporada.
- **Episode**: número de episodio.

La parrilla de Series solo usa episodios Online que tengan relleno el campo **Serie**; con temporada y episodio los ordena correlativamente.

### Recomendaciones

- Un disco local es más rápido y fiable que una carpeta de red. Si la red se cae, los archivos pasan a Offline y falla la carga.
- No borres ni muevas archivos mientras Nebula los está emitiendo o analizando.
- Si acabas de copiar muchos archivos, espera antes de generar la parrilla; solo entran los que ya están **Online**.
- No ejecutes otro CasparCG a mano: el puerto 5250 es del que arranca Nebula.

---

## 6. Programar: Scheduler y Parrilla 24/7

### Crear la parrilla automática

1. Entra en **SCHEDULER** (barra superior).
2. Pulsa el botón **Parrilla 24/7**.
3. Rellena el diálogo:

| Campo | Qué significa |
| --- | --- |
| **Empezar desde** | Día en el que empieza la parrilla. |
| **Días a programar** | Cuántos días se cubren de una vez (1 a 31). |
| **Qué programar** | **Películas** (se barajan) o **Series** (episodios en orden). |
| **Películas / Episodios** | Carpeta de la que salen las películas o los episodios. |
| **Comerciales** | Carpeta de comerciales (normalmente *Commercial*) o «Sin comerciales». |
| **Comerciales por película** | Cuántos comerciales van en la tanda al final de cada película/episodio. |
| **Corte comercial cada (min)** | Cada cuántos minutos parte la película para meter publicidad (0 = sin cortes intermedios). |
| **Anuncios por corte** | Cuántos comerciales van en cada corte intermedio: **1 o 2**. |
| **Barajar el orden** | Mezcla las películas. Si lo apagas, siguen el orden de la biblioteca. |
| **Sustituir lo ya programado en ese rango** | Borra los eventos que hubiera en esas fechas antes de generar. |
| **Mantener la parrilla siempre programada** | Piloto automático: añade bloques antes de que se acabe la parrilla. |

4. Pulsa **Generar parrilla** y espera el aviso «Parrilla creada: N bloques (… elementos)».

La parrilla usa solo películas y comerciales **Online** de las carpetas elegidas, rotándolos (si hay pocos, se repiten). El inicio del día es a las 06:00 de fábrica. Si eliges una fecha cuya hora de inicio ya pasó, empieza en el minuto siguiente.

### El piloto automático

Con **Mantener la parrilla siempre programada** activado, Nebula guarda la receta en:

<code>C:\Nebula\storages\nebula_01\.nx\autoschedule\1.json</code>

Mientras falte menos de los «Días a programar» elegidos, va añadiendo bloques nuevos él solo. No hace falta dejar la pestaña del navegador abierta: basta con que la ventana de Nebula esté abierta. Para desactivarlo, genera otra vez la parrilla con la casilla apagada o borra el archivo de la receta. Si está apagado y se termina lo programado, el reproductor repetirá el último bloque.

### Programar Series

En el mismo diálogo, en **Qué programar**, elige **Series**:

- Elige en **Episodios** una carpeta con episodios Online que tengan el campo **Serie** relleno.
- Con **Season** y **Episode** se ordenan por serie, temporada y episodio (no se barajan).
- Cada bloque es un episodio + sus comerciales. Al acabar la lista empieza otra vez por el principio.

### Programación manual (clásica)

En **SCHEDULER** también puedes arrastrar películas o episodios al calendario. Mantén **Ctrl** mientras arrastras un episodio si quieres abrir la opción **Schedule series** y programar episodios por frecuencia; así se crea un evento por episodio **sin comerciales**.

---

## 7. Editar la parrilla a mano

- En **SCHEDULER** puedes cambiar o quitar eventos con la interface del calendario y del panel de programación del día.
- Si la parrilla está desordenada o le faltan bloques, vuelve a generar con **Parrilla 24/7**. Si ya hay eventos en esas fechas, activa **Sustituir lo ya programado en ese rango**.
- Un evento lleva uno o varios **items** en orden. Al cortar una película para publicidad, la película se divide en varios items con marcas <code>mark_in</code> / <code>mark_out</code> y los anuncios se intercalan entre ellos.
- **Importante**: los cortes comerciales intermedios se crean al **generar** la parrilla. Un evento creado antes de activar el campo no se parte solo: vuelve a generar (con «Sustituir lo ya programado…» si corresponde).

---

## 8. Entender y usar el Rundown

**RUNDOWN** muestra la lista del día elegido. Cada fila es un elemento (película, anuncio, episodio…) y los eventos aparecen agrupados en bloques.

- **Edit** (arriba derecha): permite editar la lista: añadir, quitar o mover elementos.
- **Control** (arriba derecha): muestra el estado al aire y los botones de emisión.
- **Plugins**: complementos de playout (si los hay).
- La cabecera de Control muestra: **CLK** (reloj), **CUR: título actual**, **NXT: título preparado**, **POS** (tiempo transcurrido), **DUR** (duración), y la barra de progreso.

Cuando un elemento está al aire su fila se marca **ONAIR**; el que está preparado se ve como *cued*. La lista continúa automáticamente: al acabar un elemento pasa al siguiente, respetando los anuncios y los cortes.

---

## 9. Botones de emisión: Take, Freeze, Retake, Abort...

| Botón | Qué hace |
| --- | --- |
| **Take** | Saca al aire el elemento preparado (NXT). Es el equivalente a «Play». |
| **Freeze** | Congela/pausa la imagen que está al aire. |
| **Retake** | Vuelve a lanzar el elemento actual desde el principio (retoma la emisión). |
| **Abort** | Aborta la emisión del elemento actual. |
| **Cue prev** | Prepara el elemento anterior al actual. |
| **Cue next** | Prepara el siguiente elemento. |
| **Loop** | No está implementado; no lo uses. |

La preparación (CUE) también se hace con **doble clic** en la fila del elemento.

### Empieza mal o no sale imagen

1. ¿Está **Control** activado?
2. ¿Hay un **NXT** visible? Si no, doble clic en la fila de la película y espera.
3. ¿La fila está **Online**? Si está Offline, el archivo no está accesible.
4. ¿La ventana de Nebula sigue abierta y **CasparCG** está **Funcionando**? Si no, abre Nebula.
5. Mira los mensajes en **SYSTEM → SERVICES** y los logs de la sección 16.

---

## 10. Ver y oír la emisión en OBS o vMix

La señal sale de CasparCG por **UDP** (activado por defecto) y, si está instalado NDI Runtime, también por **NDI**.

| Programa | Cómo recibirla |
| --- | --- |
| **vMix** | Add Input → NDI → el equipo (Nebula). |
| **OBS, por NDI** | Con DistroAV: fuente **NDI Source** → el equipo (Nebula). |
| **OBS, por UDP** | Fuente **Multimedia** (Media Source); desactiva «Archivo local»; en la URL/campo de red pon <code>udp://127.0.0.1:9710</code>. |

### Si la Vista previa de OBS está negra

Este es el problema más frecuente cuando el Programa sí se ve:

1. Mira si en la parte de arriba de OBS aparecen **Vista previa** y **Programa** a la vez. Eso significa que OBS está en **Modo Estudio**.
2. En Modo Estudio, la escena seleccionada en la lista de la izquierda es la que se muestra en **Vista previa**. Si está seleccionada una escena vacía (por ejemplo **Escena 2**), la vista previa se ve negra aunque **Programa** esté emitiendo la señal correcta.
3. Pulsa **Modo Estudio** (en la zona de controles, abajo a la derecha) para desactivarlo y volver a una sola vista. O selecciona la escena **NEBULA 24/7** en la lista de Escenas.
4. La escena correcta es **NEBULA 24/7**, con la fuente multimedia **NEBULA 24/7 (UDP)** y la fuente de texto del EPG.

Comprueba también que la fuente UDP esté activa (el ojo abierto junto al nombre), que la ventana de Nebula siga abierta y que la barra de mezclador de audio verde se mueva.

---

## 11. Título al aire (EPG) en OBS

El instalador incluye <code>overlays\epg_poller.py</code>. Lee cada segundo el título actual del servicio play y lo escribe en:

<code>C:\Nebula\overlays\ahora.txt</code>

El texto tiene la forma **AHORA · Título de la película**. Si no hay nada al aire queda vacío o **AHORA · —**.

- El **acceso directo Nebula EPG** inicia el poller al entrar en Windows si marcaste el inicio automático al instalar. Si no está, ejecútalo con:
  <code>"C:\Program Files\Nebula\python\pythonw.exe" "C:\Program Files\Nebula\overlays\epg_poller.py"</code>
- En OBS, la fuente de texto se llama **EPG · AHORA / PRÓXIMO** (tipo **Texto (GDI+)**) y tiene marcado **Leer de archivo** apuntando a <code>C:/Nebula/overlays/ahora.txt</code>.
- Para crearla de cero: **+** en Fuentes → **Texto (GDI+)** → marca **Leer de archivo** → elige el archivo → pon Segoe UI, negrita, blanco con contorno negro → colócalo en una esquina.
- Si cambia el título al aire, el archivo cambia y OBS actualiza el texto solo; no hace falta tocar OBS.

---

## 12. Panel CasparCG (SYSTEM → CASPARCG)

Entra por **SYSTEM → CASPARCG** en la barra superior. No escribas la URL con mayúsculas: la ruta correcta es <code>/system/casparcg</code> en minúsculas. Si ves «Select a view from the navigation», estás en una ruta incorrecta; usa el menú o la URL en minúsculas.

El panel tiene estos bloques:

- **Motor de emisión CasparCG**: estado (Funcionando), versión, NDI Runtime, y **En aire** con las capas activas (L10 es la señal principal; L20 es la capa de anuncios sobreimpresos). Botones **Actualizar**, **Reiniciar motor**, etc.
- **Control en vivo (Mezclador AMCP)**: para la capa que elijas (por defecto la 10, la señal principal): volumen, opacidad, brillo, contraste, saturación, posición y escala (FILL). Incluye **Restablecer mezclador** y **Limpiar capa**. Los cambios se aplican al instante; no son para cambiar la parrilla.
- **Vídeo y salida NDI**: modo de vídeo (1080p2500 a 25 fps), NDI.
- **Anuncio automático sobreimpreso**: se explica en la sección 13.
- **Vista previa en pantalla y control**: opciones de la ventana local de vista previa de CasparCG.
- **Salida UDP / FFmpeg**: códec, bitrate, GOP, códec de audio, mezcla estéreo real, URL de destino (<code>udp://127.0.0.1:9710?pkt_size=1316</code>) y override de FFmpeg.
- **Rutas y casparcg.config**: botón **Ver XML**, rutas de los ejecutables y configuración.

Normas de seguridad: no cambies **Modo de vídeo** sin necesidad (el canal trabaja a 25 fps); no pulses **Reiniciar motor** ni **Limpiar capa** si hay algo al aire salvo que quieras cortar la señal; y pulsa **Guardar** solo después de revisar los cambios.

---

## 13. Anuncios y cortes comerciales

Hay dos mecanismos distintos. Puedes usar los dos.

### A. Cortes a pantalla completa con la Parrilla 24/7

Se configuran en el diálogo **Parrilla 24/7**:

- **Corte comercial cada (min)**: por ejemplo 30 te parte la película cada 30 minutos.
- **Anuncios por corte**: **1 o 2** anuncios en cada corte intermedio.
- **Comerciales por película**: la tanda normal al final de la película o episodio.
- Con el piloto automático, los bloques nuevos también llevan los cortes.

Así queda: película → corte (1–2 anuncios) → continúa la película → … → película → comerciales finales → siguiente bloque. Se hace con <code>mark_in</code>/<code>mark_out</code> de la película. Para que se aplique a la parrilla existente hay que volver a generarla.

### B. Anuncio automático sobreimpreso (en la señal, sin cortar la película)

En **SYSTEM → CASPARCG**, bloque **Anuncio automático sobreimpreso**. Muestra un anuncio pequeño en una esquina (capa 20, posición inferior derecha) encima de la señal, a intervalos, sin detener la película.

1. **Carpeta de anuncios**: elige **Commercial**.
2. **Cada cuántos minutos**: el intervalo. Ahora mismo está en **15 minutos**.
3. Marca **Activar anuncio automático**.
4. Deja marcado **Solo cuando hay emisión al aire** (solo salta si hay algo emitiéndose).
5. Pulsa **Guardar**. El estado se guarda y aparece el tiempo que falta para el próximo.
6. **Probar ahora**: lanza un anuncio inmediatamente, aunque no haya llegado la hora.
7. **Quitar anuncio**: quita la capa 20 en el acto.

Valores que puedes ajustar en la misma tarjeta: duración máxima (0 = el anuncio completo), opacidad, volumen, posición X/Y y escala X/Y. El volumen 0 es lo normal para no pisar el audio del programa. El nombre del último anuncio y la cuenta atrás se ven abajo.

No pongas la capa del overlay igual a la capa principal (10): daría error y taparía la señal. Si no aparece, revisa que esté activado, la carpeta, el intervalo y que haya algo al aire; prueba con **Probar ahora**.

---

## 14. Rutina diaria del operador y lista rápida

### Al empezar el día

- Abre la ventana de Nebula; espera a que CasparCG diga **Funcionando**.
- **SYSTEM → SERVICES**: todos en Running.
- Mira **SCHEDULER** que la parrilla cubra los próximos días (o deja el piloto automático activo).
- Ve a **RUNDOWN → Control → hoy**, doble clic en el primer elemento del bloque actual y **Take**.
- Mira en OBS que la señal, el audio y el EPG se actualizan.

### Durante el día

- Comprueba cada tanto que **CUR** avanza y que el **NEXT** es el esperado.
- Si vas a añadir un anuncio sobreimpreso, no toques la capa 10.

### Al terminar / antes de ausentarse

- Deja la ventana de Nebula abierta (puede estar minimizada).
- No cierres OBS si estás emitiendo por él.
- Si vas a reiniciar el PC, recuerda que después habrá que **doble clic + Take**; no se reanuda solo.

### Lista de comprobación en 10 segundos

- [ ] Ventana de Nebula abierta.
- [ ] CasparCG Funcionando.
- [ ] RUNDOWN → Control activado.
- [ ] Fecha correcta (hoy; el día de canal empieza a las 06:00).
- [ ] Hay un **CUR** al aire.
- [ ] OBS muestra la imagen y el medidor de audio se mueve.

---

## 15. Problemas frecuentes y qué hacer

| Síntoma | Causa probable y solución |
| --- | --- |
| No veo los botones Take/Freeze | Pulsa **Control** en la esquina superior derecha de RUNDOWN. |
| **No hay botón Play** | No existe: usa **doble clic (CUE) → esperar a NXT → Take**. |
| Take no hace nada / no hay NXT | No hay nada preparado. Haz doble clic en la fila de la película y espera a que NXT muestre su título. |
| La vista previa de OBS está negra, pero Programa se ve | OBS está en **Modo Estudio** con una escena vacía (Escena 2) seleccionada en Vista previa. Desactiva **Modo Estudio** o elige la escena **NEBULA 24/7**. |
| No veo el panel CasparCG / dice «Select a view from the navigation» | La URL debe ser en minúsculas: <code>/system/casparcg</code>. Entra por **SYSTEM → CASPARCG**. |
| Tras reiniciar, no hay señal | CasparCG y play arrancan, pero la emisión no se reanuda sola. **RUNDOWN → Control → doble clic + Take**. |
| Error **404 LOADBG FAILED** o **File not found** | El archivo no está accesible: el asset está Offline o la carpeta de red está caída. Comprueba la carpeta/almacenamiento, espera a que **meta** lo ponga Online y vuelve a hacer CUE. Si hace falta, lanza el siguiente elemento Online. |
| «No hay películas listas para emitir…» | Ninguna película de la carpeta está Online. No es culpa de los proxies: espera al análisis o elige otra carpeta. Si antes estaban Online, revisa que la carpeta/almacenamiento de red siga conectado y espera a que meta las vuelva a marcar Online. Mira el estado en ASSETS y <code>logs\worker.log</code>. |
| «No hay comerciales listos…» | Ningún anuncio está Online en la carpeta elegida. Espera a que meta los analice o pon 0 comerciales. |
| «Ya hay N eventos programados…» | Activa **Sustituir lo ya programado en este rango** o cambia la fecha. |
| El canal repite la última película | Se acabó la parrilla. Vuelve a generar con **Parrilla 24/7** o activa el piloto automático. |
| Se queda sin programa después de días | Comprueba que existe <code>.nx\autoschedule\1.json</code> y que la ventana de Nebula estuvo abierta; el piloto revisa la parrilla cada minuto. |
| El anuncio automático no sale | Revisa: Activado, carpeta Commercial, intervalo, **Solo cuando hay emisión al aire** y que algo esté al aire. Prueba **Probar ahora**. Mira el estado del último anuncio y la cuenta atrás. |
| El EPG de OBS no cambia | ¿Está corriendo el EPG poller? ¿Existe <code>C:\Nebula\overlays\ahora.txt</code>? ¿La fuente de texto en OBS tiene **Leer de archivo** con esa ruta? Si no hay nada al aire, el texto puede quedar en **AHORA · —**. |
| ASSETS dice **No proxy available** | La copia ligera (proxy) aún se está preparando. Mira **JOBS** y espera. El original puede ser muy pesado o estar en red lenta. |
| No sale imagen / no hay señal | Mira el estado de CasparCG en la ventana de Nebula; abre <code>C:\Nebula\logs\casparcg.log</code>. Si worker.log dice *Unable to connect amcp*, el motor no escucha en el puerto 5250 o falta OpenGL 4.5/drivers. |
| Va muy lento analizando | Los medios en red son lentos. Copia a disco local o espera; mira <code>logs\worker.log</code>. |
| Audio con un solo canal o con fallos | El canal está configurado en estéreo real con <code>aformat=channel_layouts=stereo</code>. Si no suena, mira el medidor de OBS y <code>logs\casparcg.log</code>. |

Los registros están en <code>C:\Nebula\logs</code>. Los más útiles: **worker.log** (watch/meta/conv/play), **casparcg.log** (motor) y **nebula.log** (lanzador).

---

## 16. Rutas, puertos, copias, seguridad y actualización

### Rutas importantes

| Ruta | Qué es |
| --- | --- |
| <code>C:\Program Files\Nebula</code> | Programas: servidor, worker, Python, CasparCG, FFmpeg. |
| <code>C:\Nebula</code> | Carpeta de datos por defecto. |
| <code>C:\Nebula\storages\nebula_01\media.dir</code> | Vídeos: movies, commercials, episodes, etc. |
| <code>C:\Nebula\logs</code> | Registros. |
| <code>C:\Nebula\overlays\ahora.txt</code> | Título al aire que lee OBS. |
| <code>C:\Nebula\storages\nebula_01\.nx\autoschedule\1.json</code> | Receta del piloto automático. |
| <code>C:\Nebula\casparcg\casparcg.config</code> | Configuración que Nebula escribe para CasparCG (no editar a mano). |
| <code>C:\Nebula\settings</code> | Canales, servicios, carpetas vigiladas, etc. |
| <code>C:\Nebula\postgres</code> | Base de datos. |

### Puertos

- **4455**: web de Nebula (http://localhost:4455).
- **5250**: AMCP de CasparCG (Nebula manda las órdenes).
- **5253**: OSC de CasparCG.
- **9710**: salida UDP/MPEG-TS (OBS/vMix).
- **42101**: API interna del servicio play (la usa el EPG poller).

### Copia de seguridad y actualización

- **Copia de seguridad**: cierra Nebula y copia la carpeta de datos entera (<code>C:\Nebula</code>). Así guardas base de datos, parrilla, ajustes y autoschedule. No borres películas mientras Nebula las usa.
- **Actualizar**: instala el Setup nuevo encima; no toca los datos ni la parrilla. La versión actual instalada se ve en <code>C:\Program Files\Nebula\version.txt</code>.
- Nebula no tiene cifrado: la web es HTTP. No la expongas a Internet; si activas el acceso de red, hazlo en una red de confianza.
- Si has instalado un lector NDI Runtime, puedes activar NDI; si no queda la salida UDP.

---

## 17. Glosario

- **CUE / Cued**: dejar un elemento cargado y listo en NXT, sin sacarlo al aire.
- **Take**: sacar al aire el elemento cued. Es el «Play» del sistema.
- **ONAIR**: el elemento que está emitiéndose ahora mismo (CUR).
- **NXT**: el elemento preparado que se emitirá al pulsar Take.
- **Online / Offline**: estado del asset: disponible para emitir o no.
- **Proxy**: copia ligera del vídeo que usa la vista previa del navegador.
- **Rundown**: lista ordenada de elementos del día.
- **Scheduler / Parrilla 24/7**: creación y edición de la programación.
- **mark_in / mark_out**: marcas de entrada y salida de un trozo de película (los cortes comerciales los usan).
- **Corte comercial / mid-roll**: corte dentro de una película con 1 o 2 anuncios y luego continúa la película.
- **Overlay**: anuncio pequeño sobreimpreso en una esquina (capa 20), sin cortar la película.
- **AMCP**: protocolo de órdenes a CasparCG (puerto 5250).
- **NDI / UDP**: formas de recibir la señal en OBS o vMix.
- **EPG**: rótulo con el título al aire que lee OBS desde <code>ahora.txt</code>.
- **Piloto automático**: extiende la parrilla solo antes de que se acabe.

---

## 18. Chuleta imprimible

### Para poner una película ahora

1. Ventana de Nebula abierta y CasparCG **Funcionando**.
2. **RUNDOWN** → **Control** (activado).
3. Fecha de **hoy**.
4. **Doble clic** en la película (primera fila del bloque que toque).
5. Esperar a ver **NXT: TÍTULO**.
6. **Take**.
7. Ver que avanza **CUR: TÍTULO** y que OBS muestra imagen y audio.

### Si no se ve la vista previa

- OBS en **Modo Estudio** con **Escena 2** seleccionada → desactivar Modo Estudio o elegir **NEBULA 24/7**.

### Si no hay señal después de reiniciar

- No se reanuda sola → **RUNDOWN → Control → doble clic → Take**.

### Anuncios

- **Corte a pantalla completa**: **SCHEDULER → Parrilla 24/7 → Corte comercial cada (min) → Anuncios por corte (1–2) → Generar parrilla**.
- **Sobreimpreso**: **SYSTEM → CASPARCG → Anuncio automático sobreimpreso** → Carpeta Commercial → cada X minutos → Activar → **Guardar**. **Probar ahora** lo lanza.

### Direcciones

- Web: <http://localhost:4455>
- Panel CasparCG: <http://localhost:4455/system/casparcg> (en minúsculas)
- Datos: <code>C:\Nebula</code>
- Logs: <code>C:\Nebula\logs</code>

---

*Manual de usuario de Nebula TV Playout 24/7 — edición 6.2.0-windows.14 · diciembre de 2026.*
