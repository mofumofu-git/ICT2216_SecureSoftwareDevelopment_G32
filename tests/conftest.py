"""Shared pytest bootstrap for isolated unit tests.

The backend images install PyMySQL, but contributors may run the unit suite from
the repository root without installing database drivers.  Service-layer unit
tests never open a database connection, so a deliberately unusable import stub
keeps those tests isolated while still failing loudly if a test accidentally
tries to connect.
"""

from __future__ import annotations

import sys
from types import ModuleType


try:
    import pymysql  # noqa: F401
except ModuleNotFoundError:
    pymysql_stub = ModuleType("pymysql")
    cursors_stub = ModuleType("pymysql.cursors")

    class DictCursor:  # pragma: no cover - marker used only during imports
        pass

    def unexpected_connect(*args, **kwargs):
        raise AssertionError("Unit tests must mock database connections")

    cursors_stub.DictCursor = DictCursor
    pymysql_stub.cursors = cursors_stub
    pymysql_stub.connect = unexpected_connect
    sys.modules["pymysql"] = pymysql_stub
    sys.modules["pymysql.cursors"] = cursors_stub
