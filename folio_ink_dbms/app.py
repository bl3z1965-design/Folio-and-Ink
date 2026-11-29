"""
app.py - Folio & Ink Admin Panel (Oracle)
Run on port 5001:  python app.py
"""
import os
from datetime import datetime

import oracledb
from flask import Flask, render_template, redirect, url_for, request, flash, abort
from flask_wtf.csrf import CSRFProtect

from db import get_db, init_db, db_error_message
from queries import (BOOK_SQL, GENRE_SQL, AUTHOR_SQL, ORDER_SQL, ITEM_SQL,
                     REQUEST_SQL, REVIEW_SQL, PROMO_SQL, like, to_int,
                     get_or_create_publisher)
from uploads import save_image, delete_image

app = Flask(__name__)
app.secret_key = os.getenv("ADMIN_SECRET_KEY", "folioink-admin-secret")
app.config["MAX_CONTENT_LENGTH"] = 8 * 1024 * 1024
CSRFProtect(app)

ORDER_STATUSES = {"pending", "processing", "shipped", "delivered", "cancelled"}
REQUEST_STATUSES = {"pending", "sourcing", "fulfilled", "unavailable"}


@app.context_processor
def inject_globals():
    conn = get_db()
    try:
        pending_orders = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'").fetchone()[0]
        pending_requests = conn.execute("SELECT COUNT(*) FROM book_request WHERE status = 'pending'").fetchone()[0]
        pending_reviews = conn.execute("SELECT COUNT(*) FROM review WHERE is_visible = 0").fetchone()[0]
    finally:
        conn.close()
    return dict(
        pending_orders=pending_orders,
        pending_requests=pending_requests,
        pending_reviews=pending_reviews,
        now=datetime.utcnow(),
    )


def read_book_form():
    f = request.form
    return dict(
        title=f.get("title", "").strip(),
        author_id=to_int(f.get("author_id")),
        genre_id=to_int(f.get("genre_id")),
        isbn=f.get("isbn", "").strip() or None,
        publisher=f.get("publisher", "").strip(),
        year=to_int(f.get("year")),
        pages=to_int(f.get("pages")),
        language=f.get("language", "English").strip() or "English",
        description=f.get("description", "").strip() or None,
        price=f.get("price"),
        orig_price=f.get("orig_price") or None,
        stock=to_int(f.get("stock"), 0),
        badge=f.get("badge", "").strip() or None,
        cover_color=f.get("cover_color", "#2a3a4e"),
        spine_color=f.get("spine_color", "#1a2a3e"),
        is_featured=1 if f.get("is_featured") else 0,
        is_active=1 if f.get("is_active") else 0,
    )


# -- DASHBOARD -------------------------------------------------------
@app.route("/")
@app.route("/admin/")
@app.route("/admin/dashboard")
def dashboard():
    conn = get_db()
    try:
        total_books = conn.execute("SELECT COUNT(*) FROM book").fetchone()[0]
        active_books = conn.execute("SELECT COUNT(*) FROM book WHERE is_active = 1").fetchone()[0]
        total_orders = conn.execute("SELECT COUNT(*) FROM orders").fetchone()[0]
        total_revenue = conn.execute(
            "SELECT NVL(SUM(total), 0) FROM v_order_summary WHERE status <> 'cancelled'").fetchone()[0]
        orders_pending = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'pending'").fetchone()[0]
        orders_shipped = conn.execute("SELECT COUNT(*) FROM orders WHERE status = 'shipped'").fetchone()[0]
        low_stock = conn.execute(
            "SELECT book_id AS id, title, author_name, stock FROM v_low_stock ORDER BY stock ASC").fetchall()
        recent_orders = conn.execute(
            ORDER_SQL + " ORDER BY o.created_at DESC, o.order_id DESC FETCH FIRST 6 ROWS ONLY").fetchall()
        pending_req_list = conn.execute(
            REQUEST_SQL + " WHERE status = 'pending' ORDER BY created_at DESC, request_id DESC FETCH FIRST 5 ROWS ONLY").fetchall()
        genre_stats = conn.execute("""
            SELECT g.genre_name AS name, COUNT(b.book_id) AS cnt
            FROM genre g LEFT JOIN book b ON b.genre_id = g.genre_id AND b.is_active = 1
            GROUP BY g.genre_id, g.genre_name
            ORDER BY cnt DESC, g.genre_name
        """).fetchall()
        return render_template("admin/dashboard.html",
            total_books=total_books, active_books=active_books,
            total_orders=total_orders, total_revenue=total_revenue,
            orders_pending=orders_pending, orders_shipped=orders_shipped,
            low_stock_books=low_stock, recent_orders=recent_orders,
            pending_req_list=pending_req_list, genre_stats=genre_stats,
        )
    finally:
        conn.close()


# -- BOOKS -----------------------------------------------------------
@app.route("/admin/books")
def books():
    conn = get_db()
    try:
        q = request.args.get("q", "").strip()
        gid = request.args.get("genre", "")
        sql = BOOK_SQL + " WHERE 1 = 1"
        params = []
        if q:
            sql += " AND (LOWER(b.title) LIKE ? OR LOWER(a.author_name) LIKE ?)"
            params += [like(q), like(q)]
        if gid:
            sql += " AND b.genre_id = ?"
            params.append(to_int(gid, -1))
        sql += " ORDER BY b.created_at DESC, b.book_id DESC"
        all_books = conn.execute(sql, params).fetchall()
        genres = conn.execute(GENRE_SQL + " ORDER BY g.genre_name").fetchall()
        return render_template("admin/books.html",
            books=all_books, genres=genres, q=q, active_genre=gid)
    finally:
        conn.close()


@app.route("/admin/books/new", methods=["GET", "POST"])
def book_new():
    conn = get_db()
    try:
        genres = conn.execute(GENRE_SQL + " ORDER BY g.genre_name").fetchall()
        authors = conn.execute(AUTHOR_SQL + " ORDER BY a.author_name").fetchall()
        if request.method == "POST":
            d = read_book_form()
            if not d["title"] or not d["price"]:
                flash("Title and price are required.", "danger")
                return render_template("admin/book_form.html", book=None, genres=genres, authors=authors)
            if not d["author_id"] or not d["genre_id"]:
                flash("Author and genre are required.", "danger")
                return render_template("admin/book_form.html", book=None, genres=genres, authors=authors)

            image_path = save_image(request.files.get("cover"), "books")
            try:
                publisher_id = get_or_create_publisher(conn, d["publisher"])
                conn.execute("""
                    INSERT INTO book
                      (title, author_id, genre_id, publisher_id, isbn, pub_year, pages, language,
                       description, price, orig_price, stock, badge,
                       cover_color, spine_color, image_path, is_featured, is_active)
                    VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """, (d["title"], d["author_id"], d["genre_id"], publisher_id, d["isbn"],
                      d["year"], d["pages"], d["language"], d["description"],
                      float(d["price"]),
                      float(d["orig_price"]) if d["orig_price"] else None,
                      d["stock"], d["badge"], d["cover_color"], d["spine_color"],
                      image_path, d["is_featured"], d["is_active"]))
                conn.commit()
            except (oracledb.DatabaseError, ValueError) as exc:
                conn.rollback()
                delete_image(image_path)
                flash(db_error_message(exc) if isinstance(exc, oracledb.DatabaseError)
                      else "Price must be a number.", "danger")
                return render_template("admin/book_form.html", book=None, genres=genres, authors=authors)
            flash(f"Added: {d['title']}", "success")
            return redirect(url_for("books"))

        return render_template("admin/book_form.html", book=None, genres=genres, authors=authors)
    finally:
        conn.close()


@app.route("/admin/books/<int:bid>/edit", methods=["GET", "POST"])
def book_edit(bid):
    conn = get_db()
    try:
        book = conn.execute(BOOK_SQL + " WHERE b.book_id = ?", (bid,)).fetchone()
        genres = conn.execute(GENRE_SQL + " ORDER BY g.genre_name").fetchall()
        authors = conn.execute(AUTHOR_SQL + " ORDER BY a.author_name").fetchall()
        if not book:
            abort(404)

        if request.method == "POST":
            d = read_book_form()
            if not d["title"] or not d["price"]:
                flash("Title and price are required.", "danger")
                return render_template("admin/book_form.html", book=book, genres=genres, authors=authors)
            if not d["author_id"] or not d["genre_id"]:
                flash("Author and genre are required.", "danger")
                return render_template("admin/book_form.html", book=book, genres=genres, authors=authors)

            new_image = save_image(request.files.get("cover"), "books")
            image_path = new_image or book["image_path"]
            try:
                publisher_id = get_or_create_publisher(conn, d["publisher"])
                conn.execute("""
                    UPDATE book SET
                      title=?, author_id=?, genre_id=?, publisher_id=?, isbn=?,
                      pub_year=?, pages=?, language=?, description=?,
                      price=?, orig_price=?, stock=?, badge=?,
                      cover_color=?, spine_color=?, image_path=?,
                      is_featured=?, is_active=?
                    WHERE book_id=?
                """, (d["title"], d["author_id"], d["genre_id"], publisher_id, d["isbn"],
                      d["year"], d["pages"], d["language"], d["description"],
                      float(d["price"]),
                      float(d["orig_price"]) if d["orig_price"] else None,
                      d["stock"], d["badge"], d["cover_color"], d["spine_color"], image_path,
                      d["is_featured"], d["is_active"], bid))
                conn.commit()
            except (oracledb.DatabaseError, ValueError) as exc:
                conn.rollback()
                if new_image:
                    delete_image(new_image)
                flash(db_error_message(exc) if isinstance(exc, oracledb.DatabaseError)
                      else "Price must be a number.", "danger")
                return render_template("admin/book_form.html", book=book, genres=genres, authors=authors)
            if new_image and book["image_path"]:
                delete_image(book["image_path"])
            flash(f"Updated: {d['title']}", "success")
            return redirect(url_for("books"))

        return render_template("admin/book_form.html", book=book, genres=genres, authors=authors)
    finally:
        conn.close()


@app.route("/admin/books/<int:bid>/toggle", methods=["POST"])
def book_toggle(bid):
    conn = get_db()
    try:
        book = conn.execute("SELECT title, is_active FROM book WHERE book_id = ?", (bid,)).fetchone()
        if book:
            conn.execute("UPDATE book SET is_active = ? WHERE book_id = ?",
                         (0 if book["is_active"] else 1, bid))
            conn.commit()
            flash(f"{book['title']} {'activated' if not book['is_active'] else 'deactivated'}.", "success")
        return redirect(url_for("books"))
    finally:
        conn.close()


@app.route("/admin/books/<int:bid>/delete", methods=["POST"])
def book_delete(bid):
    conn = get_db()
    try:
        book = conn.execute("SELECT title, image_path FROM book WHERE book_id = ?", (bid,)).fetchone()
        if book:
            open_orders = conn.execute("""
                SELECT COUNT(DISTINCT o.order_id)
                FROM order_item oi JOIN orders o ON o.order_id = oi.order_id
                WHERE oi.book_id = ? AND o.status NOT IN ('delivered', 'cancelled')
            """, (bid,)).fetchone()[0]
            if open_orders > 0:
                flash(f"Cannot delete '{book['title']}' - it is in {open_orders} open order(s) "
                      "(pending, processing or shipped). Deactivate it, or delete it once "
                      "those orders are delivered or cancelled.", "danger")
                return redirect(url_for("books"))
            try:
                conn.execute("DELETE FROM review WHERE book_id = ?", (bid,))
                conn.execute("DELETE FROM book_price_audit WHERE book_id = ?", (bid,))
                conn.execute("DELETE FROM book WHERE book_id = ?", (bid,))
                conn.commit()
            except oracledb.DatabaseError as exc:
                conn.rollback()
                flash(db_error_message(exc), "danger")
                return redirect(url_for("books"))
            delete_image(book["image_path"])
            flash(f"Deleted: {book['title']}", "success")
        return redirect(url_for("books"))
    finally:
        conn.close()


# -- GENRES ----------------------------------------------------------
@app.route("/admin/genres", methods=["GET", "POST"])
def genres():
    conn = get_db()
    try:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            desc = request.form.get("description", "").strip() or None
            if not name:
                flash("Genre name is required.", "danger")
            else:
                exists = conn.execute(
                    "SELECT COUNT(*) FROM genre WHERE LOWER(genre_name) = LOWER(?)", (name,)).fetchone()[0]
                if exists:
                    flash(f"Genre '{name}' already exists.", "info")
                else:
                    try:
                        conn.execute("INSERT INTO genre (genre_name, description) VALUES (?,?)", (name, desc))
                        conn.commit()
                        flash(f"Genre '{name}' added.", "success")
                    except oracledb.DatabaseError as exc:
                        conn.rollback()
                        flash(db_error_message(exc), "danger")
            return redirect(url_for("genres"))

        all_genres = conn.execute(GENRE_SQL + " ORDER BY g.genre_name").fetchall()
        return render_template("admin/genres.html", genres=all_genres)
    finally:
        conn.close()


@app.route("/admin/genres/<int:gid>/delete", methods=["POST"])
def genre_delete(gid):
    conn = get_db()
    try:
        count = conn.execute("SELECT COUNT(*) FROM book WHERE genre_id = ?", (gid,)).fetchone()[0]
        if count > 0:
            flash(f"Cannot delete - {count} book(s) use this genre.", "danger")
        else:
            conn.execute("DELETE FROM genre WHERE genre_id = ?", (gid,))
            conn.commit()
            flash("Genre deleted.", "success")
        return redirect(url_for("genres"))
    finally:
        conn.close()


# -- AUTHORS ---------------------------------------------------------
@app.route("/admin/authors", methods=["GET", "POST"])
def authors():
    conn = get_db()
    try:
        if request.method == "POST":
            name = request.form.get("name", "").strip()
            bio = request.form.get("bio", "").strip() or None
            if not name:
                flash("Author name is required.", "danger")
            else:
                try:
                    conn.execute("INSERT INTO author (author_name, bio) VALUES (?,?)", (name, bio))
                    conn.commit()
                    flash(f"Author '{name}' added.", "success")
                except oracledb.DatabaseError as exc:
                    conn.rollback()
                    flash(db_error_message(exc), "danger")
            return redirect(url_for("authors"))

        all_authors = conn.execute(AUTHOR_SQL + " ORDER BY a.author_name").fetchall()
        return render_template("admin/authors.html", authors=all_authors)
    finally:
        conn.close()


# -- ORDERS ----------------------------------------------------------
@app.route("/admin/orders")
def orders():
    conn = get_db()
    try:
        status = request.args.get("status", "")
        q = request.args.get("q", "").strip()
        sql = ORDER_SQL + " WHERE 1 = 1"
        params = []
        if status:
            sql += " AND o.status = ?"
            params.append(status)
        if q:
            sql += " AND (LOWER(o.order_ref) LIKE ? OR LOWER(c.customer_name) LIKE ? OR LOWER(c.email) LIKE ?)"
            params += [like(q), like(q), like(q)]
        sql += " ORDER BY o.created_at DESC, o.order_id DESC"
        all_orders = conn.execute(sql, params).fetchall()
        return render_template("admin/orders.html", orders=all_orders,
                               active_status=status, q=q)
    finally:
        conn.close()


@app.route("/admin/orders/<int:oid>")
def order_detail(oid):
    conn = get_db()
    try:
        order = conn.execute(ORDER_SQL + " WHERE o.order_id = ?", (oid,)).fetchone()
        if not order:
            abort(404)
        items = conn.execute(ITEM_SQL + " WHERE oi.order_id = ? ORDER BY oi.order_item_id", (oid,)).fetchall()
        return render_template("admin/order_detail.html", order=order, items=items)
    finally:
        conn.close()


@app.route("/admin/orders/<int:oid>/status", methods=["POST"])
def order_status(oid):
    conn = get_db()
    try:
        new_status = request.form.get("status")
        if new_status not in ORDER_STATUSES:
            flash("Invalid status.", "danger")
        else:
            conn.execute("UPDATE orders SET status = ? WHERE order_id = ?", (new_status, oid))
            conn.commit()
            flash(f"Order status updated to: {new_status}", "success")
        return redirect(url_for("order_detail", oid=oid))
    finally:
        conn.close()


# -- BOOK REQUESTS ---------------------------------------------------
@app.route("/admin/requests")
def book_requests():
    conn = get_db()
    try:
        status = request.args.get("status", "")
        sql = REQUEST_SQL + " WHERE 1 = 1"
        params = []
        if status:
            sql += " AND status = ?"
            params.append(status)
        sql += " ORDER BY created_at DESC, request_id DESC"
        reqs = conn.execute(sql, params).fetchall()
        return render_template("admin/requests.html", requests=reqs, active_status=status)
    finally:
        conn.close()


@app.route("/admin/requests/<int:rid>", methods=["GET", "POST"])
def request_detail(rid):
    conn = get_db()
    try:
        req = conn.execute(REQUEST_SQL + " WHERE request_id = ?", (rid,)).fetchone()
        if not req:
            abort(404)
        if request.method == "POST":
            new_status = request.form.get("status")
            note = request.form.get("admin_note", "").strip()[:300] or None
            if new_status not in REQUEST_STATUSES:
                flash("Invalid status.", "danger")
                return redirect(url_for("request_detail", rid=rid))
            conn.execute("UPDATE book_request SET status = ?, admin_note = ? WHERE request_id = ?",
                         (new_status, note, rid))
            conn.commit()
            flash("Request updated.", "success")
            return redirect(url_for("book_requests"))
        return render_template("admin/request_detail.html", req=req)
    finally:
        conn.close()


# -- REVIEWS ---------------------------------------------------------
@app.route("/admin/reviews")
def reviews():
    conn = get_db()
    try:
        visible = request.args.get("visible", "")
        sql = REVIEW_SQL + " WHERE 1 = 1"
        params = []
        if visible != "":
            sql += " AND r.is_visible = ?"
            params.append(to_int(visible, 0))
        sql += " ORDER BY r.created_at DESC, r.review_id DESC"
        all_reviews = conn.execute(sql, params).fetchall()
        return render_template("admin/reviews.html", reviews=all_reviews, active_visible=visible)
    finally:
        conn.close()


@app.route("/admin/reviews/<int:rid>/toggle", methods=["POST"])
def review_toggle(rid):
    conn = get_db()
    try:
        rev = conn.execute("SELECT is_visible FROM review WHERE review_id = ?", (rid,)).fetchone()
        if rev:
            conn.execute("UPDATE review SET is_visible = ? WHERE review_id = ?",
                         (0 if rev["is_visible"] else 1, rid))
            conn.commit()
            flash("Review visibility updated.", "success")
        return redirect(url_for("reviews"))
    finally:
        conn.close()


@app.route("/admin/reviews/<int:rid>/delete", methods=["POST"])
def review_delete(rid):
    conn = get_db()
    try:
        conn.execute("DELETE FROM review WHERE review_id = ?", (rid,))
        conn.commit()
        flash("Review deleted.", "success")
        return redirect(url_for("reviews"))
    finally:
        conn.close()


# -- PROMO CODES -----------------------------------------------------
@app.route("/admin/promos", methods=["GET", "POST"])
def promos():
    conn = get_db()
    try:
        if request.method == "POST":
            code = request.form.get("code", "").strip().upper()
            pct = to_int(request.form.get("discount_pct"), 10)
            uses = to_int(request.form.get("uses_left"), 100)
            if not code:
                flash("Code is required.", "danger")
            elif not 1 <= pct <= 100:
                flash("Discount must be between 1 and 100.", "danger")
            elif uses < 0:
                flash("Uses left cannot be negative.", "danger")
            else:
                exists = conn.execute(
                    "SELECT COUNT(*) FROM promo_code WHERE code = ?", (code,)).fetchone()[0]
                if exists:
                    flash(f"Promo code '{code}' already exists.", "info")
                else:
                    try:
                        conn.execute(
                            "INSERT INTO promo_code (code, discount_pct, uses_left) VALUES (?,?,?)",
                            (code, pct, uses))
                        conn.commit()
                        flash(f"Promo code '{code}' added.", "success")
                    except oracledb.DatabaseError as exc:
                        conn.rollback()
                        flash(db_error_message(exc), "danger")
            return redirect(url_for("promos"))

        all_promos = conn.execute(PROMO_SQL + " ORDER BY created_at DESC, promo_id DESC").fetchall()
        return render_template("admin/promos.html", promos=all_promos)
    finally:
        conn.close()


@app.route("/admin/promos/<int:pid>/toggle", methods=["POST"])
def promo_toggle(pid):
    conn = get_db()
    try:
        p = conn.execute("SELECT is_active FROM promo_code WHERE promo_id = ?", (pid,)).fetchone()
        if p:
            conn.execute("UPDATE promo_code SET is_active = ? WHERE promo_id = ?",
                         (0 if p["is_active"] else 1, pid))
            conn.commit()
        return redirect(url_for("promos"))
    finally:
        conn.close()


if __name__ == "__main__":
    init_db()
    app.run(debug=os.getenv("FLASK_DEBUG", "1") == "1", port=5001)
