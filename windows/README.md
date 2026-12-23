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

Emitir con CasparCG
-------------------

Nebula programa y controla la emisión, pero la señal la genera
[CasparCG Server](https://github.com/CasparCG/server/releases), que se instala aparte.
Con CasparCG en el mismo equipo:

1. En `casparcg.config`, pon como `<media-path>` la carpeta `media.dir` de Nebula, y haz
   que envíe su estado a Nebula:

   ```xml
   <osc>
     <predefined-clients>
       <predefined-client>
         <address>127.0.0.1</address>
         <port>5253</port>
       </predefined-client>
     </predefined-clients>
   </osc>
   ```

2. Inicia CasparCG. En Nebula, inicia el servicio **play** en **System → Services**, y
   activa ahí su inicio automático si quieres que arranque siempre.

El canal está en `settings/channels.py`, a 25 fotogramas por segundo. Si el tuyo va a
otra velocidad (29,97 en gran parte de América), cámbiala ahí.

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
