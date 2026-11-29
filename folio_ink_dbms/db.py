import os
import re
import threading
from datetime import datetime

import oracledb

try:
    from dotenv import load_dotenv
    load_dotenv(os.path.join(os.path.dirname(__file__), ".env"))
except ImportError:
    pass

ORACLE_USER = os.getenv("ORACLE_USER", "folioink")
ORACLE_PASSWORD = os.getenv("ORACLE_PASSWORD", "folioink")
ORACLE_DSN = os.getenv("ORACLE_DSN", "localhost:1521/XEPDB1")

_pool = None
_pool_lock = threading.Lock()


def _get_pool():
    global _pool
    if _pool is None:
        with _pool_lock:
            if _pool is None:
                _pool = oracledb.create_pool(
                    user=ORACLE_USER,
                    password=ORACLE_PASSWORD,
                    dsn=ORACLE_DSN,
                    min=1,
                    max=5,
                    increment=1,
                )
    return _pool


def _qmark(sql):
    count = 0

    def repl(_):
        nonlocal count
        count += 1
        return ":" + str(count)

    return re.sub(r"\?", repl, sql)


def _convert(value):
    if isinstance(value, datetime):
        return value.strftime("%Y-%m-%d %H:%M:%S")
    return value


class Row(dict):
    def __init__(self, keys, values):
        values = [_convert(v) for v in values]
        super().__init__(zip(keys, values))
        self._values = values

    def __getitem__(self, key):
        if isinstance(key, int):
            return self._values[key]
        return super().__getitem__(key)


class Cursor:
    def __init__(self, cur):
        self._cur = cur
        desc = cur.description or []
        self._keys = [d[0].lower() for d in desc]

    def fetchone(self):
        row = self._cur.fetchone()
        return Row(self._keys, row) if row is not None else None

    def fetchall(self):
        return [Row(self._keys, r) for r in self._cur.fetchall()]

    @property
    def rowcount(self):
        return self._cur.rowcount


class Connection:
    def __init__(self, conn):
        self._conn = conn

    def execute(self, sql, params=()):
        cur = self._conn.cursor()
        cur.execute(_qmark(sql), list(params))
        return Cursor(cur)

    def cursor(self):
        return self._conn.cursor()

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        try:
            self._conn.close()
        except oracledb.Error:
            pass


def get_db():
    return Connection(_get_pool().acquire())


def db_error_message(exc):
    text = str(exc).strip().splitlines()[0] if str(exc).strip() else "Database error."
    match = re.search(r"ORA-200\d\d:\s*(.*)", text)
    if match:
        return match.group(1).strip().capitalize() + "."
    if "ORA-00001" in text:
        return "That value already exists."
    if "ORA-02290" in text:
        return "A value failed a validation rule."
    if "ORA-02291" in text:
        return "A referenced record does not exist."
    if "ORA-02292" in text:
        return "This record is in use and cannot be deleted."
    if "ORA-01400" in text:
        return "A required field is missing."
    return text


def init_db():
    conn = get_db()
    try:
        conn.execute("SELECT COUNT(*) FROM book").fetchone()
    except oracledb.DatabaseError as exc:
        if "ORA-00942" in str(exc):
            raise SystemExit(
                "Oracle tables not found. Run:  python seed.py"
            )
        raise
    finally:
        conn.close()
