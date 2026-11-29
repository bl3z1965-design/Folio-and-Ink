"""
publicapp.py - Folio & Ink Public Site (Oracle)
Run on port 5000:  python publicapp.py
"""
import os
import math
import re
from datetime import datetime

import oracledb
from flask import (Flask, render_template, redirect, url_for,
                   request, flash, session, abort)
from flask_wtf.csrf import CSRFProtect

from db import get_db, init_db, db_error_message
from queries import (BOOK_SQL, ORDER_SQL, ITEM_SQL, REVIEW_SQL, like, to_int)
from uploads import save_image

app = Flask(__name__)
app.secret_key = os.getenv("PUBLIC_SECRET_KEY", "folioink-public-secret")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
CSRFProtect(app)

SHIPPING_THRESHOLD = 999
SHIPPING_COST = 79
TAX_RATE = 0.05
PER_PAGE = 12
EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


# -- Helpers ---------------------------------------------------------
def get_cart():
    raw = session.get("cart", {})
    if not raw:
        return [], 0
    conn = get_db()
    items = []
    try:
        for bid_str, qty in raw.items():
            book = conn.execute(BOOK_SQL + " WHERE b.book_id = ? AND b.is_active = 1",
                                (to_int(bid_str, -1),)).fetchone()
            if book:
                qty = min(qty, book["stock"])
                if qty > 0:
                    items.append({"book": book, "qty": qty,
                                  "line_total": book["price"] * qty})
    finally:
        conn.close()
    cart_count = sum(i["qty"] for i in items)
    return items, cart_count


def cart_summary(items):
    subtotal = sum(i["line_total"] for i in items)
    shipping = 0 if subtotal >= SHIPPING_THRESHOLD else SHIPPING_COST
    tax = round(subtotal * TAX_RATE)
    total = subtotal + shipping + tax
    return subtotal, shipping, tax, total


@app.context_processor
def inject_globals():
    _, cart_count = get_cart()
    conn = get_db()
    try:
        nav_genres = conn.execute("""
            SELECT g.genre_id AS id, g.genre_name AS name, COUNT(b.book_id) AS cnt
            FROM genre g LEFT JOIN book b ON b.genre_id = g.genre_id AND b.is_active = 1
            GROUP BY g.genre_id, g.genre_name
            HAVING COUNT(b.book_id) > 0
            ORDER BY g.genre_name
        """).fetchall()
    finally:
        conn.close()
    return dict(cart_count=cart_count, nav_genres=nav_genres, now=datetime.utcnow())


GENRE_COUNT_SQL = """
    SELECT g.genre_id AS id, g.genre_name AS name, g.description,
           (SELECT COUNT(*) FROM book b
            WHERE b.genre_id = g.genre_id AND b.is_active = 1) AS book_count,
           (SELECT COUNT(*) FROM book b
            WHERE b.genre_id = g.genre_id AND b.is_active = 1) AS cnt
    FROM genre g
"""


# -- HOMEPAGE --------------------------------------------------------
@app.route("/")
def home():
    conn = get_db()
    try:
        featured = conn.execute(
            BOOK_SQL + " WHERE b.is_active = 1 AND b.is_featured = 1"
            " ORDER BY b.created_at DESC, b.book_id DESC FETCH FIRST 8 ROWS ONLY").fetchall()
        genres = conn.execute(GENRE_COUNT_SQL + " ORDER BY book_count DESC, g.genre_name").fetchall()
        new_arrivals = conn.execute(
            BOOK_SQL + " WHERE b.is_active = 1"
            " ORDER BY b.created_at DESC, b.book_id DESC FETCH FIRST 4 ROWS ONLY").fetchall()
        return render_template("public/homepage.html",
            featured=featured, genres=genres, new_arrivals=new_arrivals)
    finally:
        conn.close()


# -- BOOKS CATALOGUE -------------------------------------------------
@app.route("/books")
def pub_books():
    conn = get_db()
    try:
        genre_id = request.args.get("genre", "")
        q = request.args.get("q", "").strip()
        sort = request.args.get("sort", "default")
        price_min = request.args.get("pmin", 0, type=int)
        price_max = request.args.get("pmax", 99999, type=int)
        page = request.args.get("page", 1, type=int)

        sql = (BOOK_SQL +
               " LEFT JOIN v_book_catalog vc ON vc.book_id = b.book_id"
               " WHERE b.is_active = 1")
        params = []
        if genre_id:
            sql += " AND b.genre_id = ?"
            params.append(to_int(genre_id, -1))
        if q:
            sql += " AND (LOWER(b.title) LIKE ? OR LOWER(a.author_name) LIKE ? OR LOWER(b.isbn) LIKE ?)"
            params += [like(q), like(q), like(q)]
        if price_min:
            sql += " AND b.price >= ?"
            params.append(price_min)
        if price_max < 99999:
            sql += " AND b.price <= ?"
            params.append(price_max)

        order_map = {
            "price-asc": "b.price ASC",
            "price-desc": "b.price DESC",
            "name-asc": "b.title ASC",
            "rating": "NVL(vc.avg_rating, 0) DESC, NVL(vc.review_count, 0) DESC, b.created_at DESC",
            "default": "b.is_featured DESC, b.created_at DESC",
        }

        total_count = conn.execute("SELECT COUNT(*) FROM (" + sql + ")", params).fetchone()[0]
        total_pages = max(1, math.ceil(total_count / PER_PAGE))
        page = max(1, min(page, total_pages))

        sql += " ORDER BY " + order_map.get(sort, "b.created_at DESC") + ", b.book_id"
        sql += f" OFFSET {(page - 1) * PER_PAGE} ROWS FETCH NEXT {PER_PAGE} ROWS ONLY"
        books = conn.execute(sql, params).fetchall()

        genres = conn.execute(GENRE_COUNT_SQL + " ORDER BY g.genre_name").fetchall()
        active_genre = None
        if genre_id:
            active_genre = conn.execute(
                "SELECT genre_id AS id, genre_name AS name, description FROM genre WHERE genre_id = ?",
                (to_int(genre_id, -1),)).fetchone()

        return render_template("public/books.html",
            books=books, genres=genres, active_genre=active_genre,
            q=q, sort=sort, price_min=price_min, price_max=price_max,
            page=page, total_pages=total_pages, total_count=total_count)
    finally:
        conn.close()


# -- BOOK DETAIL -----------------------------------------------------
@app.route("/books/<int:bid>")
def pub_book_detail(bid):
    conn = get_db()
    try:
        book = conn.execute(BOOK_SQL + " WHERE b.book_id = ? AND b.is_active = 1", (bid,)).fetchone()
        if not book:
            abort(404)

        reviews = conn.execute(
            REVIEW_SQL + " WHERE r.book_id = ? AND r.is_visible = 1"
            " ORDER BY r.created_at DESC, r.review_id DESC", (bid,)).fetchall()

        avg_rating = 0
        if reviews:
            avg_rating = conn.execute(
                "SELECT avg_rating FROM v_book_catalog WHERE book_id = ?", (bid,)).fetchone()["avg_rating"]

        related = conn.execute(
            BOOK_SQL + " WHERE b.is_active = 1 AND b.genre_id = ? AND b.book_id <> ?"
            " ORDER BY b.is_featured DESC, b.created_at DESC, b.book_id FETCH FIRST 4 ROWS ONLY",
            (book["genre_id"], bid)).fetchall()

        in_cart_qty = session.get("cart", {}).get(str(bid), 0)

        return render_template("public/book_detail.html",
            book=book, reviews=reviews, avg_rating=avg_rating,
            related=related, in_cart_qty=in_cart_qty)
    finally:
        conn.close()


# -- CART ------------------------------------------------------------
@app.route("/cart")
def pub_cart():
    items, _ = get_cart()
    subtotal, shipping, tax, total = cart_summary(items)
    return render_template("public/cart.html",
        items=items, subtotal=subtotal, shipping=shipping, tax=tax, total=total,
        shipping_threshold=SHIPPING_THRESHOLD)


@app.route("/cart/add/<int:bid>", methods=["POST"])
def cart_add(bid):
    qty = max(1, request.form.get("qty", 1, type=int))
    conn = get_db()
    try:
        book = conn.execute(
            "SELECT title, stock FROM book WHERE book_id = ? AND is_active = 1", (bid,)).fetchone()
        if not book or book["stock"] < 1:
            flash("This book is not available.", "danger")
            return redirect(request.referrer or url_for("pub_books"))

        cart = session.get("cart", {})
        current = cart.get(str(bid), 0)
        cart[str(bid)] = min(current + qty, book["stock"])
        session["cart"] = cart
        flash(f"Added '{book['title']}' to your cart!", "success")
        return redirect(request.referrer or url_for("pub_cart"))
    finally:
        conn.close()


@app.route("/cart/update/<int:bid>", methods=["POST"])
def cart_update(bid):
    qty = request.form.get("qty", 1, type=int)
    cart = session.get("cart", {})
    if str(bid) in cart:
        if qty < 1:
            del cart[str(bid)]
        else:
            conn = get_db()
            try:
                book = conn.execute("SELECT stock FROM book WHERE book_id = ?", (bid,)).fetchone()
            finally:
                conn.close()
            cart[str(bid)] = min(qty, book["stock"] if book else qty)
        session["cart"] = cart
    return redirect(url_for("pub_cart"))


@app.route("/cart/remove/<int:bid>", methods=["POST"])
def cart_remove(bid):
    cart = session.get("cart", {})
    cart.pop(str(bid), None)
    session["cart"] = cart
    flash("Item removed from cart.", "info")
    return redirect(url_for("pub_cart"))


# -- PROMO CODE ------------------------------------------------------
@app.route("/cart/promo", methods=["POST"])
def cart_promo():
    code = request.form.get("code", "").strip().upper()
    conn = get_db()
    try:
        promo = conn.execute(
            "SELECT code, discount_pct FROM promo_code"
            " WHERE code = ? AND is_active = 1 AND uses_left > 0", (code,)).fetchone()
        if promo:
            session["promo"] = {"code": promo["code"], "pct": promo["discount_pct"]}
            flash(f"Promo '{code}' applied - {promo['discount_pct']}% off!", "success")
        else:
            session.pop("promo", None)
            flash("Invalid or expired promo code.", "danger")
        return redirect(url_for("pub_cart"))
    finally:
        conn.close()


# -- CHECKOUT --------------------------------------------------------
@app.route("/checkout", methods=["GET", "POST"])
def pub_checkout():
    items, cart_count = get_cart()
    if not items:
        flash("Your cart is empty.", "info")
        return redirect(url_for("pub_books"))

    subtotal, shipping, tax, total = cart_summary(items)
    promo = session.get("promo")
    discount = 0
    if promo:
        discount = round(subtotal * promo["pct"] / 100)
        total = max(0, total - discount)

    def render_checkout():
        return render_template("public/checkout.html",
            items=items, subtotal=subtotal, shipping=shipping,
            tax=tax, discount=discount, total=total, promo=promo)

    if request.method == "POST":
        fname = request.form.get("fname", "").strip()
        lname = request.form.get("lname", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()
        address = request.form.get("address", "").strip()
        city = request.form.get("city", "").strip()
        state = request.form.get("state", "").strip()
        pincode = request.form.get("pincode", "").strip()
        payment = request.form.get("payment", "COD")

        errors = []
        if not fname:
            errors.append("First name is required.")
        if not email or not EMAIL_RE.match(email):
            errors.append("A valid email is required.")
        if not address:
            errors.append("Address is required.")
        if not city:
            errors.append("City is required.")
        if not state:
            errors.append("State is required.")
        if not re.fullmatch(r"[0-9]{6}", pincode):
            errors.append("PIN code must be 6 digits.")
        if len(phone) > 15:
            errors.append("Phone number is too long.")
        if payment.upper() not in {"COD", "UPI", "CARD", "NETBANKING"}:
            errors.append("Choose a valid payment method.")

        if errors:
            for e in errors:
                flash(e, "danger")
            return render_checkout()

        conn = get_db()
        try:
            cur = conn.cursor()
            out_id = cur.var(oracledb.NUMBER)
            cur.callproc("create_order", [
                f"{fname} {lname}".strip(), email, phone or None,
                address, city, state, pincode, payment.upper(),
                promo["code"] if promo else None, out_id])
            oid = int(out_id.getvalue())
            for item in items:
                cur.callproc("add_order_item", [oid, item["book"]["id"], item["qty"]])
            conn.commit()
            order_ref = conn.execute(
                "SELECT order_ref FROM orders WHERE order_id = ?", (oid,)).fetchone()["order_ref"]
        except oracledb.DatabaseError as exc:
            conn.rollback()
            flash(db_error_message(exc), "danger")
            return render_checkout()
        finally:
            conn.close()

        session.pop("cart", None)
        session.pop("promo", None)
        flash(f"Order {order_ref} placed! Thank you, {fname}.", "success")
        return redirect(url_for("pub_order_success", ref=order_ref))

    return render_checkout()


# -- ORDER SUCCESS ---------------------------------------------------
@app.route("/order/success")
def pub_order_success():
    ref = request.args.get("ref", "")
    conn = get_db()
    try:
        order = conn.execute(ORDER_SQL + " WHERE o.order_ref = ?", (ref,)).fetchone()
        items = []
        if order:
            items = conn.execute(ITEM_SQL + " WHERE oi.order_id = ? ORDER BY oi.order_item_id",
                                 (order["id"],)).fetchall()
        return render_template("public/order_success.html", order=order, items=items)
    finally:
        conn.close()


# -- TRACK ORDER -----------------------------------------------------
@app.route("/track", methods=["GET", "POST"])
def pub_track():
    order = None
    items = []
    if request.method == "POST":
        ref = request.form.get("order_ref", "").strip().upper()
        email = request.form.get("email", "").strip().lower()
        conn = get_db()
        try:
            order = conn.execute(
                ORDER_SQL + " WHERE o.order_ref = ? AND LOWER(c.email) = ?",
                (ref, email)).fetchone()
            if order:
                items = conn.execute(
                    ITEM_SQL + " WHERE oi.order_id = ? ORDER BY oi.order_item_id",
                    (order["id"],)).fetchall()
            else:
                flash("No order found with those details.", "danger")
        finally:
            conn.close()
    return render_template("public/track.html", order=order, items=items)


# -- BOOK REQUEST ----------------------------------------------------
@app.route("/request", methods=["GET", "POST"])
def pub_book_request():
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        email = request.form.get("email", "").strip()
        phone = request.form.get("phone", "").strip()[:15] or None
        title = request.form.get("book_title", "").strip()[:200] or None
        author = request.form.get("author_name", "").strip()[:100] or None
        desc = request.form.get("description", "").strip()[:1000]
        budget = request.form.get("budget", "").strip()[:50] or None

        if not name or not email or not desc:
            flash("Name, email and description are required.", "danger")
            return render_template("public/book_request.html")

        ref_image = None
        if "ref_image" in request.files:
            ref_image = save_image(request.files["ref_image"], "requests")

        conn = get_db()
        try:
            conn.execute("""
                INSERT INTO book_request
                  (requester_name, email, phone, book_title, author_name, description, budget, ref_image)
                VALUES (?,?,?,?,?,?,?,?)
            """, (name[:100], email[:100], phone, title, author, desc, budget, ref_image))
            conn.commit()
            flash("Your request has been submitted! We'll be in touch within 24 hours.", "success")
            return redirect(url_for("pub_book_request"))
        except oracledb.DatabaseError as exc:
            conn.rollback()
            flash(db_error_message(exc), "danger")
            return render_template("public/book_request.html")
        finally:
            conn.close()

    return render_template("public/book_request.html")


# -- SUBMIT REVIEW ---------------------------------------------------
@app.route("/books/<int:bid>/review", methods=["POST"])
def pub_review_submit(bid):
    conn = get_db()
    try:
        book = conn.execute("SELECT book_id FROM book WHERE book_id = ? AND is_active = 1", (bid,)).fetchone()
        if not book:
            abort(404)
        name = request.form.get("name", "").strip()[:100]
        email = request.form.get("email", "").strip()[:100]
        rating = request.form.get("rating", 5, type=int)
        body = request.form.get("body", "").strip()[:1000]
        if not name or not email or not body or not (1 <= rating <= 5):
            flash("Please fill in all review fields.", "danger")
        else:
            conn.execute("""
                INSERT INTO review (book_id, reviewer_name, reviewer_email, rating, body)
                VALUES (?,?,?,?,?)
            """, (bid, name, email, rating, body))
            conn.commit()
            flash("Thank you! Your review will appear after moderation.", "success")
        return redirect(url_for("pub_book_detail", bid=bid))
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    app.run(host="0.0.0.0", debug=os.getenv("FLASK_DEBUG", "1") == "1", port=5000)
