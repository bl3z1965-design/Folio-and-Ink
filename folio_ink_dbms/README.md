# Folio & Ink - DBMS mini project (Flask + Oracle)

Online bookstore with a public shop (port 5000) and an admin panel (port 5001),
running on an Oracle 3NF schema with views, procedures, a function and triggers.

## Setup
1. Install Oracle Database XE and Python 3.9+.
2. As SYSTEM, run database/setup_user.sql (creates the folioink user in XEPDB1).
3. pip install -r requirements.txt
4. Copy .env.example to .env and adjust the Oracle credentials if needed.
5. python seed.py            (use  python seed.py --reset  to rebuild)
6. python publicapp.py       -> http://localhost:5000
   python app.py             -> http://localhost:5001

The same SQL can be pasted into Oracle LiveSQL: database/folioink_oracle.sql

## Files
- db.py          Oracle connection pool, row wrapper, error messages
- queries.py     shared SELECT fragments (column aliases keep the templates unchanged)
- uploads.py     image upload validation and resizing (Pillow)
- seed.py        runs database/folioink_oracle.sql
- app.py / publicapp.py   admin and public Flask apps
- database/      Oracle script and user setup
- tests/         pytest suite

## How the app uses the database
- Checkout calls create_order and add_order_item (PL/SQL) in one transaction
- Stock is reduced by trg_order_item_stock and restored by trg_order_cancel_restock
- Order totals come from v_order_summary; low stock from v_low_stock
- Catalogue rating sort and book rating use v_book_catalog
- Price changes are logged by trg_book_price_audit
- Promo codes are deactivated by trg_promo_deactivate when uses_left reaches 0

## Tests
python -m pytest                       (no database needed)
ORACLE_TEST=1 python -m pytest         (adds the Oracle integration tests)
