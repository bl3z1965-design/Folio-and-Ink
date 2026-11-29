import os

import oracledb
import pytest

import db

pytestmark = pytest.mark.skipif(
    os.getenv("ORACLE_TEST") != "1",
    reason="set ORACLE_TEST=1 to run against a seeded Oracle schema",
)


@pytest.fixture()
def conn():
    c = db.get_db()
    yield c
    c.rollback()
    c.close()


def place_order(conn, book_id, qty, promo=None):
    cur = conn.cursor()
    out = cur.var(oracledb.NUMBER)
    cur.callproc("create_order", ["Test User", "t@example.com", None, "1 Road",
                                  "Mumbai", "Maharashtra", "400001", "UPI", promo, out])
    oid = int(out.getvalue())
    cur.callproc("add_order_item", [oid, book_id, qty])
    return oid


def stock(conn, book_id):
    return conn.execute("SELECT stock FROM book WHERE book_id = ?", (book_id,)).fetchone()[0]


def test_order_reduces_stock_and_cancel_restores_it(conn):
    before = stock(conn, 1)
    oid = place_order(conn, 1, 2)
    assert stock(conn, 1) == before - 2
    conn.execute("UPDATE orders SET status = 'cancelled' WHERE order_id = ?", (oid,))
    assert stock(conn, 1) == before


def test_insufficient_stock_is_rejected(conn):
    with pytest.raises(oracledb.DatabaseError) as exc:
        place_order(conn, 1, 100000)
    assert "ORA-20003" in str(exc.value)


def test_invalid_promo_is_rejected(conn):
    with pytest.raises(oracledb.DatabaseError) as exc:
        place_order(conn, 1, 1, promo="NOPE")
    assert "ORA-20001" in str(exc.value)


def test_price_change_is_audited(conn):
    conn.execute("UPDATE book SET price = price + 1 WHERE book_id = 1")
    count = conn.execute("SELECT COUNT(*) FROM book_price_audit WHERE book_id = 1").fetchone()[0]
    assert count == 1


def test_promo_deactivates_when_uses_reach_zero(conn):
    conn.execute("UPDATE promo_code SET uses_left = 0 WHERE code = 'FOLIO15'")
    active = conn.execute("SELECT is_active FROM promo_code WHERE code = 'FOLIO15'").fetchone()[0]
    assert active == 0


def test_duplicate_isbn_violates_constraint(conn):
    isbn = conn.execute("SELECT isbn FROM book WHERE book_id = 1").fetchone()[0]
    with pytest.raises(oracledb.IntegrityError):
        conn.execute("""INSERT INTO book (title, author_id, genre_id, isbn, price)
                        VALUES ('Dup', 1, 1, ?, 100)""", (isbn,))


def test_order_summary_view_applies_totals(conn):
    oid = place_order(conn, 1, 1)
    row = conn.execute("SELECT subtotal, shipping, tax, total FROM v_order_summary WHERE order_id = ?",
                       (oid,)).fetchone()
    assert row["total"] == row["subtotal"] + row["shipping"] + row["tax"]


def test_book_in_delivered_order_can_be_deleted_and_history_is_kept(conn):
    oid = place_order(conn, 3, 1)
    conn.execute("UPDATE orders SET status = 'delivered' WHERE order_id = ?", (oid,))
    title = conn.execute("SELECT title FROM book WHERE book_id = 3").fetchone()[0]
    conn.execute("DELETE FROM review WHERE book_id = 3")
    conn.execute("DELETE FROM book_price_audit WHERE book_id = 3")
    conn.execute("DELETE FROM book WHERE book_id = 3")
    row = conn.execute("SELECT book_id, book_title FROM order_item WHERE order_id = ?", (oid,)).fetchone()
    assert row["book_id"] is None
    assert row["book_title"] == title


def test_two_deleted_books_in_one_order_do_not_clash(conn):
    oid = place_order(conn, 3, 1)
    conn.cursor().callproc("add_order_item", [oid, 4, 1])
    conn.execute("DELETE FROM review WHERE book_id IN (3, 4)")
    conn.execute("DELETE FROM book_price_audit WHERE book_id IN (3, 4)")
    conn.execute("DELETE FROM book WHERE book_id IN (3, 4)")
    count = conn.execute("SELECT COUNT(*) FROM order_item WHERE order_id = ? AND book_id IS NULL",
                         (oid,)).fetchone()[0]
    assert count == 2


def test_foreign_key_violation_on_invalid_order(conn):
    with pytest.raises(oracledb.IntegrityError) as exc:
        conn.execute("""INSERT INTO order_item (order_id, book_id, book_title, book_author, unit_price, qty)
                        VALUES (999999, 1, 'x', 'y', 100, 1)""")
    assert "ORA-02291" in str(exc.value)


def test_check_constraint_rejects_non_positive_price(conn):
    with pytest.raises(oracledb.IntegrityError) as exc:
        conn.execute("""INSERT INTO book (title, author_id, genre_id, price)
                        VALUES ('Bad Price', 1, 1, 0)""")
    assert "ORA-02290" in str(exc.value)


def test_unique_constraint_rejects_duplicate_customer_email(conn):
    with pytest.raises(oracledb.IntegrityError) as exc:
        conn.execute("""INSERT INTO customer (customer_name, email)
                        VALUES ('Dup', 'priya@example.com')""")
    assert "ORA-00001" in str(exc.value)
