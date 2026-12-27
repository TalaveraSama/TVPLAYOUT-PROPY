"""Unit tests for CasparCG settings, XML generation, AMCP mixer and API RBAC."""

from __future__ import annotations

import importlib.util
import socket
import sys
import threading
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from pydantic import ValidationError

import nebula
from api.casparcg import CasparCGControl
from api.casparcg._models import CasparCGRequest
from nebula.helpers.casparcg import (
    CasparCGSettings,
    _parse_channel_info,
    build_ffmpeg_args,
    build_mixer_command,
    caspar_paths,
    config_file,
    load_caspar_settings,
    probe_caspar,
    render_caspar_config,
    save_caspar_settings,
)

VIEWER = nebula.User(meta={"id": 10, "login": "viewer", "can/scheduler_view": True})
MCR_USER = nebula.User(meta={"id": 11, "login": "operator", "can/mcr": True})


def _load_supervisor_module():
    launcher_dir = Path(__file__).resolve().parents[3] / "windows" / "launcher"
    if str(launcher_dir) not in sys.path:
        sys.path.insert(0, str(launcher_dir))
    spec = importlib.util.spec_from_file_location(
        "nebula_win_supervisor_test", launcher_dir / "supervisor.py"
    )
    assert spec is not None
    assert spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_default_ffmpeg_args_match_production_config() -> None:
    expected = (
        "-format mpegts -codec:v libx264 -preset:v veryfast "
        "-tune:v zerolatency -b:v 8000k -g:v 25 "
        "-filter:v format=yuv420p -codec:a aac -b:a 192k "
        "-filter:a aformat=channel_layouts=stereo"
    )
    assert build_ffmpeg_args(CasparCGSettings()) == expected


def test_ffmpeg_args_override_and_optional_flags() -> None:
    settings = CasparCGSettings(
        video_codec="h264_nvenc",
        video_preset="none",
        video_tune="none",
        audio_stereo_downmix=False,
    )
    args = build_ffmpeg_args(settings)
    assert "-preset:v" not in args
    assert "-tune:v" not in args
    assert "aformat=channel_layouts=stereo" not in args
    assert "-codec:v h264_nvenc" in args

    custom = CasparCGSettings(ffmpeg_args_override="-format mpegts -codec:v copy")
    assert build_ffmpeg_args(custom) == "-format mpegts -codec:v copy"


def test_render_caspar_config_xml_and_escaping(tmp_path: Path) -> None:
    settings = CasparCGSettings(
        video_mode="1080p5994",
        ndi_enabled=True,
        ndi_name="Nebula & <Main>",
        ndi_allow_fields=True,
        udp_enabled=True,
        udp_path="udp://127.0.0.1:9710?pkt_size=1316&buffer_size=65536",
        screen_enabled=True,
        screen_windowed=False,
        screen_always_on_top=True,
        screen_borderless=True,
        screen_stretch="uniform",
        screen_device=2,
        amcp_port=5260,
        osc_address="127.0.0.1",
        osc_port=5263,
        lock_clear_phrase="top&secret",
    )
    xml_text = render_caspar_config(
        settings, caspar_paths(tmp_path), ndi_available=True
    )
    root = ET.fromstring(xml_text)  # noqa: S314
    assert root.findtext("./channels/channel/video-mode") == "1080p5994"
    assert root.findtext("./channels/channel/consumers/ndi/name") == "Nebula & <Main>"
    assert root.findtext("./channels/channel/consumers/ndi/allow-fields") == "true"
    assert (
        root.findtext("./channels/channel/consumers/ffmpeg/path")
        == "udp://127.0.0.1:9710?pkt_size=1316&buffer_size=65536"
    )
    assert root.findtext("./channels/channel/consumers/screen/device") == "2"
    assert root.findtext("./channels/channel/consumers/screen/windowed") == "false"
    assert root.findtext("./channels/channel/consumers/screen/stretch") == "uniform"
    assert root.findtext("./controllers/tcp/port") == "5260"
    assert root.findtext("./osc/predefined-clients/predefined-client/port") == "5263"
    assert root.findtext("./lock-clear-phrase") == "top&secret"

    # Without NDI runtime, the <ndi> consumer must be omitted.
    xml_no_ndi = render_caspar_config(
        settings, caspar_paths(tmp_path), ndi_available=False
    )
    assert (
        ET.fromstring(xml_no_ndi).find("./channels/channel/consumers/ndi") is None  # noqa: S314
    )


def test_supervisor_and_backend_generate_identical_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    supervisor_mod = _load_supervisor_module()
    settings = CasparCGSettings(
        video_mode="1080p3000",
        ndi_enabled=True,
        ndi_name="Canal Principal",
        udp_enabled=True,
        video_bitrate="6000k",
        screen_enabled=True,
        screen_device=2,
        amcp_port=5255,
    )
    _, backend_xml = save_caspar_settings(tmp_path, settings, ndi_available=True)

    launcher = supervisor_mod.Nebula(tmp_path)
    monkeypatch.setattr(launcher, "_ndi_runtime_available", lambda: True)
    sup_config = launcher._write_caspar_config()  # noqa: SLF001
    assert sup_config == config_file(tmp_path)
    assert sup_config.read_text(encoding="utf-8") == backend_xml


def test_settings_validation_rejects_bad_values() -> None:
    with pytest.raises(ValidationError):
        CasparCGSettings(video_mode="9999p120")
    with pytest.raises(ValidationError):
        CasparCGSettings(video_bitrate="fast")
    with pytest.raises(ValidationError):
        CasparCGSettings(udp_path="file:///etc/passwd")
    with pytest.raises(ValidationError):
        CasparCGSettings(amcp_port=80)
    with pytest.raises(ValidationError):
        CasparCGSettings(ndi_name="bad\nname")
    with pytest.raises(ValidationError):
        CasparCGSettings(ffmpeg_args_override="-format mpegts\r\nBAD")


def test_settings_roundtrip_and_fallback(tmp_path: Path) -> None:
    assert load_caspar_settings(tmp_path) == CasparCGSettings()
    custom = CasparCGSettings(video_mode="720p5994", video_bitrate="4500k")
    save_caspar_settings(tmp_path, custom, ndi_available=False)
    assert load_caspar_settings(tmp_path) == custom

    # Corrupted file falls back safely to defaults.
    (tmp_path / "casparcg" / "settings.json").write_text("{broken", encoding="utf-8")
    assert load_caspar_settings(tmp_path) == CasparCGSettings()


def test_mixer_command_builder() -> None:
    assert build_mixer_command(1, 10, "volume", value=0.75) == "MIXER 1-10 VOLUME 0.750"
    assert (
        build_mixer_command(1, 10, "opacity", value=0.5) == "MIXER 1-10 OPACITY 0.500"
    )
    assert (
        build_mixer_command(
            1, 10, "fill", fill={"x": 0.1, "y": -0.2, "sx": 0.8, "sy": 0.8}
        )
        == "MIXER 1-10 FILL 0.1000 -0.2000 0.8000 0.8000"
    )
    assert build_mixer_command(1, 10, "reset_mixer") == "MIXER 1-10 CLEAR"
    assert build_mixer_command(1, 10, "clear_layer") == "CLEAR 1-10"

    with pytest.raises(ValueError, match="entre 0 y 2"):
        build_mixer_command(1, 10, "volume", value=5.0)
    with pytest.raises(ValueError, match="entre 0 y 1"):
        build_mixer_command(1, 10, "opacity", value=1.5)
    with pytest.raises(ValueError, match="soportada"):
        build_mixer_command(1, 10, "PLAY 1-10 evil")


def test_parse_channel_info_xml() -> None:
    sample = (
        "201 INFO OK\r\n"
        "<channel><video-mode>1080p2500</video-mode>"
        "<framerate>25</framerate>"
        "<stage><layer><layer_10>"
        "<foreground><file><name>movies/test.mp4</name></file></foreground>"
        "</layer_10></layer></stage></channel>\r\n"
    )
    parsed = _parse_channel_info(sample)
    assert parsed["video_mode"] == "1080p2500"
    assert parsed["framerate"] == "25"
    assert parsed["layers"] == [{"layer": "10", "foreground": "movies/test.mp4"}]


def test_probe_caspar_against_fake_amcp() -> None:
    server = socket.create_server(("127.0.0.1", 0))
    port = server.getsockname()[1]

    def serve() -> None:
        conn, _ = server.accept()
        with conn, conn.makefile("rb") as lines:
            for raw in lines:
                cmd = raw.decode("utf-8").strip()
                if cmd == "VERSION":
                    conn.sendall(b"201 VERSION OK\r\n2.5.1 Stable\r\n")
                elif cmd == "INFO 1":
                    conn.sendall(
                        b"201 INFO OK\r\n"
                        b"<channel><video-mode>1080p2500</video-mode></channel>\r\n"
                    )
                elif cmd == "MIXER 1-10 VOLUME":
                    conn.sendall(b"201 MIXER OK\r\n0.85\r\n")
                elif cmd == "MIXER 1-10 FILL":
                    conn.sendall(b"201 MIXER OK\r\n0.0 0.0 1.0 1.0\r\n")
                else:
                    conn.sendall(b"201 MIXER OK\r\n1.0\r\n")
        server.close()

    thread = threading.Thread(target=serve, daemon=True)
    thread.start()

    result = probe_caspar("127.0.0.1", port, 1, 10)
    thread.join(timeout=2)
    assert result["reachable"] is True
    assert result["version"] == "2.5.1 Stable"
    assert result["channel_info"]["video_mode"] == "1080p2500"
    assert result["mixer"]["volume"] == pytest.approx(0.85)
    assert result["mixer"]["fill"] == {"x": 0.0, "y": 0.0, "sx": 1.0, "sy": 1.0}


@pytest.mark.asyncio
async def test_api_permissions() -> None:
    endpoint = CasparCGControl()
    with pytest.raises(nebula.ForbiddenException):
        await endpoint.handle(request=CasparCGRequest(action="status"), user=VIEWER)
    with pytest.raises(nebula.ForbiddenException):
        await endpoint.handle(
            request=CasparCGRequest(action="save", settings=CasparCGSettings()),
            user=MCR_USER,
        )
    with pytest.raises(nebula.ForbiddenException):
        await endpoint.handle(request=CasparCGRequest(action="restart"), user=MCR_USER)
