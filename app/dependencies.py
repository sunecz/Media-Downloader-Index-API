import msgspec
from app.config import config
from app.services import EpisodesService, ProgramsService, SourcesService
from app.models import (
    CursorPagination,
    DecodedCursorPagination,
    DecodedEpisodeCursorPagination,
    EpisodeCursor,
    ProgramCursor,
)
from app.utils import decode_cursor


async def get_programs_service() -> ProgramsService:
    return ProgramsService()


async def get_episodes_service() -> EpisodesService:
    return EpisodesService()


async def get_sources_service() -> SourcesService:
    return SourcesService()


async def get_cursor_pagination(
    cursor: str | None = None,
    size: int | None = None,
) -> CursorPagination:
    return CursorPagination(cursor=cursor, size=size)


def _page_size(size: int | None) -> int:
    if size is None or size < 1:
        return config.default_page_size

    return min(size, config.max_page_size)


async def get_decoded_cursor_pagination(
    cursor_pagination: CursorPagination | None = None,
) -> DecodedCursorPagination:
    if cursor_pagination is None:
        return DecodedCursorPagination(
            cursor=None,
            size=config.default_page_size,
        )

    decoded_cursor: ProgramCursor | None = None

    if cursor_pagination.cursor:
        try:
            decoded_cursor = decode_cursor(
                cursor_pagination.cursor, ProgramCursor)
        except (ValueError, msgspec.DecodeError):
            pass  # Malformed, start from the first page

    return DecodedCursorPagination(
        cursor=decoded_cursor,
        size=_page_size(cursor_pagination.size),
    )


async def get_decoded_episode_cursor_pagination(
    cursor_pagination: CursorPagination | None = None,
) -> DecodedEpisodeCursorPagination:
    if cursor_pagination is None:
        return DecodedEpisodeCursorPagination(
            cursor=None,
            size=config.default_page_size,
        )

    decoded_cursor: EpisodeCursor | None = None

    if cursor_pagination.cursor:
        try:
            decoded_cursor = decode_cursor(
                cursor_pagination.cursor, EpisodeCursor)
        except (ValueError, msgspec.DecodeError):
            pass  # Malformed, start from the first page

    return DecodedEpisodeCursorPagination(
        cursor=decoded_cursor,
        size=_page_size(cursor_pagination.size),
    )
