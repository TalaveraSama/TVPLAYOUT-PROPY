r"""Escribe el título que está al aire para la fuente de texto del EPG en OBS.

Escucha la API interna del servicio play (puerto 42101), saca current_title
y lo guarda en <data>\overlays\ahora.txt. En OBS se usa una fuente
"Texto (GDI+)" con «Leer de archivo» apuntando a ese TXT.
"""

from __future__ import annotations

import json
import os
import time
import urllib.request
from pathlib import Path

STAT_URL = "http://127.0.0.1:42101/stat"


def data_dir() -> Path:
    app = Path(__file__).resolve().parent.parent
    try:
        return Path((app / "data-dir.txt").read_text("utf-8-sig").strip())
    except OSError:
        return Path(os.environ.get("NEBULA_DATA_DIR", r"C:\Nebula"))


OUT = data_dir() / "overlays" / "ahora.txt"


def fetch_title() -> str:
    request = urllib.request.Request(
        STAT_URL,
        data=b"{}",
        headers={"Content-Type": "application/json"},
    )
    with urllib.request.urlopen(request, timeout=4) as response:
        data = json.loads(response.read()).get("data") or {}
    return (data.get("current_title") or "").strip()


def main() -> None:
    OUT.parent.mkdir(parents=True, exist_ok=True)
    last = None
    down_since = time.time()
    while True:
        try:
            title = fetch_title()
            if title:
                text = f"AHORA  \u00b7  {title}"
                down_since = time.time()
            else:
                text = ""
        except Exception:
            text = "AHORA  \u00b7  \u2014" if time.time() - down_since > 10 else last
        if text != last:
            try:
                OUT.write_text(text or " ", encoding="utf-8")
                last = text
            except OSError:
                pass
        time.sleep(1)


if __name__ == "__main__":
    main()
