from pathlib import Path
from typing import Self

from tinydb import Query, TinyDB

from pokecli.cache.storage import ResilientJSONStorage
from pokecli.config import CACHE_DB_PATH

RESOURCE_TABLES = [
    "pokemon",
    "berry",
    "item",
    "move",
    "ability",
    "nature",
    "type",
    "pokemon-species",
    "evolution-chain",
    "location",
    "location-area",
    "region",
    "generation",
    "version",
    "version-group",
    "pokedex",
    "machine",
    "pokemon-form",
]


class CacheStore:
    def __init__(self, db_path: str = CACHE_DB_PATH):
        path = Path(db_path).expanduser()
        path.parent.mkdir(parents=True, exist_ok=True)
        self._db = TinyDB(path, storage=ResilientJSONStorage)

    def _table(self, resource: str):
        return self._db.table(resource)

    def get(self, resource: str, key: str) -> dict | None:
        record = Query()
        result = self._table(resource).get(record.key == key)
        return result["data"] if result else None

    def set(self, resource: str, key: str, data: dict) -> None:
        record = Query()
        self._table(resource).upsert({"key": key, "data": data}, record.key == key)

    def clear(self, resource: str | None = None) -> int:
        if resource:
            table = self._table(resource)
            count = len(table)
            table.truncate()
            return count
        total = sum(len(self._db.table(r)) for r in RESOURCE_TABLES)
        for r in RESOURCE_TABLES:
            self._db.table(r).truncate()
        return total

    def stats(self) -> dict[str, int]:
        return {r: len(self._db.table(r)) for r in RESOURCE_TABLES}

    def close(self) -> None:
        self._db.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_) -> None:
        self.close()
