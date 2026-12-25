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
class PlannedEvent:
    """An event (one rundown) that starts at ``start`` and lasts until ``end``."""

    start: int
    end: int
    title: str
    asset_ids: tuple[int, ...]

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


def build_schedule(  # noqa: PLR0913
    movies: Sequence[ScheduledAsset],
    commercials: Sequence[ScheduledAsset],
    *,
    start: int,
    end: int,
    commercials_per_movie: int = 0,
    movie_cursor: int = 0,
    ad_cursor: int = 0,
    max_events: int = 5000,
) -> SchedulePlan:
    """Fill ``[start, end)`` with blocks of one film followed by commercials.

    Blocks are back to back: the next one starts where the previous one ends.
    Once the film list is exhausted the rotation starts over, so a small
    library can still programme a whole week. ``movie_cursor`` and
    ``ad_cursor`` are carried over between calls so a rolling top-up continues
    the rotation where the previous generation stopped.
    """
    plan = SchedulePlan(movie_cursor=movie_cursor, ad_cursor=ad_cursor)

    if not movies or end <= start:
        return plan

    movie_count = len(movies)
    ad_count = len(commercials)
    if commercials_per_movie and not ad_count:
        msg = "commercials_per_movie needs at least one commercial"
        raise ValueError(msg)

    plan.movie_cursor %= movie_count
    if ad_count:
        plan.ad_cursor %= ad_count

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

        assets = [movie]
        for _ in range(commercials_per_movie):
            assets.append(commercials[plan.ad_cursor % ad_count])
            plan.ad_cursor += 1

        duration = sum(max(0.0, asset.duration) for asset in assets)
        if duration <= 0:
            # A broken asset must not stall the loop.
            continue

        block_end = cursor + round(duration)
        plan.events.append(
            PlannedEvent(
                start=cursor,
                end=block_end,
                title=movie.title,
                asset_ids=tuple(asset.id for asset in assets),
            )
        )
        cursor = block_end

    plan.truncated = cursor < end and len(plan.events) >= max_events
    return plan
