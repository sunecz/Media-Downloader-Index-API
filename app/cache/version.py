from collections.abc import Awaitable, Callable, Hashable
from sqlalchemy.ext.asyncio import AsyncConnection
from app.db import get_dataset_version


class VersionedCache[K: Hashable, V]:
    """Values computed once per dataset version."""

    def __init__(self) -> None:
        self._values: dict[K, V] = {}
        self._version: int | None = None

    async def get(
        self,
        conn: AsyncConnection,
        key: K,
        compute: Callable[[], Awaitable[V]],
    ) -> V:
        # Read before computing: a value newer than its version is only recomputed once more
        version = await get_dataset_version(conn)

        if version is None or (self._version is not None and version < self._version):
            return await compute()

        if version != self._version:
            self._values.clear()
            self._version = version

        if (value := self._values.get(key)) is None:
            value = await compute()

            # A newer version may have replaced the cache while computing
            if version == self._version:
                self._values[key] = value

        return value
