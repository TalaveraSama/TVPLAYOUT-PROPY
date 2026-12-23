"""Servicios que trabajan con los medios.

Nebula aplica los archivos de esta carpeta cada vez que arranca.
"""

import socket

from nebula.settings.models import ServiceSettings

HOST = socket.gethostname()

# Un archivo que se copia en una de estas carpetas aparece solo en Nebula.
# Son relativas a storages/nebula_01; id_folder es el tipo de contenido.
WATCH = """
<service>
    <folder id_storage="1" id_folder="1" path="media.dir/movies" recursive="1"/>
    <folder id_storage="1" id_folder="2" path="media.dir/episodes" recursive="1"/>
    <folder id_storage="1" id_folder="3" path="media.dir/stories" recursive="1"/>
    <folder id_storage="1" id_folder="4" path="media.dir/songs" recursive="1"/>
    <folder id_storage="1" id_folder="5" path="media.dir/fill" recursive="1"/>
    <folder id_storage="1" id_folder="6" path="media.dir/trailers" recursive="1"/>
    <folder id_storage="1" id_folder="7" path="media.dir/jingles" recursive="1"/>
    <folder id_storage="1" id_folder="8" path="media.dir/graphics" recursive="1"/>
    <folder id_storage="1" id_folder="9" path="media.dir/commercials" recursive="1"/>
</service>
"""

PLAY = "<service><id_channel>1</id_channel></service>"

SERVICES = [
    ServiceSettings(id=1, type="broker", name="broker", host=HOST),
    ServiceSettings(id=2, type="watch", name="watch", host=HOST, settings=WATCH),
    ServiceSettings(id=3, type="meta", name="meta", host=HOST, loop_delay=2),
    ServiceSettings(id=4, type="conv", name="conv", host=HOST),
    # Controla CasparCG (channels.py). Cuando lo tengas instalado, inícialo en
    # System → Services, en la web, o pon autostart=True para que arranque solo.
    ServiceSettings(
        id=5, type="play", name="play", host=HOST, settings=PLAY, autostart=False
    ),
]
