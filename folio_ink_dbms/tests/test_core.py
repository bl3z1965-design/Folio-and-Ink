from datetime import datetime

import db
import publicapp
import queries
import seed


def test_qmark_numbers_placeholders():
    assert db._qmark("SELECT * FROM t WHERE a = ? AND b = ?") == "SELECT * FROM t WHERE a = :1 AND b = :2"


def test_row_supports_key_and_index_and_dates():
    row = db.Row(["id", "created_at"], [7, datetime(2026, 11, 17, 9, 30, 5)])
    assert row["id"] == 7
    assert row[0] == 7
    assert row["created_at"][:10] == "2026-11-17"
    assert row["created_at"][:16] == "2026-11-17 09:30"


def test_cart_summary_free_shipping_threshold():
    items = [{"line_total": 1000}]
    assert publicapp.cart_summary(items) == (1000, 0, 50, 1050)


def test_cart_summary_charges_shipping_below_threshold():
    items = [{"line_total": 748}]
    assert publicapp.cart_summary(items) == (748, 79, 37, 864)


def test_like_and_to_int_helpers():
    assert queries.like("Sapiens") == "%sapiens%"
    assert queries.to_int("12") == 12
    assert queries.to_int("x", 5) == 5


def test_db_error_message_extracts_custom_errors():
    assert db.db_error_message(Exception("ORA-20003: insufficient stock\nORA-06512: at ...")) == "Insufficient stock."
    assert "already exists" in db.db_error_message(Exception("ORA-00001: unique constraint violated"))


def test_seed_splitter_handles_plsql_blocks():
    text = (
        "create table t (a number);\n\n"
        "insert into t values (1);\n"
        "create or replace trigger trg_x\nafter insert on t\nbegin\n    null;\nend;\n/\n\n"
        "commit;\n"
    )
    parts = list(seed.split_statements(text))
    assert len(parts) == 4
    assert parts[0].startswith("create table t")
    assert parts[2].rstrip().endswith("end;")
    assert parts[3] == "commit"


def test_full_script_splits_into_expected_objects():
    with open(seed.SQL_FILE, encoding="utf-8") as fh:
        parts = list(seed.split_statements(fh.read()))
    lowered = [p.strip().lower() for p in parts]
    assert sum(p.startswith("create table") for p in lowered) == 11
    assert sum(p.startswith("create or replace trigger") for p in lowered) == 4
    assert sum(p.startswith("create or replace view") for p in lowered) == 4
    assert sum(p.startswith("create or replace procedure") for p in lowered) == 2
    assert sum(p.startswith("insert into book ") for p in lowered) == 12
