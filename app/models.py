from datetime import date, datetime
from typing import Annotated
from litestar.params import Parameter
from msgspec import Struct, Meta


class CursorPagination(Struct):
    cursor: Annotated[str | None, Parameter(
        description="Base64 encoded JSON cursor")] = None
    size: Annotated[int | None, Parameter(description="Page size")] = None


class ProgramCursor(Struct):
    """Last program of the previous page."""
    title: str
    uri: str


class EpisodeCursor(Struct):
    """Last episode of the previous page, season and number are NULL where unknown."""
    season: int | None
    number: int | None
    id: int


class DecodedCursorPagination(Struct):
    cursor: Annotated[ProgramCursor | None, Parameter(
        description="Decoded cursor, None if missing or malformed")]
    size: Annotated[int, Parameter(description="Page size")]


class DecodedEpisodeCursorPagination(Struct):
    cursor: Annotated[EpisodeCursor | None, Parameter(
        description="Decoded cursor, None if missing or malformed")]
    size: Annotated[int, Parameter(description="Page size")]


class CursorPaginationResult(Struct):
    size: Annotated[int, Meta(description="Page size")]
    next_cursor: Annotated[str | None, Meta(description="Next cursor")]


class Program(Struct):
    uid: Annotated[str, Meta(description="Identifier of the program")]
    source: Annotated[str, Meta(description="Source of the program")]
    uri: Annotated[str, Meta(description="URI of the program")]
    title: Annotated[str, Meta(description="Title of the program")]
    type: Annotated[str, Meta(
        description="Type of the program (e.g. movie, tv_series)")]
    description: Annotated[str | None, Meta(
        description="Description of the program")]
    image: Annotated[str | None, Meta(description="URI of the program's image")]
    year: Annotated[int | None, Meta(description="Year of the release")]
    age_rating: Annotated[int | None, Meta(
        description="Age rating of the program, if the source states it")]
    availability: Annotated[str | None, Meta(
        description="Where the program plays: vod (on demand), epg (only in a TV schedule), null if unknown")]
    date_published: Annotated[datetime | None, Meta(
        description="Date and time of the publication, movies only")]
    duration: Annotated[int | None, Meta(
        description="Duration in seconds, movies only")]
    start_date: Annotated[date | None, Meta(
        description="Date of the first broadcast, TV series only")]
    end_date: Annotated[date | None, Meta(
        description="Date of the last broadcast, TV series only")]
    number_of_seasons: Annotated[int | None, Meta(
        description="Number of seasons, TV series only")]
    number_of_episodes: Annotated[int | None, Meta(
        description="Number of episodes, TV series only")]


class ProgramList(Struct):
    programs: Annotated[list[Program], Meta(description="List of programs")]
    total: Annotated[int, Meta(description="Total number of programs")]
    pagination: Annotated[CursorPaginationResult, Meta(
        description="Pagination result")]


class Episode(Struct):
    uri: Annotated[str, Meta(description="URI of the episode")]
    title: Annotated[str | None, Meta(description="Title of the episode")]
    description: Annotated[str | None, Meta(description="Description of the episode")]
    image: Annotated[str | None, Meta(description="URI of the episode's image")]
    season: Annotated[int | None, Meta(
        description="Season number, only if the source states it")]
    number: Annotated[int | None, Meta(
        description="Episode number, only if the source states it")]
    date_published: Annotated[datetime | None, Meta(
        description="Date and time of the publication")]
    duration: Annotated[int | None, Meta(description="Duration in seconds")]
    availability: Annotated[str | None, Meta(
        description="Lowest level that plays the episode: free, account (a signed-in user), paid (a subscription), null if unknown")]
    group: Annotated[str | None, Meta(
        description="The source's name of the season or section the episode is in")]
    age_rating: Annotated[int | None, Meta(
        description="Age rating of the episode, if the source states it")]


class EpisodeList(Struct):
    episodes: Annotated[list[Episode], Meta(description="List of episodes")]
    total: Annotated[int, Meta(description="Total number of episodes")]
    pagination: Annotated[CursorPaginationResult, Meta(
        description="Pagination result")]
