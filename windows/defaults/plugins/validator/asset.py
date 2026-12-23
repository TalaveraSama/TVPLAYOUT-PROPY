"""Se ejecuta cada vez que se crea o modifica un asset desde la web.

Un asset creado ahí todavía no tiene archivo: aquí recibe la ruta que ocupará
cuando se suba con «Upload media».
"""

from typing import Any

import nebula
from nebula.enum import ContentType, MediaType, ObjectStatus
from nebula.exceptions import ValidationException

DATASET = 11
SERIE = 13

# id_folder: carpeta dentro de media.dir
SUBDIRS = {
    1: "movies",
    2: "episodes",
    3: "stories",
    4: "songs",
    5: "fill",
    6: "trailers",
    7: "jingles",
    8: "graphics",
    9: "commercials",
}


async def validate(asset: nebula.Asset, meta: dict[str, Any], **kwargs: Any) -> None:
    _ = kwargs
    is_new = not asset.id
    asset.update(meta)

    if not asset["title"]:
        raise ValidationException("El título es obligatorio")

    if is_new:
        await asset.save()  # assigns the id

    if asset["id_folder"] == DATASET:
        asset["media_type"] = MediaType.VIRTUAL
        asset["content_type"] = ContentType.TEXT
        asset["status"] = ObjectStatus.ONLINE

    elif asset["id_folder"] == SERIE:
        asset["media_type"] = MediaType.VIRTUAL
        asset["content_type"] = ContentType.PACKAGE
        asset["status"] = ObjectStatus.ONLINE
        # The options of the field "serie" of the episodes
        await nebula.db.execute(
            """
            INSERT INTO cs (cs, value, settings) VALUES ($1, $2, $3)
            ON CONFLICT (cs, value) DO UPDATE SET settings = $3
            """,
            "urn:site:series",
            str(asset.id),
            {"aliases": {"en": asset["title"]}},
        )
        raise nebula.RequestSettingsReload

    elif not asset["path"]:  # those found by the watch service have one
        subdir = SUBDIRS.get(asset["id_folder"], "other")
        asset["media_type"] = MediaType.FILE
        asset["content_type"] = ContentType.VIDEO
        asset["status"] = ObjectStatus.OFFLINE
        asset["id_storage"] = 1
        # The upload changes the extension to the one of the file
        asset["path"] = f"media.dir/{subdir}/{asset.id:06d}.mp4"
