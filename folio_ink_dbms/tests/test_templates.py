import pytest

import app as admin_app
import publicapp


class V(int):
    def __new__(cls, value=1):
        return super().__new__(cls, value)

    def __len__(self):
        return 5

    def split(self, *args):
        return ["Sample", "Name"]

    def __getitem__(self, item):
        return "2026-11-17 09:30:05"[item]

    def __str__(self):
        return "Sample"


class FakeRow(dict):
    def __init__(self):
        super().__init__(_placeholder=1)

    def __getitem__(self, key):
        return V(3) if isinstance(key, int) else V(1)

    def get(self, key, default=None):
        return V(1)


class FakeCursor:
    def fetchone(self):
        return FakeRow()

    def fetchall(self):
        return [FakeRow(), FakeRow()]


class FakeConn:
    def execute(self, sql, params=()):
        return FakeCursor()

    def cursor(self):
        raise AssertionError("not used in GET tests")

    def commit(self):
        pass

    def rollback(self):
        pass

    def close(self):
        pass


@pytest.fixture()
def public_client(monkeypatch):
    monkeypatch.setattr(publicapp, "get_db", lambda: FakeConn())
    publicapp.app.config["TESTING"] = True
    with publicapp.app.test_client() as c:
        with c.session_transaction() as s:
            s["cart"] = {"1": 2}
        yield c


@pytest.fixture()
def admin_client(monkeypatch):
    monkeypatch.setattr(admin_app, "get_db", lambda: FakeConn())
    admin_app.app.config["TESTING"] = True
    with admin_app.app.test_client() as c:
        yield c


PUBLIC_PAGES = ["/", "/books", "/books?sort=rating&genre=1&q=a", "/books/1", "/cart",
                "/checkout", "/track", "/request", "/order/success?ref=FI-100001"]

ADMIN_PAGES = ["/", "/admin/books", "/admin/books/new", "/admin/books/1/edit",
               "/admin/genres", "/admin/authors", "/admin/orders", "/admin/orders/1",
               "/admin/requests", "/admin/requests/1", "/admin/reviews", "/admin/promos"]


@pytest.mark.parametrize("path", PUBLIC_PAGES)
def test_public_pages_render(public_client, path):
    resp = public_client.get(path)
    assert resp.status_code == 200, path


@pytest.mark.parametrize("path", ADMIN_PAGES)
def test_admin_pages_render(admin_client, path):
    resp = admin_client.get(path)
    assert resp.status_code == 200, path


def test_post_forms_carry_csrf_token(public_client):
    html = public_client.get("/checkout").get_data(as_text=True)
    assert 'name="csrf_token"' in html


def test_post_without_csrf_token_is_rejected(public_client):
    publicapp.app.config["WTF_CSRF_ENABLED"] = True
    resp = public_client.post("/cart/remove/1")
    assert resp.status_code == 400


def test_books_page_offers_rating_sort(public_client):
    html = public_client.get("/books").get_data(as_text=True)
    assert 'value="rating"' in html
