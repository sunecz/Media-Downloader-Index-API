from dataclasses import dataclass
import logging
from sqlalchemy import Select, Text, bindparam, func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncConnection
from app.db import get_dataset_version
from app.db.models import Program, ProgramAvailability, ProgramType, Source
from app.models import (
    CursorPaginationResult,
    Program as ProgramModel,
    ProgramCursor,
    ProgramList,
)
from app.utils import encode_cursor

logger = logging.getLogger(__name__)


@dataclass
class ProgramListPagination:
    size: int
    after: ProgramCursor | None = None


_listed = (
    Program.active,  # Plain column: IS TRUE would not match the partial indexes
    Program.title.is_not(None),
    # Unknown availability stays listed. The literal (not a bind parameter) matches the partial indexes in generic plans
    or_(
        Program.availability.is_(None),
        Program.availability == bindparam("vod", ProgramAvailability.VOD, literal_execute=True),
    ),
)


# Totals by source id (None = all websites) for one dataset version, so paging counts once, not per page
_totals: dict[int | None, int] = {}
_totals_version: int | None = None


class ProgramsService:

    def _query_get_programs(
        self,
        source_id: int | None,
        pagination: ProgramListPagination | None,
    ) -> Select:
        # Plain columns match the title indexes; lower()/COLLATE would not
        query = (
            select(
                Program.uid,
                Program.uri,
                Program.title,
                Program.type,
                Source.name,
                Program.description,
                Program.image,
                Program.year,
                Program.age_rating,
                Program.availability,
                Program.date_published,
                Program.duration,
                Program.start_date,
                Program.end_date,
                Program.number_of_seasons,
                Program.number_of_episodes,
            )
            .join(Source, Source.id == Program.source_id)
            .where(*_listed)
            .order_by(Program.title, Program.uri)
        )

        if source_id is not None:
            query = query.where(Program.source_id == source_id)

        if pagination is not None:
            if (after := pagination.after) is not None:
                query = query.where(
                    tuple_(Program.title, Program.uri) > tuple_(
                        bindparam("after_title", after.title, Text),
                        bindparam("after_uri", after.uri, Text),
                    )
                )

            # +1 to check if there are more items after the true limit
            query = query.limit(pagination.size + 1)

        return query

    async def _count_programs(
        self,
        conn: AsyncConnection,
        source_id: int | None,
    ) -> int:
        query = select(func.count()).select_from(Program).where(*_listed)

        if source_id is not None:
            query = query.where(Program.source_id == source_id)

        return int(await conn.scalar(query) or 0)

    async def _get_programs_total(
        self,
        conn: AsyncConnection,
        source_id: int | None,
    ) -> int:
        global _totals_version

        # Read before counting: a count newer than its version is only recounted once more
        version = await get_dataset_version(conn)

        if version is None or (_totals_version is not None and version < _totals_version):
            return await self._count_programs(conn, source_id)

        if version != _totals_version:
            _totals.clear()
            _totals_version = version

        if (total := _totals.get(source_id)) is None:
            total = await self._count_programs(conn, source_id)

            # A newer version may have replaced the cache while counting
            if version == _totals_version:
                _totals[source_id] = total

        return total

    async def resolve_series_id(
        self,
        conn: AsyncConnection,
        uid: str,
    ) -> int | None:
        """Id of a listed TV series, None if there is none."""
        return await conn.scalar(
            select(Program.id).where(
                *_listed,
                Program.uid == uid,
                Program.type == ProgramType.TV_SERIES,
            )
        )

    async def get_programs(
        self,
        conn: AsyncConnection,
        source_id: int | None = None,
        pagination: ProgramListPagination | None = None,
    ) -> ProgramList:
        result = await conn.execute(
            self._query_get_programs(source_id, pagination)
        )

        programs = [
            ProgramModel(
                uid=uid,
                source=name,
                uri=uri,
                title=title,
                type=type_,
                description=description,
                image=image,
                year=year,
                age_rating=age_rating,
                availability=None if availability is None else availability.value,
                date_published=date_published,
                duration=None if duration is None else int(
                    duration.total_seconds()),
                start_date=start_date,
                end_date=end_date,
                number_of_seasons=number_of_seasons,
                number_of_episodes=number_of_episodes,
            )
            for (uid, uri, title, type_, name, description, image, year,
                 age_rating, availability, date_published, duration,
                 start_date, end_date, number_of_seasons,
                 number_of_episodes) in result
        ]

        total_count = len(programs)
        size = total_count
        next_cursor = None

        if pagination is not None:
            list_size = total_count
            size = pagination.size
            total_count = await self._get_programs_total(conn, source_id)

            if list_size > size:
                programs = programs[:size]
                last_program = programs[-1]
                next_cursor = encode_cursor(ProgramCursor(
                    title=last_program.title,
                    uri=last_program.uri,
                ))

        return ProgramList(
            programs=programs,
            total=total_count,
            pagination=CursorPaginationResult(
                size=size,
                next_cursor=next_cursor,
            )
        )
