"""Canal de emisión, con un CasparCG Server instalado en este mismo equipo.

En casparcg.config, <media-path> tiene que ser la carpeta media.dir de Nebula
(el botón «Carpeta de medios») y <osc> tiene que enviar a 127.0.0.1:5253.
"""

from nebula.settings.models import AcceptModel, PlayoutChannelSettings

CHANNELS = [
    PlayoutChannelSettings(
        id=1,
        name="Canal 1",
        fps=25.0,
        day_start=(6, 0),
        scheduler_accepts=AcceptModel(folders=[1, 2]),
        rundown_accepts=AcceptModel(folders=[1, 2, 3, 4, 5, 6, 7, 8, 9]),
        engine="casparcg",
        controller_host="127.0.0.1",
        controller_port=42101,
        # Los medios ya están donde CasparCG los lee: no se copian
        playout_storage=1,
        playout_dir="media.dir",
        config={
            "caspar_host": "127.0.0.1",
            "caspar_port": 5250,
            "caspar_osc_port": 5253,
            "caspar_channel": 1,
            "caspar_feed_layer": 10,
        },
    ),
]
