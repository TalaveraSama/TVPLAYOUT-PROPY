"""Background scheduler that plays periodic overlay commercials in CasparCG."""

from __future__ import annotations

import asyncio
import contextlib
import time

import nebula
from nebula.helpers.casparcg import amcp_query, get_caspar_target
from nebula.helpers.casparcg_overlay import (
    OverlayAdSettings,
    OverlayClip,
    build_overlay_commands,
    is_layer_playing,
    load_overlay_clips,
    load_overlay_settings,
    pick_next_clip,
    save_overlay_settings,
    send_overlay_commands,
)
from server.background import BackgroundTask


class OverlayAdTask(BackgroundTask):
    """Triggers an overlay ad from the commercials folder every N minutes."""

    def __init__(self) -> None:
        super().__init__()
        self._clear_task: asyncio.Task[None] | None = None

    async def run(self) -> None:
        await asyncio.sleep(10)
        while True:
            try:
                await self.tick()
            except Exception:
                nebula.log.traceback("Overlay ad tick failed")
            await asyncio.sleep(10)

    async def shutdown(self) -> None:
        self._cancel_clear()
        await super().shutdown()

    def _cancel_clear(self) -> None:
        if self._clear_task is not None and not self._clear_task.done():
            self._clear_task.cancel()
        self._clear_task = None

    def _schedule_clear(
        self,
        host: str,
        port: int,
        channel: int,
        layer: int,
        delay: float,
    ) -> None:
        self._cancel_clear()

        async def _clear_later() -> None:
            try:
                await asyncio.sleep(max(1.0, delay))
                await asyncio.to_thread(
                    amcp_query, host, port, f"CLEAR {channel}-{layer}"
                )
            except asyncio.CancelledError:
                return
            except Exception:
                nebula.log.warning(
                    f"Overlay ad: no se pudo limpiar la capa {channel}-{layer}"
                )

        self._clear_task = asyncio.create_task(_clear_later())

    async def tick(self) -> None:
        settings = load_overlay_settings()
        if not settings.enabled or not settings.folder_id:
            return
        now = time.time()
        interval_sec = settings.interval_minutes * 60
        if settings.last_played_at and (now - settings.last_played_at) < interval_sec:
            return
        with contextlib.suppress(Exception):
            await self.play_next(settings=settings, force=False)

    async def play_next(
        self,
        *,
        settings: OverlayAdSettings | None = None,
        force: bool = True,
    ) -> OverlayClip:
        cfg = settings if settings is not None else load_overlay_settings()
        if not cfg.folder_id:
            raise ValueError("Elige una carpeta de comerciales para el overlay.")

        host, port, default_ch, feed_layer = get_caspar_target()
        channel = cfg.channel or default_ch
        if cfg.layer == feed_layer:
            raise ValueError(
                f"La capa del overlay ({cfg.layer}) no puede ser la misma capa "
                f"principal ({feed_layer})."
            )

        if not force and cfg.only_when_on_air:
            info_xml = await asyncio.to_thread(
                amcp_query, host, port, f"INFO {channel}"
            )
            if not is_layer_playing(info_xml, feed_layer):
                return OverlayClip(id=0, title="", clip="", duration=0.0)

        clips = await load_overlay_clips(cfg.folder_id)
        clip, next_cursor = pick_next_clip(clips, cfg.cursor, shuffle=cfg.shuffle)

        fps = 25.0
        for ch in nebula.settings.playout_channels:
            if ch.engine == "casparcg" and ch.config.get("caspar_channel") == channel:
                fps = float(ch.fps)
                break

        commands = build_overlay_commands(cfg, clip.clip, fps=fps)
        await asyncio.to_thread(send_overlay_commands, host, port, commands)

        cfg.cursor = next_cursor
        cfg.last_played_at = time.time()
        cfg.last_played_title = clip.title
        save_overlay_settings(cfg)

        play_duration = (
            min(clip.duration, float(cfg.max_duration_sec))
            if cfg.max_duration_sec > 0
            else clip.duration
        )
        self._schedule_clear(host, port, channel, cfg.layer, play_duration + 0.5)
        nebula.log.info(
            f"Overlay ad: '{clip.title}' en {channel}-{cfg.layer} "
            f"({play_duration:.1f}s)"
        )
        return clip

    async def clear_now(self, settings: OverlayAdSettings | None = None) -> None:
        cfg = settings if settings is not None else load_overlay_settings()
        host, port, default_ch, _ = get_caspar_target()
        channel = cfg.channel or default_ch
        self._cancel_clear()
        reply = await asyncio.to_thread(
            amcp_query, host, port, f"CLEAR {channel}-{cfg.layer}"
        )
        if reply and reply[0] in ("4", "5"):
            raise RuntimeError(f"CasparCG rechazó CLEAR: {reply}")


overlay_ad_task = OverlayAdTask()
