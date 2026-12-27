"""Periodic overlay commercials played on an upper CasparCG layer.

Settings and rotation state are persisted in
``<data_dir>/casparcg/overlay_ads.json`` (or fallback to
``storages/nebula_01/.nx/overlay_ads.json`` when no Windows data dir exists).
"""

from __future__ import annotations

import json
import os
import posixpath
import random
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

import nebula
from nebula.enum import MediaType, ObjectStatus
from nebula.helpers.casparcg import amcp_query, resolve_data_dir

_MEDIA_PREFIX = "media.dir/"
_MEDIA_EXTENSIONS = frozenset(
    {
        "mp4",
        "mkv",
        "mov",
        "mxf",
        "avi",
        "ts",
        "m2ts",
        "mpg",
        "mpeg",
        "wmv",
        "webm",
        "flv",
        "gif",
        "png",
        "jpg",
        "jpeg",
        "webp",
    }
)


@dataclass(frozen=True)
class OverlayClip:
    """One online media asset ready to play on a CasparCG overlay layer."""

    id: int
    title: str
    clip: str
    duration: float


class OverlayAdSettings(BaseModel):
    """Configuration and runtime state for periodic CasparCG overlay ads."""

    model_config = ConfigDict(extra="ignore")

    enabled: bool = Field(default=False, title="Overlay activo")
    folder_id: int | None = Field(default=None, ge=1, title="Carpeta de comerciales")
    interval_minutes: int = Field(default=15, ge=1, le=240, title="Cada (min)")
    channel: int = Field(default=1, ge=1, le=32, title="Canal CasparCG")
    layer: int = Field(default=20, ge=11, le=999, title="Capa CasparCG")
    only_when_on_air: bool = Field(
        default=True, title="Solo cuando hay emisión al aire"
    )
    opacity: float = Field(default=1.0, ge=0.05, le=1.0, title="Opacidad")
    volume: float = Field(default=0.0, ge=0.0, le=2.0, title="Volumen")
    fill_x: float = Field(default=0.68, ge=-2.0, le=2.0, title="Posición X")
    fill_y: float = Field(default=0.68, ge=-2.0, le=2.0, title="Posición Y")
    fill_sx: float = Field(default=0.30, ge=0.05, le=4.0, title="Escala X")
    fill_sy: float = Field(default=0.30, ge=0.05, le=4.0, title="Escala Y")
    max_duration_sec: int = Field(
        default=0, ge=0, le=600, title="Duración máxima (s, 0 = completo)"
    )
    shuffle: bool = Field(default=True, title="Orden aleatorio")
    # Persisted runtime state
    cursor: int = Field(default=0, ge=0)
    last_played_at: float = Field(default=0.0, ge=0.0)
    last_played_title: str = Field(default="")


def overlay_state_path(data_dir: Path | None = None) -> Path | None:
    """Return the JSON path where overlay ad settings/state are stored."""
    target_dir = data_dir if data_dir is not None else resolve_data_dir()
    if target_dir is not None:
        return target_dir / "casparcg" / "overlay_ads.json"
    if nebula.settings.get_storage(1) is not None:
        local = nebula.storages[1].local_path
        if local:
            return Path(local) / ".nx" / "overlay_ads.json"
    return None


def load_overlay_settings(data_dir: Path | None = None) -> OverlayAdSettings:
    """Load overlay settings, falling back to defaults if absent or invalid."""
    path = overlay_state_path(data_dir)
    if path is None or not path.exists():
        return OverlayAdSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError, ValueError:
        nebula.log.warning(f"No se pudo leer {path}; usando valores por defecto")
        return OverlayAdSettings()
    if not isinstance(raw, dict):
        return OverlayAdSettings()
    try:
        return OverlayAdSettings.model_validate(raw)
    except Exception:
        nebula.log.warning(f"Configuración de overlay inválida en {path}")
        return OverlayAdSettings()


def save_overlay_settings(
    settings: OverlayAdSettings, data_dir: Path | None = None
) -> Path:
    """Persist overlay settings atomically."""
    path = overlay_state_path(data_dir)
    if path is None:
        raise RuntimeError(
            "No se encontró una carpeta donde guardar la configuración del overlay."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(".json.tmp")
    temp.write_text(
        json.dumps(settings.model_dump(), ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.replace(temp, path)
    return path


def clip_name_from_path(asset_path: str) -> str | None:
    """Convert a Nebula asset ``path`` to a CasparCG clip name."""
    normalized = asset_path.replace("\\", "/").lstrip("/")
    if not normalized:
        return None
    if normalized.lower().startswith(_MEDIA_PREFIX):
        normalized = normalized[len(_MEDIA_PREFIX) :]
    if not normalized or normalized.startswith("../") or "/../" in normalized:
        return None
    base, ext = posixpath.splitext(normalized)
    if ext.lstrip(".").lower() in _MEDIA_EXTENSIONS:
        return base
    return normalized


def _quoted(clip: str) -> str:
    return f'"{clip}"' if " " in clip else clip


def build_overlay_commands(
    settings: OverlayAdSettings,
    clip: str,
    *,
    fps: float = 25.0,
) -> list[str]:
    """Build the ordered AMCP commands to display one overlay commercial."""
    target = f"{settings.channel}-{settings.layer}"
    play_cmd = f"PLAY {target} {_quoted(clip)}"
    if settings.max_duration_sec > 0:
        frames = max(1, round(settings.max_duration_sec * max(1.0, fps)))
        play_cmd += f" LENGTH {frames}"
    return [
        f"MIXER {target} OPACITY {settings.opacity:.3f}",
        f"MIXER {target} VOLUME {settings.volume:.3f}",
        (
            f"MIXER {target} FILL {settings.fill_x:.4f} {settings.fill_y:.4f} "
            f"{settings.fill_sx:.4f} {settings.fill_sy:.4f}"
        ),
        play_cmd,
    ]


def is_layer_playing(info_xml: str, layer: int) -> bool:
    """Return True if CasparCG ``INFO <ch>`` reports an active foreground clip."""
    start = info_xml.find("<")
    if start == -1:
        return False
    try:
        root = ET.fromstring(info_xml[start:])  # noqa: S314
    except ET.ParseError:
        return False
    layer_el = root.find(f"./stage/layer/layer_{layer}")
    if layer_el is None:
        return False
    filename = layer_el.findtext("./foreground/file/name")
    producer = layer_el.findtext("./foreground/producer") or ""
    if filename and filename.strip():
        return True
    return bool(producer.strip() and producer.strip().lower() != "empty")


async def load_overlay_clips(folder_id: int) -> list[OverlayClip]:
    """Load online playable files from ``folder_id`` for CasparCG overlays."""
    rows = await nebula.db.fetch(
        """
        SELECT id,
               CAST(meta->>'title' AS text) AS title,
               CAST(meta->>'path' AS text) AS path,
               CAST(meta->>'duration' AS double precision) AS duration
        FROM assets
        WHERE id_folder = $1
          AND status = $2
          AND media_type = $3
          AND CAST(meta->>'duration' AS double precision) > 0
          AND NULLIF(BTRIM(meta->>'path'), '') IS NOT NULL
        ORDER BY id
        """,
        folder_id,
        ObjectStatus.ONLINE.value,
        MediaType.FILE.value,
    )
    clips: list[OverlayClip] = []
    for row in rows:
        clip = clip_name_from_path(str(row["path"] or ""))
        if not clip:
            continue
        clips.append(
            OverlayClip(
                id=int(row["id"]),
                title=str(row["title"] or f"Asset {row['id']}"),
                clip=clip,
                duration=float(row["duration"]),
            )
        )
    return clips


def pick_next_clip(
    clips: list[OverlayClip], cursor: int, *, shuffle: bool
) -> tuple[OverlayClip, int]:
    """Choose the next overlay clip and return ``(clip, new_cursor)``."""
    if not clips:
        raise ValueError("No hay comerciales Online en la carpeta seleccionada.")
    if shuffle and len(clips) > 1:
        pool = list(clips)
        random.Random(cursor // len(clips) + 1).shuffle(pool)  # noqa: S311
        selected = pool[cursor % len(pool)]
    else:
        selected = clips[cursor % len(clips)]
    return selected, cursor + 1


def send_overlay_commands(
    host: str,
    port: int,
    commands: list[str],
) -> None:
    """Execute a sequence of AMCP commands synchronously."""
    for cmd in commands:
        reply = amcp_query(host, port, cmd)
        if reply and reply[0] in ("4", "5"):
            raise RuntimeError(f"CasparCG rechazó '{cmd}': {reply}")


def guess_default_commercials_folder() -> int | None:
    """Find a likely commercials folder ID from Nebula settings."""
    patterns = ("commercial", "comercial", "anuncio", "publicidad", "advert")
    for folder in nebula.settings.folders:
        name = folder.name.lower()
        if any(pat in name for pat in patterns):
            return int(folder.id)
    return None
