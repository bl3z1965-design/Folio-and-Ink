"""
seed.py - create the Oracle schema, sample data, views, procedures and triggers.

Usage:
    python seed.py            # run database/folioink_oracle.sql on a fresh schema
    python seed.py --reset    # drop all Folio & Ink objects first, then recreate
"""
import os
import re
import sys

import oracledb

from db import get_db, db_error_message

SQL_FILE = os.path.join(os.path.dirname(__file__), "database", "folioink_oracle.sql")

DROP_STATEMENTS = (
    ["drop view " + v for v in ("v_top_rated_books", "v_low_stock", "v_order_summary", "v_book_catalog")]
    + ["drop procedure add_order_item", "drop procedure create_order", "drop function fn_order_total"]
    + ["drop table " + t + " purge" for t in (
        "book_price_audit", "review", "book_request", "order_item", "orders",
        "promo_code", "customer", "book", "publisher", "author", "genre")]
    + ["drop sequence seq_order_ref"]
)

_PLSQL_START = re.compile(r"create or replace (procedure|function|trigger)\b", re.I)


def split_statements(text):
    buf = []
    plsql = False
    for line in text.splitlines():
        stripped = line.strip()
        if not buf:
            if not stripped:
                continue
            plsql = bool(_PLSQL_START.match(stripped))
        if plsql:
            if stripped == "/":
                yield "\n".join(buf)
                buf = []
                continue
            buf.append(line)
        else:
            buf.append(line)
            if stripped.endswith(";"):
                yield "\n".join(buf).rstrip()[:-1]
                buf = []
    if buf:
        yield "\n".join(buf)


def reset(cur):
    for stmt in DROP_STATEMENTS:
        try:
            cur.execute(stmt)
        except oracledb.DatabaseError:
            pass
    print("Existing Folio & Ink objects dropped.")


def main():
    conn = get_db()
    cur = conn.cursor()
    try:
        if "--reset" in sys.argv:
            reset(cur)

        with open(SQL_FILE, encoding="utf-8") as fh:
            statements = list(split_statements(fh.read()))

        for stmt in statements:
            try:
                cur.execute(stmt)
            except oracledb.DatabaseError as exc:
                if "ORA-00955" in str(exc):
                    raise SystemExit("Objects already exist. Use:  python seed.py --reset")
                print("Failed statement:\n" + stmt[:300])
                raise SystemExit(db_error_message(exc))
        conn.commit()

        for table in ("genre", "author", "publisher", "book", "customer",
                      "orders", "order_item", "promo_code", "book_request", "review"):
            count = conn.execute("SELECT COUNT(*) FROM " + table).fetchone()[0]
            print(f"  {table:<14}{count}")
        print("Done.")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
