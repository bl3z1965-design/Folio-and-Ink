BOOK_SQL = """
    SELECT b.book_id AS id, b.title, b.author_id, b.genre_id, b.isbn,
           p.publisher_name AS publisher, b.pub_year AS "year", b.pages,
           b.language, b.description, b.price, b.orig_price, b.stock,
           b.badge, b.cover_color, b.spine_color, b.image_path,
           b.is_active, b.is_featured, b.created_at,
           a.author_name, a.bio AS author_bio, g.genre_name
    FROM book b
    JOIN author a ON a.author_id = b.author_id
    JOIN genre g ON g.genre_id = b.genre_id
    LEFT JOIN publisher p ON p.publisher_id = b.publisher_id
"""

GENRE_SQL = """
    SELECT g.genre_id AS id, g.genre_name AS name, g.description, g.created_at,
           (SELECT COUNT(*) FROM book b WHERE b.genre_id = g.genre_id) AS book_count,
           (SELECT COUNT(*) FROM book b WHERE b.genre_id = g.genre_id AND b.is_active = 1) AS active_count
    FROM genre g
"""

AUTHOR_SQL = """
    SELECT a.author_id AS id, a.author_name AS name, a.bio, a.created_at,
           (SELECT COUNT(*) FROM book b WHERE b.author_id = a.author_id) AS book_count
    FROM author a
"""

ORDER_SQL = """
    SELECT o.order_id AS id, o.order_ref, c.customer_name, c.email, c.phone,
           o.ship_address AS address, o.ship_city AS city, o.ship_state AS state,
           o.ship_pincode AS pincode, o.payment_mode, o.status, o.notes,
           o.created_at, o.discount_pct,
           NVL(s.subtotal, 0) AS subtotal, NVL(s.discount, 0) AS discount,
           NVL(s.shipping, 0) AS shipping, NVL(s.tax, 0) AS tax,
           NVL(s.total, 0) AS total
    FROM orders o
    JOIN customer c ON c.customer_id = o.customer_id
    LEFT JOIN v_order_summary s ON s.order_id = o.order_id
"""

ITEM_SQL = """
    SELECT oi.order_item_id AS id, oi.order_id, oi.book_id,
           oi.book_title AS title, oi.book_author AS author,
           oi.unit_price AS price, oi.qty,
           oi.unit_price * oi.qty AS line_total
    FROM order_item oi
"""

REQUEST_SQL = """
    SELECT request_id AS id, requester_name AS name, email, phone, book_title,
           author_name, description, budget, ref_image, status, admin_note,
           created_at
    FROM book_request
"""

REVIEW_SQL = """
    SELECT r.review_id AS id, r.book_id, r.reviewer_name AS name,
           r.reviewer_email AS email, r.rating, r.body, r.is_visible,
           r.created_at, b.title AS book_title
    FROM review r
    LEFT JOIN book b ON b.book_id = r.book_id
"""

PROMO_SQL = """
    SELECT promo_id AS id, code, discount_pct, uses_left, is_active, created_at
    FROM promo_code
"""


def like(value):
    return "%" + value.lower() + "%"


def to_int(value, default=None):
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def get_or_create_publisher(conn, name):
    name = (name or "").strip()
    if not name:
        return None
    row = conn.execute(
        "SELECT publisher_id FROM publisher WHERE LOWER(publisher_name) = LOWER(?)",
        (name,),
    ).fetchone()
    if row:
        return row["publisher_id"]
    conn.execute("INSERT INTO publisher (publisher_name) VALUES (?)", (name,))
    return conn.execute(
        "SELECT publisher_id FROM publisher WHERE publisher_name = ?", (name,)
    ).fetchone()["publisher_id"]
