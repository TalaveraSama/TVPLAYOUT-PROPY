from __future__ import annotations

import secrets
import time
from datetime import datetime

import nebula
from api.scheduler._utils import delete_events
from nebula.helpers.auto_schedule import (
    create_events_for_plan,
    delete_state,
    load_ready_assets,
    load_series_assets,
    save_state,
)
from nebula.helpers.auto_schedule_planner import build_schedule, order_assets
from nebula.helpers.scheduling import parse_rundown_date
from server.dependencies import CurrentUser
from server.request import APIRequest

from ._models import AutoScheduleRequest, AutoScheduleResponse


class AutoSchedule(APIRequest):
    """Fill a date range with a 24/7 schedule of movies (or series) and ads.

    Every block is one movie/episode followed by N commercials. Blocks are
    back to back, so the playout advances from one to the next automatically.
    In ``series`` mode the episodes are ordered by serie/season/episode.
    Set ``auto_extend`` to keep the schedule topped up around the clock.
    """

    name = "auto-schedule"
    title = "Auto-schedule 24/7"
    category = "Scheduling"

    async def handle(  # noqa: C901, PLR0912, PLR0915
        self,
        request: AutoScheduleRequest,
        user: CurrentUser,
    ) -> AutoScheduleResponse:
        if not user.can("scheduler_edit", request.id_channel):
            raise nebula.ForbiddenException(
                "You are not allowed to edit the schedule of this channel"
            )

        channel = nebula.settings.get_playout_channel(request.id_channel)
        if channel is None:
            raise nebula.BadRequestException(f"No such channel {request.id_channel}")

        movies_folder = nebula.settings.get_folder(request.movies_folder)
        if movies_folder is None:
            raise nebula.BadRequestException(
                f"Folder {request.movies_folder} does not exist"
            )

        if request.mode == "series":
            movies = await load_series_assets(request.movies_folder)
            if not movies:
                raise nebula.BadRequestException(
                    "No hay episodios listos para emitir en la carpeta "
                    f"«{movies_folder.name}». Los episodios tienen que estar "
                    "Online y tener el campo «Serie» "
                    "(y Season/Episode para ordenarlos). Los proxies no son "
                    "necesarios para crear la parrilla ni para emitir."
                )
        else:
            movies = await load_ready_assets(request.movies_folder)
            if not movies:
                raise nebula.BadRequestException(
                    "No hay películas listas para emitir en la carpeta "
                    f"«{movies_folder.name}». Las películas tienen que estar "
                    "en estado Online. Los proxies NO son necesarios para crear "
                    "la parrilla ni para emitir. Si antes estaban Online y ahora "
                    "no, comprueba que la carpeta o el almacenamiento de red esté "
                    "conectado; espera a que meta las vuelva a marcar Online o "
                    "elige otra carpeta."
                )

        use_midroll = (
            request.midroll_interval_minutes > 0 and request.midroll_commercials > 0
        )
        commercials = []
        if request.commercials_per_movie or use_midroll:
            if request.commercials_folder is None:
                raise nebula.BadRequestException(
                    "Elige una carpeta de comerciales o desactiva la tanda y el corte "
                    "comercial"
                )
            ads_folder = nebula.settings.get_folder(request.commercials_folder)
            if ads_folder is None:
                raise nebula.BadRequestException(
                    f"Folder {request.commercials_folder} does not exist"
                )
            commercials = await load_ready_assets(request.commercials_folder)
            if not commercials:
                raise nebula.BadRequestException(
                    "No hay comerciales listos para emitir en la carpeta "
                    f"«{ads_folder.name}». Espera a que estén Online o desactiva "
                    "los comerciales."
                )

        now = time.time()
        date = request.date or datetime.now().strftime("%Y-%m-%d")  # noqa: DTZ005
        day_start = parse_rundown_date(date, channel)
        # A date in the past would put events over already aired programming.
        # Start with the next minute instead.
        start = day_start if day_start > now else int(now // 60 + 1) * 60
        end = start + request.days * 86400

        rows = await nebula.db.fetch(
            """
            SELECT id FROM events
            WHERE id_channel = $1 AND start >= $2 AND start < $3
            ORDER BY start
            """,
            channel.id,
            start,
            end,
        )
        existing = [int(row["id"]) for row in rows]
        if existing and not request.replace:
            raise nebula.ConflictException(
                f"Ya hay {len(existing)} eventos programados en ese rango. "
                "Activa «sustituir» para rehacerlos o elige otra fecha."
            )

        seed = secrets.randbelow(2**31)
        # En modo series el orden lo pone la consulta: serie, temporada y episodio.
        shuffle = request.shuffle and request.mode == "movies"
        movie_order = (
            movies
            if request.mode == "series"
            else order_assets(movies, shuffle=shuffle, seed=seed)
        )
        ad_order = order_assets(commercials, shuffle=shuffle, seed=seed + 1)
        plan = build_schedule(
            movie_order,
            ad_order,
            start=start,
            end=end,
            commercials_per_movie=request.commercials_per_movie,
            midroll_interval_minutes=request.midroll_interval_minutes,
            midroll_commercials=request.midroll_commercials,
        )

        deleted = 0
        async with nebula.db.transaction():
            if existing:
                try:
                    deleted = len(await delete_events(existing, channel.id))
                except nebula.ConflictException as e:
                    raise nebula.ConflictException(
                        "No se pueden borrar eventos que ya se emitieron. "
                        "Elige una fecha desde ahora o revisa el rango."
                    ) from e
                await nebula.msg(
                    "objects_changed", object_type="event", objects=existing
                )

            created_ids = await create_events_for_plan(channel, plan)

        if request.auto_extend:
            save_state(
                {
                    "id_channel": channel.id,
                    "mode": request.mode,
                    "movies_folder": request.movies_folder,
                    "commercials_folder": (
                        request.commercials_folder
                        if (request.commercials_per_movie or use_midroll)
                        else None
                    ),
                    "commercials_per_movie": request.commercials_per_movie,
                    "midroll_interval_minutes": request.midroll_interval_minutes,
                    "midroll_commercials": request.midroll_commercials,
                    "days": request.days,
                    "shuffle": shuffle,
                    "seed": seed,
                    "movie_cursor": plan.movie_cursor,
                    "ad_cursor": plan.ad_cursor,
                    "updated": int(now),
                }
            )
        else:
            delete_state(channel.id)

        return AutoScheduleResponse(
            created_events=len(created_ids),
            created_items=sum(len(e.asset_ids) for e in plan.events),
            deleted_events=deleted,
            start=start,
            end=end,
            movies_available=len(movies),
            commercials_available=len(commercials),
            truncated=plan.truncated,
            auto_extend=request.auto_extend,
            mode=request.mode,
        )
