import logging
from litestar import Controller, get
from litestar.exceptions import HTTPException
from litestar.status_codes import HTTP_404_NOT_FOUND, HTTP_500_INTERNAL_SERVER_ERROR
from sqlalchemy.ext.asyncio import AsyncConnection
from app.models import (
    DecodedCursorPagination,
    DecodedEpisodeCursorPagination,
    EpisodeList,
    ProgramDetail,
    ProgramList,
)
from app.services import EpisodesService, ProgramsService
from app.services.episodes_service import EpisodeListPagination
from app.services.programs_service import ProgramListPagination
from app.cache import CacheMiddleware

logger = logging.getLogger(__name__)


class ProgramsController(Controller):
    path = "/programs"
    tags = ["Programs"]

    @get(
        path="/",
        description="Get active programs available on demand or of unknown availability, from all websites",
        summary="Get available programs",
        middleware=[CacheMiddleware()],
    )
    async def get_programs(
        self,
        db: AsyncConnection,
        programs_service: ProgramsService,
        decoded_cursor_pagination: DecodedCursorPagination,
    ) -> ProgramList:
        try:
            return await programs_service.get_programs(
                db,
                source_id=None,
                pagination=ProgramListPagination(
                    size=decoded_cursor_pagination.size,
                    after=decoded_cursor_pagination.cursor,
                ),
            )
        except Exception as e:
            logger.exception(e)

            raise HTTPException(
                detail="Internal server error: An unexpected error occurred",
                status_code=HTTP_500_INTERNAL_SERVER_ERROR
            )


    @get(
        path="/{uid:str}",
        description="Get details of a program returned by the programs endpoints",
        summary="Get a program",
        middleware=[CacheMiddleware()],
    )
    async def get_program(
        self,
        uid: str,
        db: AsyncConnection,
        programs_service: ProgramsService,
    ) -> ProgramDetail:
        try:
            program = await programs_service.get_program(db, uid)

            if program is None:
                raise HTTPException(
                    detail="Program not found",
                    status_code=HTTP_404_NOT_FOUND,
                )

            return program
        except HTTPException:
            raise
        except Exception as e:
            logger.exception(e)

            raise HTTPException(
                detail="Internal server error: An unexpected error occurred",
                status_code=HTTP_500_INTERNAL_SERVER_ERROR
            )

    @get(
        path="/{uid:str}/episodes",
        description="Get active episodes of the given TV series, ordered by season, number (unknown last), from a program returned by the programs endpoints",
        summary="Get episodes of a program",
        middleware=[CacheMiddleware()],
    )
    async def get_episodes(
        self,
        uid: str,
        db: AsyncConnection,
        programs_service: ProgramsService,
        episodes_service: EpisodesService,
        decoded_episode_cursor_pagination: DecodedEpisodeCursorPagination,
    ) -> EpisodeList:
        try:
            program_id = await programs_service.resolve_series_id(db, uid)

            if program_id is None:
                raise HTTPException(
                    detail="Program not found or without episodes",
                    status_code=HTTP_404_NOT_FOUND,
                )

            return await episodes_service.get_episodes(
                db,
                program_id,
                EpisodeListPagination(
                    size=decoded_episode_cursor_pagination.size,
                    after=decoded_episode_cursor_pagination.cursor,
                ),
            )
        except HTTPException:
            raise
        except Exception as e:
            logger.exception(e)

            raise HTTPException(
                detail="Internal server error: An unexpected error occurred",
                status_code=HTTP_500_INTERNAL_SERVER_ERROR
            )
