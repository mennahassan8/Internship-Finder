"""Shared repository helpers for the Internship Finder project.

All SQL belongs in a repository, never in a model or a controller. This base
class only handles the boring parts: getting a database connection, running a
parameterized statement, committing/rolling back, and converting rows into
domain objects. Subclasses add the actual (named) queries.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Mapping, Sequence, TypeVar

# A connection provider is any callable that returns a DB-API connection, e.g.
# app.db.get_db, a Singleton DB manager, or a lambda returning a test fake.
ConnectionProvider = Callable[[], Any]
T = TypeVar("T")


@dataclass(frozen=True)
class ExecuteResult:
    """A snapshot of a write result, captured before the cursor is closed."""

    lastrowid: int | None
    rowcount: int


class BaseRepository:
    """Base class for repositories.

    ``db`` may be:

    * ``None`` (default): use ``app.db.get_db()`` lazily, so Flask's per-request
      connection on ``g`` is used and no app context is needed at import time;
    * a connection object: useful for services that own one transaction;
    * a callable returning a connection: useful for a future Singleton DB
      manager or for tests that inject a fake database.

    Every helper uses parameterized SQL (``%s`` placeholders). Never format
    user input into the SQL string itself.
    """

    def __init__(self, db: Any | ConnectionProvider | None = None) -> None:
        self._db_source = db

    @property
    def db(self) -> Any:
        """Resolve the connection at call time (Flask ``g`` is per-request)."""
        if self._db_source is None:
            return self._default_connection()
        if callable(self._db_source):
            return self._db_source()
        return self._db_source

    @staticmethod
    def _default_connection() -> Any:
        from ..db import get_db  # lazy import: avoids an app context at import time

        return get_db()

    @staticmethod
    def _close(cursor: Any) -> None:
        close = getattr(cursor, "close", None)
        if callable(close):
            close()

    @staticmethod
    def _rollback(connection: Any) -> None:
        """Roll back on error, without hiding the original exception."""
        try:
            connection.rollback()
        except Exception:
            pass

    def _execute(
        self, sql: str, params: Sequence[Any] = (), *, commit: bool = True
    ) -> ExecuteResult:
        """Run a write statement and return ``lastrowid``/``rowcount``.

        Commits by default. Pass ``commit=False`` when a service owns the
        transaction (it will call ``commit()``/``rollback()`` itself). On any
        error we roll back and re-raise.
        """
        connection = self.db
        cursor = connection.cursor()
        try:
            cursor.execute(sql, params)
            result = ExecuteResult(
                lastrowid=getattr(cursor, "lastrowid", None),
                rowcount=getattr(cursor, "rowcount", -1),
            )
            if commit:
                connection.commit()
        except Exception:
            self._rollback(connection)
            raise
        finally:
            self._close(cursor)
        return result

    def _fetch_one(self, sql: str, params: Sequence[Any] = ()) -> dict | None:
        """Return the first row as a dict, or ``None``. Reads do not commit."""
        connection = self.db
        cursor = connection.cursor()
        try:
            cursor.execute(sql, params)
            row = cursor.fetchone()
            return dict(row) if row is not None else None
        except Exception:
            self._rollback(connection)
            raise
        finally:
            self._close(cursor)

    def _fetch_all(self, sql: str, params: Sequence[Any] = ()) -> list[dict]:
        """Return all rows as a list of dicts. Reads do not commit."""
        connection = self.db
        cursor = connection.cursor()
        try:
            cursor.execute(sql, params)
            return [dict(row) for row in cursor.fetchall()]
        except Exception:
            self._rollback(connection)
            raise
        finally:
            self._close(cursor)

    def commit(self) -> None:
        """Commit the current connection (used by services that own the transaction)."""
        self.db.commit()

    def rollback(self) -> None:
        """Roll back the current connection (used by services on failure)."""
        self.db.rollback()

    @staticmethod
    def _build(model_cls: type[T], row: Mapping[str, Any] | None) -> T | None:
        """Turn one row into a domain model (or ``None``)."""
        return model_cls(**dict(row)) if row is not None else None

    @staticmethod
    def _build_many(model_cls: type[T], rows: Sequence[Mapping[str, Any]]) -> list[T]:
        """Turn rows into a list of domain models."""
        return [model_cls(**dict(row)) for row in rows]
