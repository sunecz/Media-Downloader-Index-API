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


class CursorPaginationResult(Struct, omit_defaults=True):
    size: Annotated[int, Meta(description="Page size")]
    next_cursor: Annotated[str | None, Meta(description="Next cursor")] = None


class Program(Struct, omit_defaults=True):
    uid: Annotated[str, Meta(description="Identifier of the program")]
    source: Annotated[str, Meta(description="Source of the program")]
    uri: Annotated[str, Meta(description="URI of the program")]
    title: Annotated[str, Meta(description="Title of the program")]
    type: Annotated[str, Meta(
        description="Type of the program (e.g. movie, tv_series)")]
    year: Annotated[int | None, Meta(description="Year of the release")] = None
    age_rating: Annotated[int | None, Meta(
        description="Age rating of the program, if the source states it")] = None
    date_published: Annotated[datetime | None, Meta(
        description="Date and time of the publication, movies only")] = None
    duration: Annotated[int | None, Meta(
        description="Duration in seconds, movies only")] = None
    number_of_seasons: Annotated[int | None, Meta(
        description="Number of seasons, TV series only")] = None
    number_of_episodes: Annotated[int | None, Meta(
        description="Number of episodes, TV series only")] = None


class Country(Struct):
    code: Annotated[str, Meta(
        description="ISO 3166-1 alpha-2 code, ISO 3166-3 for former countries, ZZ if unknown")]
    title: Annotated[str, Meta(description="Name of the country")]


class ProgramDetail(Program, omit_defaults=True):
    description: Annotated[str | None, Meta(description="Description of the program")] = None
    image: Annotated[str | None, Meta(description="URL of the image")] = None
    start_date: Annotated[date | None, Meta(description="Start date, TV series only")] = None
    end_date: Annotated[date | None, Meta(description="End date, TV series only")] = None
    genres: Annotated[list[str], Meta(description="Genres")] = []
    countries: Annotated[list[Country], Meta(description="Countries of origin")] = []
    actors: Annotated[list[str], Meta(description="Actors")] = []
    directors: Annotated[list[str], Meta(description="Directors")] = []


class ProgramList(Struct):
    programs: Annotated[list[Program], Meta(description="List of programs")]
    total: Annotated[int, Meta(description="Total number of programs")]
    pagination: Annotated[CursorPaginationResult, Meta(
        description="Pagination result")]


class Episode(Struct, omit_defaults=True):
    uid: Annotated[str, Meta(description="Identifier of the episode")]
    uri: Annotated[str, Meta(description="URI of the episode")]
    title: Annotated[str | None, Meta(description="Title of the episode")] = None
    season: Annotated[int | None, Meta(
        description="Season number, only if the source states it")] = None
    number: Annotated[int | None, Meta(
        description="Episode number, only if the source states it")] = None
    date_published: Annotated[datetime | None, Meta(
        description="Date and time of the publication")] = None
    duration: Annotated[int | None, Meta(description="Duration in seconds")] = None
    availability: Annotated[str | None, Meta(
        description="Lowest level that plays the episode: free, account (a signed-in user), paid (a subscription), omitted if unknown")] = None
    group: Annotated[str | None, Meta(
        description="The source's name of the season or section the episode is in")] = None

class EpisodeList(Struct):
    episodes: Annotated[list[Episode], Meta(description="List of episodes")]
    total: Annotated[int, Meta(description="Total number of episodes")]
    pagination: Annotated[CursorPaginationResult, Meta(
        description="Pagination result")]
