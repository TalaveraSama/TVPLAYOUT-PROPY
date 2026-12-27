Nebula 6.2.0 para **Windows 10 y 11 (64 bits)**, en un instalador y sin Docker. Incluye el servidor web, el worker 6.1.1, PostgreSQL 18, Redis, FFmpeg y **CasparCG Server 2.5.1**.

### Instalar

1. Descarga `Nebula-…-Setup.exe` y ábrelo. No está firmado: si Windows avisa de que protegió tu PC, pulsa **Más información** y **Ejecutar de todas formas**.
2. Elige una carpeta de datos en un disco con espacio para tus vídeos.
3. Abre Nebula y entra en <http://localhost:4455> con el usuario `admin` y la contraseña `nebula`. **Cámbiala en cuanto entres.**

### Qué hace

- Encuentra los vídeos que copias en sus carpetas, lee sus datos y crea la vista previa para el navegador.
- Permite subir vídeos, editar sus metadatos y programar la parrilla desde la web.
- **Parrilla 24/7**: llena la programación con bloques de película + comerciales y, si se activa, se amplía sola para no quedarse sin emisión. Ver la [guía 24/7](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md).
- La emisión la hace **[CasparCG Server](https://github.com/CasparCG/server/releases) 2.5.1, incluido en el instalador**. Se arranca, se vigila y se detiene con la ventana de Nebula; el servicio `play` arranca solo. No hay que instalar ni configurar CasparCG aparte.

### Cambios

- **Instalador más robusto al actualizar**: antes de instalar detiene solo `epg_poller.py`, que bloqueaba `python3.dll` y podía hacer fallar la actualización/desinstalar la versión en uso. Ahora la actualización se hace correctamente.
- **Proxies fuera de fábrica**: el servicio `conv` ya no arranca automáticamente en instalaciones nuevas. Los proxies solo son para el Preview del navegador; no se usan para parrilla, Cue/Take ni OBS. Se activan cuando haga falta desde **SYSTEM → SERVICES** (Auto start/Start). El manual incluye los pasos para pausarlos (Stop/Kill) y liberar CPU.
- **Rutas del panel sin distinguir mayúsculas**: `/SYSTEM/CASPARCG` ya funciona igual que `/system/casparcg`.
- **Mensaje de parrilla más claro**: si no hay películas Online, avisa de que revisar la carpeta/almacenamiento de red y aclara que los proxies no son necesarios.
- **Manual actualizado** con la explicación de proxies/CPU y cómo controlar el servicio `conv`.
- **Manual de usuario completo**: guía de uso de todo el sistema, con pasos exactos para dar PLAY (CUE + Take), parrilla 24/7, Rutina, OBS/EPG, panel CasparCG, anuncios y solución de problemas. En [MANUAL-DE-USUARIO.md](MANUAL-DE-USUARIO.md) y [PDF](MANUAL-DE-USUARIO.pdf).
- **Cortes comerciales periódicos dentro de películas y series**: en Parrilla 24/7 añade **Corte comercial cada (min)** y **Anuncios por corte** (1 o 2). La película/episodio se parte con `mark_in`/`mark_out`, se emiten los anuncios y después sigue el resto. El piloto automático también los añade.
- **Anuncio automático sobreimpreso**: bloque nuevo en Sistema → CasparCG para lanzar un anuncio encima de la señal cada N minutos en una capa aparte (de fábrica 20, esquina inferior derecha), con Guardar / Probar ahora / Quitar anuncio y contador del próximo.
- **Panel de CasparCG (Sistema → CasparCG)**: nueva pestaña para editar las propiedades de CasparCG desde la web (`casparcg/settings.json` → `casparcg.config`): modo de vídeo, salida NDI, salida UDP/FFmpeg (códec, preset, tune, bitrate, GOP, formato de píxel, audio, mezcla estéreo real y override avanzado), vista previa en pantalla y puertos AMCP/OSC. Incluye reinicio solo del motor desde el lanzador y **control en vivo del mezclador AMCP** (volumen, opacidad, brillo, contraste, saturación, posición/escala `FILL`, restablecer mezclador y limpiar capa).
- **EPG / título en OBS**: el instalador incluye `overlays\epg_poller.py` (lee el título al aire de `play` y lo escribe en `<datos>\overlays\ahora.txt`) y, con la opción de inicio automático, lo arranca al entrar en Windows. Se documenta cómo añadir la fuente Texto (GDI+) «Leer de archivo» en OBS.
- **Audio UDP en estéreo**: la pista 5.1 se mezcla a estéreo con `-filter:a aformat=channel_layouts=stereo` antes del AAC. Se descarta `-ac 2`, que en CasparCG podía fallar con `Unsupported channel layout "9.1.6"`. Se sigue usando AAC 192k estéreo.
- **Series en Parrilla 24/7**: nuevo modo **Qué programar → Series**. Toma los episodios Online que tienen el campo `serie` y los ordena por serie, temporada y episodio (`serie/season`, `serie/episode`); arma bloques de episodio + comerciales y el piloto automático también los continúa.
- **Carga de películas en red**: un `LOADBG` de una película de la carpeta de red tarda ~3 minutos en contestar. La consulta AMCP espera hasta 600 s (antes 2 s) y la API de playout también; así el primer clic de cue no da error de tiempo agotado.
- **Comerciales primero**: con una biblioteca de películas en red lenta, `watch` podía tardar minutos en llegar a la carpeta local de comerciales y `meta` barría todos los assets antes de atender los recién detectados. Ahora `watch` recorre `commercials` primero y `meta` atiende primero los archivos nuevos; el barrido inicial espera unos segundos.
- **CasparCG integrado**: se instala con Nebula y arranca solo (la ventana muestra «Motor de emisión (CasparCG)»). Nebula genera su configuración con las rutas de la carpeta de datos; la salida NDI se activa si está instalado el runtime de NDI.: genera días de programación con películas seguidas de sus comerciales, con opción de barajar, sustituir lo programado y mantener la parrilla siempre programada.
- El piloto automático añade bloques nuevos cuando se acerca el final de lo programado.
- Nueva [guía 24/7 en español](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md).
- La lista avanza sola desde la primera película, y también con nombres que tienen puntos.
- **Retake** y **Abort** funcionan con nombres que tienen espacios.
- La primera película espera a **Take** para salir al aire.
- [`casparcg.config`](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/casparcg.config) (plantilla de la configuración que Nebula genera) lista para enviar la señal a [OBS y vMix](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/README.md#emitir-casparcg-ya-va-incluido).

### Limitaciones

- La interfaz de Nebula solo está en inglés y checo; el instalador, su ventana y la guía están en español.
- Cada versión se instala, se usa, se actualiza y se desinstala automáticamente en Windows Server 2025, que comparte base con Windows 11. Aún no se ha probado en un equipo con Windows 10.
- La emisión se ha probado con CasparCG 2.5.1, con salida por NDI y UDP, pero no dentro de OBS o vMix ni con tarjetas SDI. Pruébala antes de salir al aire.
- Si se reinicia el PC, abre Nebula: CasparCG y `play` arrancan solos, pero hay que volver a hacer **Take** sobre el bloque que toque. La emisión no se reanuda sola.
- CasparCG necesita una tarjeta gráfica con OpenGL 4.5 y drivers actualizados. La salida NDI (vMix/OBS) necesita NDI Runtime, que no va incluido.
- No reemplaza a PROPY TV ni importa sus datos: es otro programa.

[Guía 24/7](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md): películas + comerciales, piloto automático y problemas frecuentes.

[Guía de uso](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/README.md): añadir vídeos, configurar CasparCG, copias de seguridad y acceso desde otros equipos.
