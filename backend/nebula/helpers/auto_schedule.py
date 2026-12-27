"""State and database side of the rolling 24/7 scheduler.

A generated schedule is described by a small JSON file in
``storages/nebula_01/.nx/autoschedule/<id_channel>.json``. While the file is
present the background task keeps adding blocks as the end of the schedule
gets close, so a channel that has been running all week never runs out of
programming.
"""

from __future__ import annotations

import json
import os
import time
from typing import TYPE_CHECKING, Any

import nebula
from nebula.enum import MediaType, ObjectStatus
from nebula.helpers.auto_schedule_planner import (
    ScheduledAsset,
    SchedulePlan,
    build_schedule,
    order_assets,
)
from nebula.helpers.create_new_event import EventData, create_new_event

if TYPE_CHECKING:
    from nebula.settings.models import PlayoutChannelSettings

MINUTE = 60
DAY = 86400
STATE_SUFFIX = ".json"


def get_state_dir() -> str:
    """Folder with the auto-schedule state files."""
    return os.path.join(nebula.storages[1].local_path, ".nx", "autoschedule")


def state_path(id_channel: int) -> str:
    return os.path.join(get_state_dir(), f"{id_channel}{STATE_SUFFIX}")


def load_state(id_channel: int) -> dict[str, Any] | None:
    path = state_path(id_channel)
    try:
        with open(path, encoding="utf-8") as file:
            data = json.load(file)
    except FileNotFoundError:
        return None
    except OSError, ValueError:
        nebula.log.traceback(f"Unable to read auto-schedule state {path}")
        return None
    if not isinstance(data, dict):
        nebula.log.error(f"Invalid auto-schedule state {path}")
        return None
    return data


def save_state(state: dict[str, Any]) -> None:
    """Write the state file atomically, so a crash cannot truncate it."""
    os.makedirs(get_state_dir(), exist_ok=True)
    path = state_path(int(state["id_channel"]))
    temp_path = f"{path}.tmp"
    with open(temp_path, "w", encoding="utf-8") as file:
        json.dump(state, file, ensure_ascii=False, indent=2)
    os.replace(temp_path, path)


def delete_state(id_channel: int) -> None:
    try:
        os.remove(state_path(id_channel))
    except FileNotFoundError:
        pass


def list_states() -> list[dict[str, Any]]:
    try:
        names = sorted(os.listdir(get_state_dir()))
    except FileNotFoundError:
        return []
    states = []
    for name in names:
        if not name.endswith(STATE_SUFFIX) or not name[:-5].isdigit():
            continue
        state = load_state(int(name[:-5]))
        if state is not None:
            states.append(state)
    return states


async def load_ready_assets(folder_id: int) -> list[ScheduledAsset]:
    """Assets of a folder that can be put on air right now.

    Only online files are useful for an unattended channel: an offline asset
    cannot be cued by the playout service.
    """
    rows = await nebula.db.fetch(
        """
        SELECT id,
               CAST(meta->>'title' AS text) AS title,
               CAST(meta->>'duration' AS double precision) AS duration
        FROM assets
        WHERE id_folder = $1
          AND status = $2
          AND media_type = $3
          AND CAST(meta->>'duration' AS double precision) > 0
        ORDER BY id
        """,
        folder_id,
        ObjectStatus.ONLINE.value,
        MediaType.FILE.value,
    )
    return [
        ScheduledAsset(
            id=int(row["id"]),
            title=str(row["title"] or f"Asset {row['id']}"),
            duration=float(row["duration"]),
        )
        for row in rows
    ]


async def load_series_assets(folder_id: int) -> list[ScheduledAsset]:
    """Episodios Online con el campo «Serie», ordenados para emitir en orden."""
    rows = await nebula.db.fetch(
        """
        SELECT id,
               CAST(meta->>'title' AS text) AS title,
               CAST(meta->>'duration' AS double precision) AS duration
        FROM assets
        WHERE id_folder = $1
          AND status = $2
          AND media_type = $3
          AND CAST(meta->>'duration' AS double precision) > 0
          AND NULLIF(BTRIM(meta->>'serie'), '') IS NOT NULL
        ORDER BY meta->>'serie',
                 CASE WHEN meta->>'serie/season' ~ '^[0-9]+$'
                      THEN (meta->>'serie/season')::integer END NULLS LAST,
                 CASE WHEN meta->>'serie/episode' ~ '^[0-9]+$'
                      THEN (meta->>'serie/episode')::integer END NULLS LAST,
                 id
        """,
        folder_id,
        ObjectStatus.ONLINE.value,
        MediaType.FILE.value,
    )
    return [
        ScheduledAsset(
            id=int(row["id"]),
            title=str(row["title"] or f"Asset {row['id']}"),
            duration=float(row["duration"]),
        )
        for row in rows
    ]


async def create_events_for_plan(
    channel: PlayoutChannelSettings, plan: SchedulePlan
) -> list[int]:
    """Create one event (and its rundown) per planned block."""
    for planned in plan.events:
        if planned.items:
            event_items: list[dict[str, Any]] = []
            for item in planned.items:
                entry: dict[str, Any] = {"id_asset": item.id_asset}
                if item.mark_in is not None:
                    entry["mark_in"] = item.mark_in
                if item.mark_out is not None:
                    entry["mark_out"] = item.mark_out
                event_items.append(entry)
        else:
            event_items = [{"id_asset": id_asset} for id_asset in planned.asset_ids]
        await create_new_event(
            channel,
            EventData(
                start=planned.start,
                items=event_items,
                meta={"title": planned.title},
            ),
        )

    starts = [planned.start for planned in plan.events]
    if not starts:
        return []

    rows = await nebula.db.fetch(
        """
        SELECT id FROM events
        WHERE id_channel = $1 AND start = ANY($2::bigint[])
        ORDER BY id
        """,
        channel.id,
        starts,
    )
    event_ids = [int(row["id"]) for row in rows]
    await nebula.msg("objects_changed", object_type="event", objects=event_ids)
    return event_ids


async def top_up_channel(  # noqa: PLR0911
    state: dict[str, Any], now: float | None = None
) -> int:
    """Add programming after the last event if the horizon is too close.

    Returns the number of events created. This is called by the background
    task; the initial generation is done by the ``auto-schedule`` API.
    """
    id_channel = int(state["id_channel"])
    channel = nebula.settings.get_playout_channel(id_channel)
    if channel is None:
        nebula.log.warning(f"Auto-schedule: channel {id_channel} no longer exists")
        return 0

    now_ts = time.time() if now is None else float(now)
    days = max(1, int(state.get("days", 7)))
    horizon = int(now_ts) + days * DAY

    row = await nebula.db.fetchrow(
        """
        SELECT e.start AS start,
               COALESCE(CAST(b.meta->>'duration' AS double precision), 0) AS duration
        FROM events e
        JOIN bins b ON b.id = e.id_magic
        WHERE e.id_channel = $1
        ORDER BY e.start DESC
        LIMIT 1
        """,
        id_channel,
    )
    latest_end = int(row["start"] + row["duration"]) if row else 0
    start = max(latest_end, int(now_ts // MINUTE + 1) * MINUTE)
    if start >= horizon:
        return 0

    series = state.get("mode", "movies") == "series"
    if series:
        movies = await load_series_assets(int(state["movies_folder"]))
        if not movies:
            nebula.log.warning(
                "Auto-schedule: no online series episodes with the Serie field "
                f"in folder {state['movies_folder']}"
            )
            return 0
    else:
        movies = await load_ready_assets(int(state["movies_folder"]))
        if not movies:
            nebula.log.warning(
                f"Auto-schedule: no online movies in folder {state['movies_folder']}"
            )
            return 0

    per_movie = int(state.get("commercials_per_movie", 0) or 0)
    midroll_interval = int(state.get("midroll_interval_minutes", 0) or 0)
    midroll_ads = int(state.get("midroll_commercials", 1) or 0)
    needs_ads = per_movie > 0 or (midroll_interval > 0 and midroll_ads > 0)
    commercials: list[ScheduledAsset] = []
    if needs_ads:
        folder = state.get("commercials_folder")
        if not folder:
            nebula.log.warning("Auto-schedule: no commercials folder configured")
            return 0
        commercials = await load_ready_assets(int(folder))
        if not commercials:
            nebula.log.warning(
                f"Auto-schedule: no online commercials in folder {folder}"
            )
            return 0

    seed = int(state.get("seed", 0))
    shuffle = bool(state.get("shuffle", True)) and not series
    movie_order = movies if series else order_assets(movies, shuffle=shuffle, seed=seed)
    ad_order = order_assets(commercials, shuffle=shuffle, seed=seed + 1)
    plan = build_schedule(
        movie_order,
        ad_order,
        start=start,
        end=horizon,
        commercials_per_movie=per_movie,
        midroll_interval_minutes=midroll_interval,
        midroll_commercials=midroll_ads,
        movie_cursor=int(state.get("movie_cursor", 0)),
        ad_cursor=int(state.get("ad_cursor", 0)),
    )
    if not plan.events:
        return 0

    await create_events_for_plan(channel, plan)
    state["movie_cursor"] = plan.movie_cursor
    state["ad_cursor"] = plan.ad_cursor
    state["updated"] = int(now_ts)
    save_state(state)
    nebula.log.info(
        f"Auto-schedule: added {len(plan.events)} events to channel {id_channel}"
    )
    return len(plan.events)
