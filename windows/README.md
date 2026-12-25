Nebula para Windows 10 y 11
===========================

Un instalador con todo lo necesario para usar Nebula en un equipo, sin Docker:
el servidor web, [nebula-worker](https://github.com/nebulabroadcast/nebula-worker)
(proceso de medios y control de la emisión), PostgreSQL, Redis y FFmpeg.

Instalar
--------

1. Descarga `Nebula-…-Setup.exe` de la
   [última versión](https://github.com/TalaveraSama/TVPLAYOUT-PROPY/releases/latest).
   Hace falta Windows 10 u 11 de 64 bits (x64).
2. Ábrelo. No está firmado, así que Windows puede avisar de que protegió tu PC:
   pulsa **Más información** y **Ejecutar de todas formas**.
3. Elige la **carpeta de datos** en un disco con espacio: ahí van los vídeos.
4. Abre Nebula. El primer arranque crea la base de datos y tarda un poco más. Después
   se abre el navegador en <http://localhost:4455>.
5. Entra con el usuario `admin` y la contraseña `nebula`, y **cambia la contraseña**.

La ventana de Nebula tiene que seguir abierta (puede estar minimizada): cerrarla lo
detiene todo.

Añadir vídeos
-------------

Hay dos formas:

- Copia los archivos en una carpeta de `media.dir` (botón **Carpeta de medios**):
  `movies`, `episodes`, `stories`, `songs`, `fill`, `trailers`, `jingles`, `graphics` o
  `commercials`. Nebula los encuentra solo, lee sus datos y crea la copia ligera para
  verlos en el navegador.
- Crea el asset en la web y súbelo con **Upload media**.

Crear la parrilla 24/7
-----------------------

Con películas en `movies` y comerciales en `commercials`:

1. Entra en **Scheduler** y pulsa **Parrilla 24/7**.
2. Elige los días, la carpeta de películas, la de comerciales y cuántos
   comerciales van después de cada película.
3. Marca **Mantener la parrilla siempre programada** para que Nebula añada más
   bloques solo antes de que se acabe lo programado.
4. Pulsa **Generar parrilla**. Cada bloque es una película seguida de sus
   comerciales y el siguiente empieza cuando acaba el anterior.

Después, en **Rundown**, haz doble clic en el primer elemento del bloque que toque
y pulsa **Take**; la lista sigue sola. La guía paso a paso (CasparCG, comerciales,
piloto automático, problemas frecuentes) está en [GUIA-24-7.md](GUIA-24-7.md).

Emitir con CasparCG
-------------------

Nebula programa y controla la emisión, pero la señal la genera
[CasparCG Server](https://github.com/CasparCG/server/releases) 2.5, que se instala aparte
y necesita una tarjeta gráfica con OpenGL 4.5. Con CasparCG en el mismo equipo:

1. Descarga el `.zip` de Windows, descomprímelo y copia encima
   [`casparcg.config`](casparcg.config). Si tus datos no están en `C:\Nebula`, cambia en
   él `<media-path>`.
2. Para la salida NDI, instala NDI Runtime: `winget install NDI.NDIRuntime`.
3. Abre `casparcg.exe`. En Nebula, inicia el servicio **play** en **System → Services**, y
   activa ahí su inicio automático si quieres que arranque siempre.
4. En **Scheduler**, arrastra la primera película de la lista de la izquierda a la hora
   que quieras: se crea un evento.
5. En **Rundown**, activa los botones **Edit** y **Control** y arrastra las demás películas
   debajo de la primera. Haz doble clic en la primera para prepararla y pulsa **Take**:
   sale al aire y después siguen las otras, en orden.

La señal llega a otros programas así:

| Programa | Cómo recibirla |
| --- | --- |
| vMix | Add Input → NDI / Desktop Capture → `EQUIPO (Nebula)` |
| OBS, por NDI | Con [DistroAV](https://github.com/DistroAV/DistroAV) (`winget install DistroAV.DistroAV`): fuente NDI → `EQUIPO (Nebula)` |
| OBS, sin complementos | Fuente multimedia, sin «Archivo local», con la entrada `udp://127.0.0.1:9710` |

El canal está en `settings/channels.py`, a 25 fotogramas por segundo. Si el tuyo va a
otra velocidad (29,97 en gran parte de América), cámbiala ahí y en
`<video-mode>` de `casparcg.config`.

Configurar
----------

La carpeta de datos (botón **Datos y registros**) contiene:

| Carpeta o archivo | Qué es |
| --- | --- |
| `storages/nebula_01/media.dir` | Los vídeos |
| `settings` | Canales, servicios, carpetas vigiladas y conversiones |
| `plugins`, `worker-plugins` | Complementos del servidor y del worker |
| `postgres` | La base de datos |
| `logs` | Los registros: lo primero que hay que mirar si algo falla |
| `config.json` | Puerto de la web, y contraseñas internas |

Nebula aplica los cambios de `settings` y `config.json` al arrancar: detenlo e inícialo
otra vez. Una actualización no toca estos archivos.

Para abrir Nebula desde otros equipos, marca **Permitir el acceso desde otros equipos de
la red** en su ventana. La conexión va sin cifrar (HTTP): úsalo solo en una red de
confianza y no abras el puerto a Internet.

Los medios también pueden estar en una carpeta de red: añade un almacenamiento de tipo
`samba` en `settings` con su ruta (`//servidor/carpeta`). Windows la abre con las
credenciales de tu usuario.

**Copia de seguridad:** detén Nebula y copia la carpeta de datos entera.

**Actualizar:** abre el instalador nuevo encima. **Desinstalar:** desde Configuración de
Windows. La carpeta de datos se queda; bórrala a mano si ya no la quieres.

Compilar el instalador
----------------------

En Windows, con git, Node, Python 3.14 y [uv](https://docs.astral.sh/uv/):

```
cd frontend && yarn install --immutable && yarn build && cd ..
uv run --no-project --with pefile python windows/build.py 6.2.0-windows.1
```

GitHub Actions hace lo mismo y además lo instala, lo usa, lo actualiza y lo desinstala
(`tests/installer.ps1` y `tests/smoke.py`). Un tag como `v6.2.0-windows.1` publica la
versión.

- `launcher`: la ventana, que arranca y vigila los programas.
- `defaults`: la configuración inicial.
- `patches`: los cambios de nebula-worker para Windows. `build.py` lo descarga en un
  commit fijo y le aplica el parche.
