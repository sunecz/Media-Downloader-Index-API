from dataclasses import dataclass
from datetime import timedelta
import logging
from sqlalchemy import Select, Text, bindparam, func, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncConnection
from app.cache.version import VersionedCache
from app.db.models import (
    Country,
    Genre,
    Person,
    Program,
    ProgramAvailability,
    ProgramCredit,
    ProgramType,
    Source,
    t_program_country,
    t_program_genre,
)
from app.models import (
    Country as CountryModel,
    CursorPaginationResult,
    Program as ProgramModel,
    ProgramCursor,
    ProgramDetail,
    ProgramList,
)
from app.utils import encode_cursor

logger = logging.getLogger(__name__)


@dataclass
class ProgramListPagination:
    size: int
    after: ProgramCursor | None = None


# A failed fetch may be a false alarm
_INACCESSIBLE_GRACE = timedelta(days=3)

_listed = (
    Program.active,  # Plain column: IS TRUE would not match the partial indexes
    Program.title.is_not(None),
    # Unknown availability stays listed. The literal (not a bind parameter) matches the partial indexes in generic plans
    or_(
        Program.availability.is_(None),
        Program.availability == bindparam("vod", ProgramAvailability.VOD, literal_execute=True),
    ),
    or_(
        Program.inaccessible_since.is_(None),
        Program.inaccessible_since > func.now() - _INACCESSIBLE_GRACE,
    ),
)


# Totals by source id (None = all websites), so paging counts once, not per page
_totals: VersionedCache[int | None, int] = VersionedCache()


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
                Program.year,
                Program.age_rating,
                Program.date_published,
                Program.duration,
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

    async def get_program(
        self,
        conn: AsyncConnection,
        uid: str,
    ) -> ProgramDetail | None:
        """Details of a listed program, None if there is none."""
        row = (await conn.execute(
            select(
                Program.id,
                Program.uid,
                Program.uri,
                Program.title,
                Program.type,
                Source.name,
                Program.year,
                Program.age_rating,
                Program.date_published,
                Program.duration,
                Program.number_of_seasons,
                Program.number_of_episodes,
                Program.description,
                Program.image,
                Program.start_date,
                Program.end_date,
            )
            .join(Source, Source.id == Program.source_id)
            .where(*_listed, Program.uid == uid)
        )).one_or_none()

        if row is None:
            return None

        genres = await conn.scalars(
            select(Genre.title)
            .join(t_program_genre, t_program_genre.c.genre_id == Genre.id)
            .where(t_program_genre.c.program_id == row.id)
            .order_by(Genre.title)
        )

        countries = await conn.execute(
            select(Country.code, Country.title)
            .join(t_program_country, t_program_country.c.country_code == Country.code)
            .where(t_program_country.c.program_id == row.id)
            .order_by(Country.title)
        )

        credits = (await conn.execute(
            select(ProgramCredit.role, Person.name)
            .join(Person, Person.id == ProgramCredit.person_id)
            .where(ProgramCredit.program_id == row.id)
            .order_by(ProgramCredit.role, ProgramCredit.position)
        )).all()

        return ProgramDetail(
            uid=row.uid,
            source=row.name,
            uri=row.uri,
            title=row.title,
            type=row.type,
            year=row.year,
            age_rating=row.age_rating,
            date_published=row.date_published,
            duration=None if row.duration is None else int(
                row.duration.total_seconds()),
            number_of_seasons=row.number_of_seasons,
            number_of_episodes=row.number_of_episodes,
            description=row.description,
            image=row.image,
            start_date=row.start_date,
            end_date=row.end_date,
            genres=list(genres),
            countries=[CountryModel(code=code, title=title)
                       for code, title in countries],
            actors=[name for role, name in credits if role == "actor"],
            directors=[name for role, name in credits if role == "director"],
        )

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
                year=year,
                age_rating=age_rating,
                date_published=date_published,
                duration=None if duration is None else int(
                    duration.total_seconds()),
                number_of_seasons=number_of_seasons,
                number_of_episodes=number_of_episodes,
            )
            for (uid, uri, title, type_, name, year, age_rating,
                 date_published, duration, number_of_seasons,
                 number_of_episodes) in result
        ]

        total_count = len(programs)
        size = total_count
        next_cursor = None

        if pagination is not None:
            list_size = total_count
            size = pagination.size
            total_count = await _totals.get(
                conn, source_id, lambda: self._count_programs(conn, source_id))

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
