"""Pure building blocks for a rolling 24/7 schedule.

The planner does not touch the database or the filesystem, so the maths behind
the auto-scheduler is easy to test: given a list of films and commercials it
fills a time range with blocks of ``film + ads`` and reports where to resume.
"""

from __future__ import annotations

import random
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from collections.abc import Sequence


@dataclass(frozen=True)
class ScheduledAsset:
    """The only asset data the planner needs."""

    id: int
    title: str
    duration: float


@dataclass(frozen=True)
class PlannedItem:
    """One rundown item, optionally sliced with ``mark_in`` / ``mark_out``."""

    id_asset: int
    mark_in: float | None = None
    mark_out: float | None = None


@dataclass(frozen=True)
class PlannedEvent:
    """An event (one rundown) that starts at ``start`` and lasts until ``end``."""

    start: int
    end: int
    title: str
    asset_ids: tuple[int, ...]
    items: tuple[PlannedItem, ...] = ()

    @property
    def duration(self) -> int:
        return self.end - self.start


@dataclass
class SchedulePlan:
    """Result of a planning run, including the cursors for the next top-up."""

    events: list[PlannedEvent] = field(default_factory=list)
    movie_cursor: int = 0
    ad_cursor: int = 0
    truncated: bool = False


def order_assets(
    assets: Sequence[ScheduledAsset], *, shuffle: bool = False, seed: int = 0
) -> list[ScheduledAsset]:
    """Return the playback order. Shuffling is deterministic for a given seed."""
    ordered = sorted(assets, key=lambda asset: asset.id)
    if shuffle:
        random.Random(seed).shuffle(ordered)  # noqa: S311
    return ordered


MIN_TAIL_SECONDS = 30.0


def _split_segments(
    duration: float, interval_seconds: int
) -> list[tuple[float | None, float | None]]:
    """Split a clip duration into ``(mark_in, mark_out)`` segments for mid-rolls."""
    if interval_seconds <= 0 or duration <= interval_seconds + MIN_TAIL_SECONDS:
        return [(None, None)]
    cuts: list[float] = []
    pos = float(interval_seconds)
    while duration - pos > MIN_TAIL_SECONDS:
        cuts.append(round(pos, 3))
        pos += interval_seconds
    if not cuts:
        return [(None, None)]
    segments: list[tuple[float | None, float | None]] = []
    start = 0.0
    for cut in cuts:
        segments.append((round(start, 3), cut))
        start = cut
    # Explicit mark_out on the final segment is required because Item.duration
    # falls back to the full asset duration when mark_out is omitted.
    segments.append((round(start, 3), round(duration, 3)))
    return segments


def build_schedule(  # noqa: C901, PLR0913
    movies: Sequence[ScheduledAsset],
    commercials: Sequence[ScheduledAsset],
    *,
    start: int,
    end: int,
    commercials_per_movie: int = 0,
    midroll_interval_minutes: int = 0,
    midroll_commercials: int = 1,
    movie_cursor: int = 0,
    ad_cursor: int = 0,
    max_events: int = 5000,
) -> SchedulePlan:
    """Fill ``[start, end)`` with blocks of one film followed by commercials.

    When ``midroll_interval_minutes`` and ``midroll_commercials`` are positive,
    each film/episode is split into segments using ``mark_in`` / ``mark_out``
    and commercials from the same pool are inserted at every break, in addition
    to the end-of-block ad break.
    """
    plan = SchedulePlan(movie_cursor=movie_cursor, ad_cursor=ad_cursor)

    if not movies or end <= start:
        return plan

    movie_count = len(movies)
    ad_count = len(commercials)
    use_midroll = midroll_interval_minutes > 0 and midroll_commercials > 0
    if (commercials_per_movie or use_midroll) and not ad_count:
        msg = "commercials_per_movie needs at least one commercial"
        raise ValueError(msg)

    plan.movie_cursor %= movie_count
    if ad_count:
        plan.ad_cursor %= ad_count

    interval_seconds = max(0, int(midroll_interval_minutes)) * 60
    cursor = int(start)
    attempts = 0
    while cursor < end and len(plan.events) < max_events:
        attempts += 1
        if attempts > max_events + movie_count:
            # Every remaining candidate has a zero duration; don't spin forever.
            plan.truncated = True
            break
        movie = movies[plan.movie_cursor % movie_count]
        plan.movie_cursor += 1

        movie_dur = max(0.0, movie.duration)
        segments = (
            _split_segments(movie_dur, interval_seconds)
            if use_midroll
            else [(None, None)]
        )
        planned_items: list[PlannedItem] = []
        assets: list[ScheduledAsset] = []
        total_duration = 0.0

        for idx, (mark_in, mark_out) in enumerate(segments):
            planned_items.append(
                PlannedItem(id_asset=movie.id, mark_in=mark_in, mark_out=mark_out)
            )
            assets.append(movie)
            if mark_out is not None:
                total_duration += max(0.0, mark_out - (mark_in or 0.0))
            else:
                total_duration += movie_dur
            if idx < len(segments) - 1:
                for _ in range(midroll_commercials):
                    ad = commercials[plan.ad_cursor % ad_count]
                    plan.ad_cursor += 1
                    planned_items.append(PlannedItem(id_asset=ad.id))
                    assets.append(ad)
                    total_duration += max(0.0, ad.duration)

        for _ in range(commercials_per_movie):
            ad = commercials[plan.ad_cursor % ad_count]
            plan.ad_cursor += 1
            planned_items.append(PlannedItem(id_asset=ad.id))
            assets.append(ad)
            total_duration += max(0.0, ad.duration)

        if total_duration <= 0:
            # A broken asset must not stall the loop.
            continue

        block_end = cursor + round(total_duration)
        plan.events.append(
            PlannedEvent(
                start=cursor,
                end=block_end,
                title=movie.title,
                asset_ids=tuple(asset.id for asset in assets),
                items=tuple(planned_items),
            )
        )
        cursor = block_end

    plan.truncated = cursor < end and len(plan.events) >= max_events
    return plan
