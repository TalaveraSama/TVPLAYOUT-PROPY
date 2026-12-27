"""Tests for the 24/7 auto-scheduler without a database."""

from pathlib import Path

import pytest

import nebula
from api.auto_schedule import AutoSchedule
from api.auto_schedule._models import AutoScheduleRequest
from nebula.helpers.auto_schedule import (
    delete_state,
    list_states,
    load_state,
    save_state,
)
from nebula.helpers.auto_schedule_planner import (
    ScheduledAsset,
    build_schedule,
    order_assets,
)

VIEWER = nebula.User(meta={"id": 2, "login": "viewer", "can/scheduler_view": True})


def asset(asset_id: int, duration: float) -> ScheduledAsset:
    return ScheduledAsset(id=asset_id, title=f"Asset {asset_id}", duration=duration)


def test_blocks_are_back_to_back_and_cover_the_range() -> None:
    movies = [asset(1, 3600), asset(2, 1800)]
    ads = [asset(10, 30), asset(11, 30)]
    start = 1_000_000
    plan = build_schedule(
        movies, ads, start=start, end=start + 7200, commercials_per_movie=2
    )

    assert plan.events
    assert plan.events[0].start == start
    assert plan.events[-1].end >= start + 7200
    for previous, current in zip(plan.events, plan.events[1:], strict=False):
        assert current.start == previous.end
    for event in plan.events:
        assert event.duration in (3600 + 60, 1800 + 60)
        assert event.asset_ids[1:] == (10, 11) or event.asset_ids[1:] == (11, 10)
        # the first item of every block is the movie
        assert event.asset_ids[0] in (1, 2)


def test_rotation_carries_over_between_builds() -> None:
    movies = [asset(1, 3600), asset(2, 3600), asset(3, 3600)]
    first = build_schedule(movies, [], start=0, end=7200)
    assert [e.asset_ids[0] for e in first.events] == [1, 2]
    assert first.movie_cursor == 2

    second = build_schedule(
        movies, [], start=7200, end=7200 + 3600, movie_cursor=first.movie_cursor
    )
    assert [e.asset_ids[0] for e in second.events] == [3]


def test_commercials_rotate_between_movies() -> None:
    plan = build_schedule(
        [asset(1, 3600), asset(2, 3600)],
        [asset(10, 15), asset(11, 15), asset(12, 15)],
        start=0,
        end=7200,
        commercials_per_movie=2,
    )
    assert plan.events[0].asset_ids == (1, 10, 11)
    assert plan.events[1].asset_ids == (2, 12, 10)
    assert plan.ad_cursor == 4


def test_midroll_breaks_split_the_movie_and_insert_ads() -> None:
    plan = build_schedule(
        [asset(1, 3600)],
        [asset(10, 30), asset(11, 30)],
        start=0,
        end=5000,
        commercials_per_movie=0,
        midroll_interval_minutes=30,
        midroll_commercials=1,
    )
    first = plan.events[0]
    # 60 minutos -> corte a los 30; un anuncio; se reanuda la pelicula hasta el final.
    assert first.duration == 3630
    assert first.asset_ids == (1, 10, 1)
    assert [(i.id_asset, i.mark_in, i.mark_out) for i in first.items] == [
        (1, 0.0, 1800.0),
        (10, None, None),
        (1, 1800.0, 3600.0),
    ]


def test_midroll_can_insert_two_commercials_per_break() -> None:
    plan = build_schedule(
        [asset(1, 3600)],
        [asset(10, 30), asset(11, 30)],
        start=0,
        end=5000,
        midroll_interval_minutes=30,
        midroll_commercials=2,
    )
    assert plan.events[0].asset_ids == (1, 10, 11, 1)
    assert plan.events[0].duration == 3660


def test_midroll_commercials_are_limited_to_one_or_two() -> None:
    with pytest.raises(ValueError, match="less than or equal to 2"):
        AutoScheduleRequest(
            id_channel=1, midroll_interval_minutes=30, midroll_commercials=3
        )
    with pytest.raises(ValueError, match="greater than or equal to 1"):
        AutoScheduleRequest(
            id_channel=1, midroll_interval_minutes=30, midroll_commercials=0
        )


def test_without_commercials_a_block_is_just_the_movie() -> None:
    plan = build_schedule([asset(1, 100)], [], start=0, end=100)
    assert len(plan.events) == 1
    assert plan.events[0].asset_ids == (1,)
    assert plan.events[0].duration == 100


def test_commercials_without_catalogue_is_an_error() -> None:
    with pytest.raises(ValueError, match="at least one commercial"):
        build_schedule([asset(1, 100)], [], start=0, end=100, commercials_per_movie=1)


def test_zero_duration_assets_do_not_hang() -> None:
    plan = build_schedule(
        [asset(1, 0), asset(2, 100)], [], start=0, end=500, max_events=10
    )
    assert plan.events
    assert all(event.duration > 0 for event in plan.events)


def test_empty_library_returns_no_events() -> None:
    plan = build_schedule([], [], start=0, end=100)
    assert plan.events == []
    assert plan.truncated is False


def test_shuffling_is_deterministic_and_keeps_the_assets() -> None:
    movies = [asset(i, 100) for i in range(1, 8)]
    first = order_assets(movies, shuffle=True, seed=123)
    second = order_assets(movies, shuffle=True, seed=123)
    assert first == second
    assert {a.id for a in first} == {a.id for a in movies}
    assert [a.id for a in order_assets(movies, shuffle=False)] == list(range(1, 8))


def test_state_file_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        "nebula.helpers.auto_schedule.get_state_dir", lambda: str(tmp_path)
    )
    state = {"id_channel": 1, "days": 7}
    assert load_state(1) is None
    save_state(state)
    assert load_state(1) == state
    assert list_states() == [state]
    delete_state(1)
    assert load_state(1) is None
    assert list_states() == []


def test_series_request_mode() -> None:
    request = AutoScheduleRequest(id_channel=1, mode="series")
    assert request.mode == "series"


def test_preordered_series_episodes_stay_in_series_order() -> None:
    # En modo series la API pasa los episodios ya ordenados; el planificador
    # debe respetar ese orden y no reordenarlos por id.
    episodes = [asset(50, 100), asset(10, 100), asset(30, 100)]
    plan = build_schedule(episodes, [], start=0, end=300)
    assert [event.asset_ids[0] for event in plan.events] == [50, 10, 30]


@pytest.mark.asyncio
async def test_auto_schedule_needs_scheduler_edit_rights() -> None:
    request = AutoScheduleRequest(id_channel=1, date="2026-11-02", movies_folder=1)
    with pytest.raises(nebula.ForbiddenException):
        await AutoSchedule().handle(request=request, user=VIEWER)
