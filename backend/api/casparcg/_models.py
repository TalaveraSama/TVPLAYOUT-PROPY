from typing import Annotated, Any, Literal

from pydantic import Field

from nebula.helpers.casparcg import CasparCGSettings
from nebula.helpers.casparcg_overlay import OverlayAdSettings
from server.models import APIModel


class MixerFillPayload(APIModel):
    x: Annotated[float, Field(ge=-2.0, le=2.0)] = 0.0
    y: Annotated[float, Field(ge=-2.0, le=2.0)] = 0.0
    sx: Annotated[float, Field(ge=0.05, le=4.0)] = 1.0
    sy: Annotated[float, Field(ge=0.05, le=4.0)] = 1.0


class MixerPayload(APIModel):
    command: Literal[
        "volume",
        "opacity",
        "brightness",
        "contrast",
        "saturation",
        "fill",
        "reset_mixer",
        "clear_layer",
    ]
    channel: Annotated[int | None, Field(ge=1, le=32)] = None
    layer: Annotated[int | None, Field(ge=0, le=9999)] = None
    value: Annotated[float | None, Field(ge=0.0, le=2.0)] = None
    fill: MixerFillPayload | None = None


class CasparCGFolderSummary(APIModel):
    id: int
    name: str


class CasparCGRequest(APIModel):
    action: Literal[
        "status",
        "save",
        "reset",
        "restart",
        "mixer",
        "overlay_save",
        "overlay_play_now",
        "overlay_clear",
    ] = "status"
    id_channel: Annotated[int | None, Field(ge=1)] = None
    settings: CasparCGSettings | None = None
    overlay: OverlayAdSettings | None = None
    restart: bool = False
    mixer: MixerPayload | None = None


class CasparCGChannelSummary(APIModel):
    id: int
    name: str
    fps: float
    caspar_host: str
    caspar_port: int
    caspar_channel: int
    caspar_feed_layer: int


class CasparCGResponse(APIModel):
    settings: CasparCGSettings
    defaults: CasparCGSettings
    video_modes: list[str]
    video_codecs: list[str]
    video_presets: list[str]
    video_tunes: list[str]
    pixel_formats: list[str]
    audio_codecs: list[str]
    screen_stretches: list[str]
    managed: bool
    supervisor_status: str
    caspar_error: str | None = None
    ndi_available: bool
    reachable: bool
    version: str | None = None
    channel_info: dict[str, Any] = Field(default_factory=dict)
    mixer: dict[str, Any] = Field(default_factory=dict)
    amcp_error: str | None = None
    paths: dict[str, str] = Field(default_factory=dict)
    config_path: str | None = None
    config_xml: str = ""
    channels: list[CasparCGChannelSummary] = Field(default_factory=list)
    folders: list[CasparCGFolderSummary] = Field(default_factory=list)
    overlay: OverlayAdSettings = Field(default_factory=OverlayAdSettings)
    overlay_next_in_sec: int | None = None
    can_edit: bool = False
    can_control_mixer: bool = False
    message: str | None = None
    restart_triggered: bool = False
