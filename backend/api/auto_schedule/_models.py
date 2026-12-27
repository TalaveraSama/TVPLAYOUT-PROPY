from typing import Annotated, Literal

from pydantic import Field

from server.models import APIModel


class AutoScheduleRequest(APIModel):
    id_channel: Annotated[int, Field(ge=1, title="Channel ID")]
    date: Annotated[
        str | None,
        Field(
            default=None,
            pattern=r"\d{4}-\d{2}-\d{2}",
            description="First day to programme (YYYY-MM-DD, channel time).",
        ),
    ] = None
    days: Annotated[
        int,
        Field(ge=1, le=31, title="Days to cover"),
    ] = 7
    mode: Annotated[
        Literal["movies", "series"],
        Field(
            description=(
                "movies: películas al azar; series: episodios por "
                "serie/temporada/episodio"
            ),
        ),
    ] = "movies"
    movies_folder: Annotated[int, Field(ge=1, title="Movies folder")] = 1
    commercials_folder: Annotated[int | None, Field(ge=1)] = None
    commercials_per_movie: Annotated[int, Field(ge=0, le=30)] = 0
    midroll_interval_minutes: Annotated[
        int,
        Field(
            ge=0,
            le=240,
            description=(
                "Insert mid-roll commercial breaks every N minutes inside each "
                "movie or episode (0 disables mid-rolls)."
            ),
        ),
    ] = 0
    midroll_commercials: Annotated[
        int,
        Field(
            ge=1,
            le=2,
            description=(
                "Number of commercials inserted at each mid-roll break (1 or 2)."
            ),
        ),
    ] = 1
    replace: Annotated[
        bool,
        Field(description="Replace the events already scheduled in the range"),
    ] = False
    shuffle: Annotated[bool, Field(description="Shuffle the movie order")] = True
    auto_extend: Annotated[
        bool,
        Field(description="Keep topping up the schedule in the background"),
    ] = False


class AutoScheduleResponse(APIModel):
    created_events: int
    created_items: int
    deleted_events: int
    start: int
    end: int
    movies_available: int
    commercials_available: int
    truncated: bool
    auto_extend: bool
    mode: str = "movies"
