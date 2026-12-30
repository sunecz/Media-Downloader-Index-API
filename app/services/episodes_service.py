from dataclasses import dataclass
from sqlalchemy import ColumnElement, ColumnExpressionArgument, Select, and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncConnection
from app.cache.version import VersionedCache
from app.db.models import Episode, EpisodeAvailability
from app.models import (
    CursorPaginationResult,
    Episode as EpisodeModel,
    EpisodeCursor,
    EpisodeList,
)
from app.utils import encode_cursor


@dataclass
class EpisodeListPagination:
    size: int
    after: EpisodeCursor | None = None


def _listed(program_id: int) -> tuple[ColumnExpressionArgument[bool], ...]:
    return (
        Episode.program_id == program_id,
        Episode.active,
        # Unknown availability stays listed
        or_(
            Episode.availability.is_(None),
            Episode.availability != EpisodeAvailability.UNAVAILABLE,
        ),
    )


def _after(cursor: EpisodeCursor) -> ColumnElement[bool]:
    """Rows after the cursor in the order of season, number, id, where NULLs come last."""
    season, number = cursor.season, cursor.number

    if number is None:
        in_season = and_(Episode.number.is_(None), Episode.id > cursor.id)
    else:
        in_season = or_(
            Episode.number.is_(None),
            Episode.number > number,
            and_(Episode.number == number, Episode.id > cursor.id),
        )

    if season is None:
        return and_(Episode.season.is_(None), in_season)

    return or_(
        Episode.season > season,
        Episode.season.is_(None),
        and_(Episode.season == season, in_season),
    )


# Totals by program id, so paging counts once, not per page
_totals: VersionedCache[int, int] = VersionedCache()


class EpisodesService:

    async def _count_episodes(
        self,
        conn: AsyncConnection,
        program_id: int,
    ) -> int:
        return int(await conn.scalar(
            select(func.count()).select_from(Episode).where(
                *_listed(program_id))
        ) or 0)

    def _query_get_episodes(
        self,
        program_id: int,
        pagination: EpisodeListPagination,
    ) -> Select:
        # Plain columns in the order of the index (program_id, season, number, id)
        query = (
            select(
                Episode.id,
                Episode.uid,
                Episode.uri,
                Episode.title,
                Episode.season,
                Episode.number,
                Episode.date_published,
                Episode.duration,
                Episode.availability,
                func.jsonb_extract_path_text(Episode.extra, "group"),
            )
            .where(*_listed(program_id))
            .order_by(Episode.season, Episode.number, Episode.id)
        )

        if pagination.after is not None:
            query = query.where(_after(pagination.after))

        # +1 to check if there are more items after the true limit
        return query.limit(pagination.size + 1)

    async def get_episodes(
        self,
        conn: AsyncConnection,
        program_id: int,
        pagination: EpisodeListPagination,
    ) -> EpisodeList:
        result = await conn.execute(
            self._query_get_episodes(program_id, pagination)
        )

        rows = result.all()
        has_more = len(rows) > pagination.size
        rows = rows[:pagination.size]
        total = await _totals.get(
            conn, program_id, lambda: self._count_episodes(conn, program_id))

        next_cursor = None

        if has_more:
            last = rows[-1]
            next_cursor = encode_cursor(EpisodeCursor(
                season=last[4],
                number=last[5],
                id=last[0],
            ))

        return EpisodeList(
            episodes=[
                EpisodeModel(
                    uid=uid,
                    uri=uri,
                    title=title,
                    season=season,
                    number=number,
                    date_published=date_published,
                    duration=None if duration is None else int(
                        duration.total_seconds()),
                    availability=None if availability is None else availability.value,
                    group=group,
                )
                for _, uid, uri, title, season, number,
                date_published, duration, availability, group in rows
            ],
            total=total,
            pagination=CursorPaginationResult(
                size=pagination.size,
                next_cursor=next_cursor,
            ),
        )
