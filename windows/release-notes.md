Nebula 6.2.0 para **Windows 10 y 11 (64 bits)**, en un instalador y sin Docker. Incluye el servidor web, el worker 6.1.1, PostgreSQL 18, Redis y FFmpeg.

### Instalar

1. Descarga `Nebula-…-Setup.exe` y ábrelo. No está firmado: si Windows avisa de que protegió tu PC, pulsa **Más información** y **Ejecutar de todas formas**.
2. Elige una carpeta de datos en un disco con espacio para tus vídeos.
3. Abre Nebula y entra en <http://localhost:4455> con el usuario `admin` y la contraseña `nebula`. **Cámbiala en cuanto entres.**

### Qué hace

- Encuentra los vídeos que copias en sus carpetas, lee sus datos y crea la vista previa para el navegador.
- Permite subir vídeos, editar sus metadatos y programar la parrilla desde la web.
- **Parrilla 24/7**: llena la programación con bloques de película + comerciales y, si se activa, se amplía sola para no quedarse sin emisión. Ver la [guía 24/7](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md).
- Controla la emisión a través de [CasparCG Server](https://github.com/CasparCG/server/releases), que se instala aparte. **Sin CasparCG no hay señal de salida.**

### Cambios

- Nuevo botón **Parrilla 24/7** en **Scheduler**: genera días de programación con películas seguidas de sus comerciales, con opción de barajar, sustituir lo programado y mantener la parrilla siempre programada.
- El piloto automático añade bloques nuevos cuando se acerca el final de lo programado.
- Nueva [guía 24/7 en español](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md).
- La lista avanza sola desde la primera película, y también con nombres que tienen puntos.
- **Retake** y **Abort** funcionan con nombres que tienen espacios.
- La primera película espera a **Take** para salir al aire.
- [`casparcg.config`](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/casparcg.config) listo para enviar la señal a [OBS y vMix](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/README.md#emitir-con-casparcg).

### Limitaciones

- La interfaz de Nebula solo está en inglés y checo; el instalador, su ventana y la guía están en español.
- Cada versión se instala, se usa, se actualiza y se desinstala automáticamente en Windows Server 2025, que comparte base con Windows 11. Aún no se ha probado en un equipo con Windows 10.
- La emisión se ha probado con CasparCG 2.5.1, con salida por NDI y UDP, pero no dentro de OBS o vMix ni con tarjetas SDI. Pruébala antes de salir al aire.
- Si se reinicia el PC hay que abrir CasparCG y volver a hacer **Take** sobre el bloque que toque: la emisión no se reanuda sola.
- No reemplaza a PROPY TV ni importa sus datos: es otro programa.

[Guía 24/7](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/GUIA-24-7.md): películas + comerciales, piloto automático y problemas frecuentes.

[Guía de uso](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/blob/main/windows/README.md): añadir vídeos, configurar CasparCG, copias de seguridad y acceso desde otros equipos.
