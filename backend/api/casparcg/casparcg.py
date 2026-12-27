from __future__ import annotations

import time

import nebula
from nebula.helpers.casparcg import (
    AUDIO_CODECS,
    PIXEL_FORMATS,
    SCREEN_STRETCHES,
    VIDEO_CODECS,
    VIDEO_MODES,
    VIDEO_PRESETS,
    VIDEO_TUNES,
    CasparCGSettings,
    amcp_query,
    build_mixer_command,
    caspar_paths,
    config_file,
    get_caspar_target,
    load_caspar_settings,
    ndi_runtime_available,
    probe_caspar,
    render_caspar_config,
    resolve_data_dir,
    save_caspar_settings,
    send_launcher_command,
)
from nebula.helpers.casparcg_overlay import (
    guess_default_commercials_folder,
    load_overlay_settings,
    save_overlay_settings,
)
from server.dependencies import CurrentUser
from server.overlay_ad_task import overlay_ad_task
from server.request import APIRequest

from ._models import (
    CasparCGChannelSummary,
    CasparCGFolderSummary,
    CasparCGRequest,
    CasparCGResponse,
)


def _channel_summaries() -> list[CasparCGChannelSummary]:
    result: list[CasparCGChannelSummary] = []
    for channel in nebula.settings.playout_channels:
        if channel.engine != "casparcg":
            continue
        cfg = channel.config if isinstance(channel.config, dict) else {}
        result.append(
            CasparCGChannelSummary(
                id=channel.id,
                name=channel.name,
                fps=float(channel.fps),
                caspar_host=str(cfg.get("caspar_host") or "127.0.0.1"),
                caspar_port=int(cfg.get("caspar_port") or 5250),
                caspar_channel=int(cfg.get("caspar_channel") or 1),
                caspar_feed_layer=int(cfg.get("caspar_feed_layer") or 10),
            )
        )
    return result


class CasparCGControl(APIRequest):
    """Inspect and edit CasparCG configuration, status and live AMCP mixer."""

    name = "casparcg"
    title = "CasparCG configuration"
    category = "Playout"

    async def handle(  # noqa: C901, PLR0912, PLR0915
        self,
        request: CasparCGRequest,
        user: CurrentUser,
    ) -> CasparCGResponse:
        can_edit = bool(user.is_admin or user.can("service_control", anyval=True))
        can_control_mixer = bool(
            user.is_admin
            or user.can("mcr", request.id_channel or True)
            or user.can("mcr", anyval=True)
        )

        if not (can_edit or can_control_mixer):
            raise nebula.ForbiddenException(
                "No tienes permisos para ver o controlar CasparCG"
            )

        data_dir = resolve_data_dir()
        ndi_available = ndi_runtime_available()
        message: str | None = None
        restart_triggered = False
        host, port, default_ch, default_layer = get_caspar_target(request.id_channel)

        if request.action == "save":
            if not can_edit:
                raise nebula.ForbiddenException(
                    "No tienes permisos para modificar la configuración de CasparCG"
                )
            if data_dir is None:
                raise nebula.BadRequestException(
                    "No se encontró la carpeta de datos de Nebula para guardar "
                    "la configuración de CasparCG."
                )
            if request.settings is None:
                raise nebula.BadRequestException("Faltan las propiedades de CasparCG")
            if request.settings.udp_enabled and not request.settings.udp_path:
                raise nebula.BadRequestException(
                    "Indica una URL de destino para la salida UDP/FFmpeg o desactívala."
                )
            save_caspar_settings(
                data_dir, request.settings, ndi_available=ndi_available
            )
            message = "Configuración guardada en casparcg.config."
            if request.restart:
                reply = send_launcher_command(data_dir, "restart_caspar")
                if reply is not None:
                    restart_triggered = True
                    message = "Configuración guardada. Reiniciando CasparCG…"
                else:
                    message = (
                        "Configuración guardada, pero el lanzador de Nebula no "
                        "respondió. Reinicia CasparCG manualmente para aplicarla."
                    )

        elif request.action == "reset":
            if not can_edit:
                raise nebula.ForbiddenException(
                    "No tienes permisos para restaurar la configuración de CasparCG"
                )
            if data_dir is None:
                raise nebula.BadRequestException(
                    "No se encontró la carpeta de datos de Nebula."
                )
            save_caspar_settings(
                data_dir, CasparCGSettings(), ndi_available=ndi_available
            )
            message = "Propiedades restauradas a los valores por defecto."

        elif request.action == "restart":
            if not can_edit:
                raise nebula.ForbiddenException(
                    "No tienes permisos para reiniciar CasparCG"
                )
            if data_dir is None:
                raise nebula.BadRequestException(
                    "El reinicio directo requiere el lanzador de Nebula para Windows."
                )
            reply = send_launcher_command(data_dir, "restart_caspar")
            if reply is None:
                raise nebula.NebulaException(
                    "No se pudo contactar con el lanzador de Nebula (run.json)."
                )
            restart_triggered = True
            message = "Reiniciando el motor CasparCG…"

        elif request.action == "mixer":
            if not can_control_mixer:
                raise nebula.ForbiddenException(
                    "No tienes permisos MCR para controlar el mezclador en vivo"
                )
            if request.mixer is None:
                raise nebula.BadRequestException("Falta el comando de mezclador")
            target_ch = (
                request.mixer.channel
                if request.mixer.channel is not None
                else default_ch
            )
            target_layer = (
                request.mixer.layer
                if request.mixer.layer is not None
                else default_layer
            )
            fill_dict = request.mixer.fill.model_dump() if request.mixer.fill else None
            try:
                amcp_cmd = build_mixer_command(
                    target_ch,
                    target_layer,
                    request.mixer.command,
                    value=request.mixer.value,
                    fill=fill_dict,
                )
            except ValueError as exc:
                raise nebula.BadRequestException(str(exc)) from exc
            try:
                reply_text = amcp_query(host, port, amcp_cmd)
            except OSError as exc:
                raise nebula.NebulaException(
                    f"CasparCG no responde en {host}:{port}: {exc}"
                ) from exc
            if reply_text and reply_text[0] in ("4", "5"):
                raise nebula.NebulaException(
                    f"CasparCG rechazó el comando: {reply_text}"
                )
            default_ch = target_ch
            default_layer = target_layer
            message = f"Comando aplicado: {amcp_cmd}"

        elif request.action == "overlay_save":
            if not (can_edit or can_control_mixer):
                raise nebula.ForbiddenException(
                    "No tienes permisos para configurar anuncios superpuestos"
                )
            if request.overlay is None:
                raise nebula.BadRequestException("Falta la configuración del overlay")
            if request.overlay.enabled and request.overlay.folder_id is None:
                raise nebula.BadRequestException(
                    "Selecciona una carpeta de comerciales para activar el overlay."
                )
            if request.overlay.layer == default_layer:
                raise nebula.BadRequestException(
                    f"La capa del overlay no puede coincidir con la capa principal "
                    f"({default_layer})."
                )
            existing = load_overlay_settings(data_dir)
            updated = request.overlay.model_copy(
                update={
                    "cursor": existing.cursor,
                    "last_played_at": existing.last_played_at,
                    "last_played_title": existing.last_played_title,
                }
            )
            save_overlay_settings(updated, data_dir)
            message = "Configuración de anuncios superpuestos guardada."

        elif request.action == "overlay_play_now":
            if not can_control_mixer:
                raise nebula.ForbiddenException(
                    "No tienes permisos MCR para disparar anuncios superpuestos"
                )
            override = request.overlay
            if override is not None:
                existing = load_overlay_settings(data_dir)
                override = override.model_copy(
                    update={
                        "cursor": existing.cursor,
                        "last_played_at": existing.last_played_at,
                        "last_played_title": existing.last_played_title,
                    }
                )
            try:
                clip = await overlay_ad_task.play_next(settings=override, force=True)
            except ValueError as exc:
                raise nebula.BadRequestException(str(exc)) from exc
            except Exception as exc:
                raise nebula.NebulaException(
                    f"No se pudo reproducir el anuncio superpuesto: {exc}"
                ) from exc
            message = f"Anuncio en capa superpuesta: {clip.title}"

        elif request.action == "overlay_clear":
            if not can_control_mixer:
                raise nebula.ForbiddenException(
                    "No tienes permisos MCR para limpiar la capa superpuesta"
                )
            try:
                await overlay_ad_task.clear_now(settings=request.overlay)
            except Exception as exc:
                raise nebula.NebulaException(
                    f"No se pudo limpiar la capa superpuesta: {exc}"
                ) from exc
            message = "Capa superpuesta limpiada."

        settings = load_caspar_settings(data_dir)
        overlay = load_overlay_settings(data_dir)
        if overlay.folder_id is None:
            guessed = guess_default_commercials_folder()
            if guessed is not None:
                overlay = overlay.model_copy(update={"folder_id": guessed})
        overlay_next_in_sec: int | None = None
        if overlay.enabled and overlay.folder_id:
            if overlay.last_played_at <= 0:
                overlay_next_in_sec = 0
            else:
                remaining = int(
                    overlay.interval_minutes * 60
                    - (time.time() - overlay.last_played_at)
                )
                overlay_next_in_sec = max(0, remaining)
        folders = [
            CasparCGFolderSummary(id=int(folder.id), name=folder.name)
            for folder in nebula.settings.folders
        ]
        defaults = CasparCGSettings()
        paths = caspar_paths(data_dir) if data_dir is not None else {}
        xml = (
            render_caspar_config(settings, paths, ndi_available=ndi_available)
            if paths
            else ""
        )

        supervisor_status = "external"
        caspar_error: str | None = None
        if data_dir is not None:
            launcher_state = send_launcher_command(data_dir, "status")
            if launcher_state is not None:
                status_map = launcher_state.get("status")
                if isinstance(status_map, dict):
                    supervisor_status = str(status_map.get("caspar") or "unknown")
                raw_error = launcher_state.get("caspar_error")
                if raw_error:
                    caspar_error = str(raw_error)

        probe_port = port
        probe = probe_caspar(host, probe_port, default_ch, default_layer)
        if supervisor_status == "external" and probe["reachable"]:
            supervisor_status = "running"

        return CasparCGResponse(
            settings=settings,
            defaults=defaults,
            video_modes=list(VIDEO_MODES),
            video_codecs=list(VIDEO_CODECS),
            video_presets=list(VIDEO_PRESETS),
            video_tunes=list(VIDEO_TUNES),
            pixel_formats=list(PIXEL_FORMATS),
            audio_codecs=list(AUDIO_CODECS),
            screen_stretches=list(SCREEN_STRETCHES),
            managed=data_dir is not None,
            supervisor_status=supervisor_status,
            caspar_error=caspar_error,
            ndi_available=ndi_available,
            reachable=bool(probe["reachable"]),
            version=probe["version"],
            channel_info=probe["channel_info"],
            mixer=probe["mixer"],
            amcp_error=probe["error"],
            paths=paths,
            config_path=str(config_file(data_dir)) if data_dir is not None else None,
            config_xml=xml,
            channels=_channel_summaries(),
            folders=folders,
            overlay=overlay,
            overlay_next_in_sec=overlay_next_in_sec,
            can_edit=can_edit,
            can_control_mixer=can_control_mixer,
            message=message,
            restart_triggered=restart_triggered,
        )
