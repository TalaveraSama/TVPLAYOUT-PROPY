"""Configuration, supervisor control and live AMCP helpers for CasparCG.

Settings live in ``<data_dir>/casparcg/settings.json`` and are rendered into
``<data_dir>/casparcg/casparcg.config`` (the same format and defaults used by
``windows/launcher/supervisor.py``, which runs stdlib-only).
"""

from __future__ import annotations

import json
import os
import re
import secrets
import socket
import xml.etree.ElementTree as ET
from pathlib import Path
from typing import Any, Literal
from xml.sax.saxutils import escape as xml_escape

from pydantic import BaseModel, ConfigDict, Field, field_validator

import nebula

VIDEO_MODES: tuple[str, ...] = (
    "PAL",
    "NTSC",
    "720p5000",
    "720p5994",
    "720p6000",
    "1080i5000",
    "1080i5994",
    "1080i6000",
    "1080p2398",
    "1080p2400",
    "1080p2500",
    "1080p2997",
    "1080p3000",
    "1080p5000",
    "1080p5994",
    "1080p6000",
    "2160p2500",
    "2160p3000",
    "2160p5000",
    "2160p5994",
    "2160p6000",
)

VIDEO_CODECS: tuple[str, ...] = (
    "libx264",
    "libx265",
    "h264_nvenc",
    "hevc_nvenc",
    "mpeg2video",
)

VIDEO_PRESETS: tuple[str, ...] = (
    "ultrafast",
    "superfast",
    "veryfast",
    "faster",
    "fast",
    "medium",
    "slow",
    "none",
)

VIDEO_TUNES: tuple[str, ...] = (
    "zerolatency",
    "film",
    "animation",
    "stillimage",
    "fastdecode",
    "none",
)

PIXEL_FORMATS: tuple[str, ...] = (
    "yuv420p",
    "yuv422p",
    "nv12",
)

AUDIO_CODECS: tuple[str, ...] = (
    "aac",
    "ac3",
    "mp2",
)

SCREEN_STRETCHES: tuple[str, ...] = (
    "none",
    "fill",
    "uniform",
    "uniform_to_fill",
)

_BITRATE_RE = re.compile(r"^\d+[kKmM]?$")
_CONTROL_RE = re.compile(r"[\r\n\x00]")
_HOST_RE = re.compile(r"^[A-Za-z0-9._:-]+$")
_SAFE_TOKEN_RE = re.compile(r"^[A-Za-z0-9_.-]+$")
_URL_SCHEME_RE = re.compile(
    r"^(udp|srt|rtmp|rtmps|rtp|tcp|http|https)://", re.IGNORECASE
)
_AMCP_TIMEOUT = 2.5
_AMCP_MAX_BYTES = 1024 * 1024


def _reject_control_chars(value: str, field_name: str) -> str:
    cleaned = value.strip()
    if _CONTROL_RE.search(cleaned):
        raise ValueError(f"{field_name} no puede contener saltos de línea ni nulos")
    return cleaned


class CasparCGSettings(BaseModel):
    """Editable properties stored in ``<data_dir>/casparcg/settings.json``."""

    model_config = ConfigDict(extra="ignore")

    # Video
    video_mode: str = Field(default="1080p2500", title="Modo de vídeo")

    # NDI consumer
    ndi_enabled: bool = Field(default=True, title="Salida NDI activa")
    ndi_name: str = Field(default="Nebula", max_length=64, title="Nombre NDI")
    ndi_allow_fields: bool = Field(default=False, title="Permitir campos (entrelazado)")

    # FFmpeg / UDP consumer
    udp_enabled: bool = Field(default=True, title="Salida UDP/FFmpeg activa")
    udp_path: str = Field(
        default="udp://127.0.0.1:9710?pkt_size=1316",
        max_length=512,
        title="Destino UDP/stream",
    )
    video_codec: str = Field(default="libx264", max_length=64, title="Códec de vídeo")
    video_preset: str = Field(default="veryfast", max_length=32, title="Preset")
    video_tune: str = Field(default="zerolatency", max_length=32, title="Tune")
    video_bitrate: str = Field(default="8000k", max_length=16, title="Bitrate de vídeo")
    video_gop: int = Field(default=25, ge=1, le=600, title="GOP (keyframes)")
    pixel_format: str = Field(
        default="yuv420p", max_length=32, title="Formato de píxel"
    )
    audio_codec: str = Field(default="aac", max_length=32, title="Códec de audio")
    audio_bitrate: str = Field(default="192k", max_length=16, title="Bitrate de audio")
    audio_stereo_downmix: bool = Field(
        default=True, title="Mezcla estéreo real (5.1 → 2.0)"
    )
    ffmpeg_args_override: str = Field(
        default="",
        max_length=1024,
        title="Argumentos FFmpeg personalizados",
    )

    # Screen consumer
    screen_enabled: bool = Field(default=False, title="Ventana de vista previa")
    screen_windowed: bool = Field(default=True, title="En ventana")
    screen_always_on_top: bool = Field(default=False, title="Siempre encima")
    screen_borderless: bool = Field(default=False, title="Sin bordes")
    screen_stretch: Literal["none", "fill", "uniform", "uniform_to_fill"] = Field(
        default="fill", title="Escalado"
    )
    screen_device: int = Field(default=1, ge=1, le=16, title="Monitor")

    # Control / network
    amcp_port: int = Field(default=5250, ge=1024, le=65535, title="Puerto AMCP")
    osc_address: str = Field(default="127.0.0.1", max_length=128, title="Dirección OSC")
    osc_port: int = Field(default=5253, ge=1024, le=65535, title="Puerto OSC")
    lock_clear_phrase: str = Field(
        default="secret", max_length=64, title="Frase lock/clear"
    )

    @field_validator("video_mode")
    @classmethod
    def _validate_video_mode(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "video_mode")
        if cleaned not in VIDEO_MODES:
            raise ValueError(f"Modo de vídeo no soportado: {cleaned}")
        return cleaned

    @field_validator("ndi_name")
    @classmethod
    def _validate_ndi_name(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "ndi_name")
        return cleaned or "Nebula"

    @field_validator("udp_path")
    @classmethod
    def _validate_udp_path(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "udp_path")
        if cleaned and not _URL_SCHEME_RE.match(cleaned):
            raise ValueError(
                "El destino debe empezar por udp://, srt://, rtmp://, rtp://, "
                "tcp://, http:// o https://"
            )
        return cleaned

    @field_validator("video_codec", "audio_codec", "pixel_format")
    @classmethod
    def _validate_codec_token(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "codec")
        if not cleaned or not _SAFE_TOKEN_RE.match(cleaned):
            raise ValueError(f"Valor inválido: {cleaned!r}")
        return cleaned

    @field_validator("video_preset", "video_tune")
    @classmethod
    def _validate_optional_token(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "preset/tune")
        if cleaned and not _SAFE_TOKEN_RE.match(cleaned):
            raise ValueError(f"Valor inválido: {cleaned!r}")
        return cleaned

    @field_validator("video_bitrate", "audio_bitrate")
    @classmethod
    def _validate_bitrate(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "bitrate")
        if not _BITRATE_RE.match(cleaned):
            raise ValueError(f"Bitrate inválido (ej. 8000k, 192k, 4M): {cleaned}")
        return cleaned

    @field_validator("ffmpeg_args_override")
    @classmethod
    def _validate_ffmpeg_args_override(cls, value: str) -> str:
        return _reject_control_chars(value, "ffmpeg_args_override")

    @field_validator("osc_address")
    @classmethod
    def _validate_osc_address(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "osc_address")
        if not cleaned or not _HOST_RE.match(cleaned):
            raise ValueError(f"Dirección OSC inválida: {cleaned}")
        return cleaned

    @field_validator("lock_clear_phrase")
    @classmethod
    def _validate_lock_clear_phrase(cls, value: str) -> str:
        cleaned = _reject_control_chars(value, "lock_clear_phrase")
        return cleaned or "secret"


def build_ffmpeg_args(settings: CasparCGSettings) -> str:
    """Build the ``<args>`` string for CasparCG's FFmpeg consumer."""
    if settings.ffmpeg_args_override:
        return settings.ffmpeg_args_override
    parts = [
        "-format mpegts",
        f"-codec:v {settings.video_codec}",
    ]
    if settings.video_preset and settings.video_preset != "none":
        parts.append(f"-preset:v {settings.video_preset}")
    if settings.video_tune and settings.video_tune != "none":
        parts.append(f"-tune:v {settings.video_tune}")
    parts.extend(
        [
            f"-b:v {settings.video_bitrate}",
            f"-g:v {settings.video_gop}",
            f"-filter:v format={settings.pixel_format}",
            f"-codec:a {settings.audio_codec}",
            f"-b:a {settings.audio_bitrate}",
        ]
    )
    if settings.audio_stereo_downmix:
        parts.append("-filter:a aformat=channel_layouts=stereo")
    return " ".join(parts)


def resolve_data_dir() -> Path | None:
    """Return Nebula's root data directory when running from the Windows launcher."""
    if nebula.config.data_dir:
        candidate = Path(nebula.config.data_dir)
        if candidate.exists():
            return candidate
    if nebula.config.settings_dir:
        candidate = Path(nebula.config.settings_dir).parent
        if candidate.exists() and (
            (candidate / "casparcg").is_dir()
            or (candidate / "run.json").is_file()
            or (candidate / "config.json").is_file()
        ):
            return candidate
    return None


def ndi_runtime_available() -> bool:
    """Check whether the NDI runtime DLL is installed on this host."""
    candidates = [
        value
        for name, value in os.environ.items()
        if name.upper().startswith("NDI_RUNTIME_DIR") and value
    ]
    for variable in ("ProgramFiles", "ProgramFiles(x86)"):
        base = os.environ.get(variable)
        if base:
            candidates.append(str(Path(base) / "NDI"))
    for candidate in candidates:
        path = Path(candidate)
        if path.is_dir() and any(path.rglob("Processing.NDI.Lib.x64.dll")):
            return True
    return False


def caspar_paths(data_dir: Path) -> dict[str, str]:
    """Return the standard CasparCG directory paths for ``data_dir``."""
    base = data_dir / "casparcg"
    media_dir = data_dir / "storages" / "nebula_01" / "media.dir"
    if nebula.settings.get_storage(1) is not None:
        local = nebula.storages[1].local_path
        if local:
            media_dir = Path(local) / "media.dir"
    paths = {
        "media_path": media_dir,
        "log_path": data_dir / "logs" / "casparcg",
        "data_path": base / "data",
        "template_path": base / "template",
    }
    return {key: path.as_posix().rstrip("/") + "/" for key, path in paths.items()}


def render_caspar_config(
    settings: CasparCGSettings,
    paths: dict[str, str],
    *,
    ndi_available: bool,
) -> str:
    """Render a complete ``casparcg.config`` XML document."""
    consumers: list[str] = []
    if settings.ndi_enabled and ndi_available:
        allow_fields = "true" if settings.ndi_allow_fields else "false"
        consumers.extend(
            [
                "                <!-- vMix / OBS DistroAV (NDI Runtime) -->",
                "                <ndi>",
                f"                    <name>{xml_escape(settings.ndi_name)}</name>",
                f"                    <allow-fields>{allow_fields}</allow-fields>",
                "                </ndi>",
            ]
        )
    if settings.udp_enabled and settings.udp_path:
        ffmpeg_args = build_ffmpeg_args(settings)
        consumers.extend(
            [
                "                <!-- OBS Fuente multimedia: URL UDP -->",
                "                <ffmpeg>",
                f"                    <path>{xml_escape(settings.udp_path)}</path>",
                f"                    <args>{xml_escape(ffmpeg_args)}</args>",
                "                </ffmpeg>",
            ]
        )
    if settings.screen_enabled:
        windowed = "true" if settings.screen_windowed else "false"
        always_on_top = "true" if settings.screen_always_on_top else "false"
        borderless = "true" if settings.screen_borderless else "false"
        stretch = xml_escape(settings.screen_stretch)
        consumers.extend(
            [
                "                <!-- Vista previa en pantalla -->",
                "                <screen>",
                f"                    <device>{settings.screen_device}</device>",
                f"                    <windowed>{windowed}</windowed>",
                f"                    <always-on-top>{always_on_top}</always-on-top>",
                f"                    <borderless>{borderless}</borderless>",
                f"                    <stretch>{stretch}</stretch>",
                "                </screen>",
            ]
        )
    consumers_block = "\n".join(consumers)
    lock_phrase = xml_escape(settings.lock_clear_phrase)
    lines = [
        '<?xml version="1.0" encoding="utf-8"?>',
        "<!--",
        "  Generado por Nebula desde casparcg/settings.json.",
        "  Puedes editar estas propiedades desde el panel: Sistema → CasparCG.",
        "-->",
        "<configuration>",
        "    <paths>",
        f"        <media-path>{xml_escape(paths['media_path'])}</media-path>",
        f'        <log-path disable="false">{xml_escape(paths["log_path"])}</log-path>',
        f"        <data-path>{xml_escape(paths['data_path'])}</data-path>",
        f"        <template-path>{xml_escape(paths['template_path'])}</template-path>",
        "    </paths>",
        f"    <lock-clear-phrase>{lock_phrase}</lock-clear-phrase>",
        "    <channels>",
        "        <channel>",
        f"            <video-mode>{xml_escape(settings.video_mode)}</video-mode>",
        "            <consumers>",
    ]
    if consumers_block:
        lines.append(consumers_block)
    lines.extend(
        [
            "            </consumers>",
            "        </channel>",
            "    </channels>",
            "    <controllers>",
            "        <tcp>",
            f"            <port>{settings.amcp_port}</port>",
            "            <protocol>AMCP</protocol>",
            "        </tcp>",
            "    </controllers>",
            "    <osc>",
            "        <predefined-clients>",
            "            <predefined-client>",
            f"                <address>{xml_escape(settings.osc_address)}</address>",
            f"                <port>{settings.osc_port}</port>",
            "            </predefined-client>",
            "        </predefined-clients>",
            "    </osc>",
            "</configuration>",
            "",
        ]
    )
    return "\n".join(lines)


def settings_file(data_dir: Path) -> Path:
    return data_dir / "casparcg" / "settings.json"


def config_file(data_dir: Path) -> Path:
    return data_dir / "casparcg" / "casparcg.config"


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(text, encoding="utf-8")
    os.replace(temp, path)


def load_caspar_settings(data_dir: Path | None) -> CasparCGSettings:
    """Load settings from disk, falling back to defaults when missing or invalid."""
    if data_dir is None:
        return CasparCGSettings()
    path = settings_file(data_dir)
    if not path.exists():
        return CasparCGSettings()
    try:
        raw = json.loads(path.read_text(encoding="utf-8-sig"))
    except OSError, ValueError:
        nebula.log.warning(f"No se pudo leer {path}; usando valores por defecto")
        return CasparCGSettings()
    if not isinstance(raw, dict):
        return CasparCGSettings()
    try:
        return CasparCGSettings.model_validate(raw)
    except Exception:
        nebula.log.warning(
            f"Configuración inválida en {path}; usando valores por defecto"
        )
        return CasparCGSettings()


def save_caspar_settings(
    data_dir: Path,
    settings: CasparCGSettings,
    *,
    ndi_available: bool,
) -> tuple[Path, str]:
    """Persist ``settings.json`` and regenerate ``casparcg.config`` atomically."""
    base = data_dir / "casparcg"
    base.mkdir(parents=True, exist_ok=True)
    paths = caspar_paths(data_dir)
    for raw_path in paths.values():
        Path(raw_path).mkdir(parents=True, exist_ok=True)
    _atomic_write(
        settings_file(data_dir),
        json.dumps(settings.model_dump(), ensure_ascii=False, indent=2) + "\n",
    )
    xml = render_caspar_config(settings, paths, ndi_available=ndi_available)
    target = config_file(data_dir)
    _atomic_write(target, xml)
    return target, xml


def send_launcher_command(data_dir: Path, command: str) -> dict[str, Any] | None:
    """Send a control command to the Windows launcher via ``run.json``."""
    try:
        run = json.loads((data_dir / "run.json").read_text(encoding="utf-8"))
        port = int(run["port"])
        token = str(run["token"])
        with socket.create_connection(("127.0.0.1", port), timeout=5) as connection:
            payload = json.dumps({"token": token, "command": command}).encode("utf-8")
            connection.sendall(payload + b"\n")
            answer = connection.makefile("rb").readline()
        if not answer:
            return None
        data = json.loads(answer)
        return dict(data) if isinstance(data, dict) else None
    except OSError, ValueError, KeyError, TypeError:
        return None


def _recv_amcp_response(sock: socket.socket) -> str:
    data = b""
    while len(data) < _AMCP_MAX_BYTES:
        chunk = sock.recv(4096)
        if not chunk:
            break
        data += chunk
        header_end = data.find(b"\r\n")
        if header_end == -1:
            continue
        code = data[:3]
        if code == b"200":
            if b"\r\n\r\n" in data:
                break
        elif code == b"201":
            if data.count(b"\r\n") >= 2:
                break
        else:
            break
    return data.decode("utf-8", errors="replace").strip()


def amcp_query(
    host: str,
    port: int,
    command: str,
    *,
    timeout: float = _AMCP_TIMEOUT,
) -> str:
    """Send one AMCP command and return the raw response."""
    if _CONTROL_RE.search(command):
        raise ValueError("Comando AMCP inválido")
    with socket.create_connection((host, port), timeout=timeout) as sock:
        sock.settimeout(timeout)
        sock.sendall(f"{command}\r\n".encode())
        return _recv_amcp_response(sock)


def _parse_single_value(response: str) -> str | None:
    lines = [line.strip() for line in response.splitlines() if line.strip()]
    if len(lines) >= 2 and lines[0].startswith(("200", "201")):
        return lines[1]
    return None


def _parse_float(response: str, default: float) -> float:
    raw = _parse_single_value(response)
    if not raw:
        return default
    try:
        return float(raw.split()[0])
    except ValueError:
        return default


def _parse_fill(response: str) -> dict[str, float]:
    default = {"x": 0.0, "y": 0.0, "sx": 1.0, "sy": 1.0}
    raw = _parse_single_value(response)
    if not raw:
        return default
    parts = raw.split()
    if len(parts) < 4:
        return default
    try:
        return {
            "x": float(parts[0]),
            "y": float(parts[1]),
            "sx": float(parts[2]),
            "sy": float(parts[3]),
        }
    except ValueError:
        return default


def _parse_channel_info(xml_text: str) -> dict[str, Any]:
    """Extract video mode and active clip name from CasparCG ``INFO <ch>`` XML."""
    info: dict[str, Any] = {}
    start = xml_text.find("<")
    if start == -1:
        return info
    try:
        root = ET.fromstring(xml_text[start:])  # noqa: S314
    except ET.ParseError:
        return info
    video_mode = root.findtext(".//video-mode")
    if video_mode:
        info["video_mode"] = video_mode.strip()
    framerate = root.findtext(".//framerate")
    if framerate:
        info["framerate"] = framerate.strip()
    layers: list[dict[str, Any]] = []
    for layer_el in root.findall("./stage/layer/*"):
        layer_name = layer_el.tag
        idx = layer_name.removeprefix("layer_")
        clip = (
            layer_el.findtext("./foreground/file/name")
            or layer_el.findtext("./foreground/producer")
            or ""
        )
        if clip:
            layers.append({"layer": idx, "foreground": clip})
    if layers:
        info["layers"] = layers
    return info


def get_caspar_target(channel_id: int | None = None) -> tuple[str, int, int, int]:
    """Resolve ``(host, amcp_port, caspar_channel, caspar_layer)`` for a channel."""
    channel = None
    if channel_id is not None:
        channel = nebula.settings.get_playout_channel(channel_id)
    if channel is None:
        channel = next(
            (ch for ch in nebula.settings.playout_channels if ch.engine == "casparcg"),
            None,
        )
    cfg = channel.config if channel and isinstance(channel.config, dict) else {}
    host = str(cfg.get("caspar_host") or "127.0.0.1")
    port = int(cfg.get("caspar_port") or 5250)
    caspar_channel = int(cfg.get("caspar_channel") or 1)
    caspar_layer = int(cfg.get("caspar_feed_layer") or 10)
    return host, port, caspar_channel, caspar_layer


def probe_caspar(
    host: str,
    port: int,
    caspar_channel: int,
    caspar_layer: int,
) -> dict[str, Any]:
    """Query CasparCG live status and mixer values over AMCP."""
    result: dict[str, Any] = {
        "reachable": False,
        "version": None,
        "channel_info": {},
        "mixer": {
            "channel": caspar_channel,
            "layer": caspar_layer,
            "volume": 1.0,
            "opacity": 1.0,
            "brightness": 1.0,
            "contrast": 1.0,
            "saturation": 1.0,
            "fill": {"x": 0.0, "y": 0.0, "sx": 1.0, "sy": 1.0},
        },
        "error": None,
    }
    try:
        with socket.create_connection((host, port), timeout=_AMCP_TIMEOUT) as sock:
            sock.settimeout(_AMCP_TIMEOUT)

            def ask(cmd: str) -> str:
                sock.sendall(f"{cmd}\r\n".encode())
                return _recv_amcp_response(sock)

            version_resp = ask("VERSION")
            result["reachable"] = True
            result["version"] = _parse_single_value(version_resp)

            info_resp = ask(f"INFO {caspar_channel}")
            result["channel_info"] = _parse_channel_info(info_resp)

            target = f"{caspar_channel}-{caspar_layer}"
            result["mixer"] = {
                "channel": caspar_channel,
                "layer": caspar_layer,
                "volume": _parse_float(ask(f"MIXER {target} VOLUME"), 1.0),
                "opacity": _parse_float(ask(f"MIXER {target} OPACITY"), 1.0),
                "brightness": _parse_float(ask(f"MIXER {target} BRIGHTNESS"), 1.0),
                "contrast": _parse_float(ask(f"MIXER {target} CONTRAST"), 1.0),
                "saturation": _parse_float(ask(f"MIXER {target} SATURATION"), 1.0),
                "fill": _parse_fill(ask(f"MIXER {target} FILL")),
            }
    except OSError as exc:
        result["error"] = str(exc)
    return result


def _build_fill_command(target: str, fill: dict[str, float] | None) -> str:
    if not fill:
        raise ValueError("Faltan coordenadas de fill")
    x = float(fill.get("x", 0.0))
    y = float(fill.get("y", 0.0))
    sx = float(fill.get("sx", 1.0))
    sy = float(fill.get("sy", 1.0))
    if not (-2.0 <= x <= 2.0 and -2.0 <= y <= 2.0):
        raise ValueError("x e y deben estar entre -2 y 2")
    if not (0.05 <= sx <= 4.0 and 0.05 <= sy <= 4.0):
        raise ValueError("sx y sy deben estar entre 0.05 y 4")
    return f"MIXER {target} FILL {x:.4f} {y:.4f} {sx:.4f} {sy:.4f}"


def build_mixer_command(
    caspar_channel: int,
    caspar_layer: int,
    command: str,
    value: float | None = None,
    fill: dict[str, float] | None = None,
) -> str:
    """Build a strictly validated AMCP mixer or layer command."""
    target = f"{caspar_channel}-{caspar_layer}"
    if command in ("volume", "brightness", "contrast", "saturation"):
        if value is None or not (0.0 <= value <= 2.0):
            raise ValueError(f"{command} debe estar entre 0 y 2")
        return f"MIXER {target} {command.upper()} {value:.3f}"
    if command == "opacity":
        if value is None or not (0.0 <= value <= 1.0):
            raise ValueError("opacity debe estar entre 0 y 1")
        return f"MIXER {target} OPACITY {value:.3f}"
    if command == "fill":
        return _build_fill_command(target, fill)
    if command == "reset_mixer":
        return f"MIXER {target} CLEAR"
    if command == "clear_layer":
        return f"CLEAR {target}"
    raise ValueError(f"Operación de mezclador no soportada: {command}")


def generate_token_safe() -> str:
    return secrets.token_hex(8)
