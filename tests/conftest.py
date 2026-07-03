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


try:
    import fcntl  # noqa: F401
except ModuleNotFoundError:
    # The deployed containers provide fcntl.  The documented Windows test
    # runner does not, and these unit tests do not exercise cross-process file
    # locking, so a no-op shim keeps imports portable without changing runtime
    # application code.
    fcntl_stub = ModuleType("fcntl")
    fcntl_stub.LOCK_EX = 2
    fcntl_stub.LOCK_UN = 8
    fcntl_stub.flock = lambda *args, **kwargs: None
    sys.modules["fcntl"] = fcntl_stub
