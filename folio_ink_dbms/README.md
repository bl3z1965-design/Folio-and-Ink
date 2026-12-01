# Folio & Ink - DBMS Mini Project (Flask + Oracle)

Folio & Ink is an online bookstore built with Flask and Oracle Database. It has a public shop (port 5000) and a separate admin panel (port 5001), both running on an Oracle 3NF schema with views, procedures, a function and triggers.

## Team

- Tushar
- Ujjwal Sharma
- Vishal Thapa

## Requirements

### Software

| Requirement | Version | Notes |
|---|---|---|
| Oracle Database Express Edition (XE) | 18c or later | The pluggable database `XEPDB1` must be available |
| Python | 3.9 or later | Add Python to PATH during installation |
| pip | Latest | Comes with Python |
| Web browser | Any current version | For the shop and the admin panel |
| Git | Optional | Only needed to clone the repository |

### Python packages

All packages are listed in `requirements.txt` and are installed in step 3 of the setup. They include Flask, the Oracle database driver and Pillow (used for image upload validation and resizing). `pytest` is needed only to run the tests.

### System

- Windows, Linux or macOS. Oracle XE is officially supported on Windows and Linux; on macOS, run Oracle XE in a container or a virtual machine.
- At least 2 GB of free RAM and about 10 GB of free disk space for Oracle XE.
- Ports 5000 (public shop), 5001 (admin panel) and 1521 (Oracle listener) must be free.

## Setup

### 1. Install the prerequisites

1. Install Oracle Database XE and note the password you set for the `SYS`/`SYSTEM` accounts.
2. Install Python 3.9 or later.
3. Confirm the installations:

   ```
   python --version
   pip --version
   ```

4. Make sure the Oracle listener and database services are running (on Windows, check `OracleServiceXE` and `OracleOraDB..TNSListener` in Services).

### 2. Get the project

```
git clone <repository-url>
cd <project-folder>
```

If you received the project as a ZIP file, extract it and open a terminal in the extracted folder.

### 3. Create the database user

Connect as `SYSTEM` to the pluggable database `XEPDB1` and run the user setup script. It creates the `folioink` user.

```
sqlplus system@localhost:1521/XEPDB1 @database/setup_user.sql
```

Enter the `SYSTEM` password when prompted.

### 4. Create a virtual environment (recommended)

```
python -m venv venv
```

Activate it:

- Windows: `venv\Scripts\activate`
- Linux / macOS: `source venv/bin/activate`

### 5. Install the Python dependencies

```
pip install -r requirements.txt
```

### 6. Configure the environment

Copy `.env.example` to `.env` and adjust the Oracle credentials if they differ from your installation (user, password, host, port and service name).

- Windows: `copy .env.example .env`
- Linux / macOS: `cp .env.example .env`

### 7. Create and seed the database

```
python seed.py
```

This runs `database/folioink_oracle.sql`, which creates the tables, views, procedures, function and triggers, and loads the sample data. To drop everything and rebuild from scratch:

```
python seed.py --reset
```

### 8. Run the applications

Open two terminals (with the virtual environment activated in each).

Public shop:

```
python publicapp.py
```

Open http://localhost:5000

Admin panel:

```
python app.py
```

Open http://localhost:5001

### Using Oracle LiveSQL instead

The same SQL can be pasted into Oracle LiveSQL: `database/folioink_oracle.sql`. This is useful for demonstrating the schema, views, procedures and triggers without a local installation. The Flask apps still need a local Oracle database.

## Troubleshooting

| Problem | What to check |
|---|---|
| Cannot connect to the database | Confirm that the Oracle services and listener are running, and that host, port and service name (`XEPDB1`) in `.env` are correct |
| Invalid username/password | Re-run `database/setup_user.sql` as `SYSTEM`, and make sure `.env` matches the `folioink` credentials |
| Tables or objects already exist | Run `python seed.py --reset` to rebuild the schema |
| Port already in use | Close the program using port 5000 or 5001, or stop the earlier run of the app |
| `pip install` fails | Upgrade pip with `python -m pip install --upgrade pip` and try again |

## Project Structure

- `db.py` - Oracle connection pool, row wrapper, error messages
- `queries.py` - shared SELECT fragments (column aliases keep the templates unchanged)
- `uploads.py` - image upload validation and resizing (Pillow)
- `seed.py` - runs `database/folioink_oracle.sql`
- `app.py` / `publicapp.py` - admin and public Flask apps
- `database/` - Oracle script and user setup
- `tests/` - pytest suite

## How the App Uses the Database

- Checkout calls `create_order` and `add_order_item` (PL/SQL) in one transaction
- Stock is reduced by `trg_order_item_stock` and restored by `trg_order_cancel_restock`
- Order totals come from `v_order_summary`; low stock from `v_low_stock`
- Catalogue rating sort and book rating use `v_book_catalog`
- Price changes are logged by `trg_book_price_audit`
- Promo codes are deactivated by `trg_promo_deactivate` when `uses_left` reaches 0

## Tests

```
python -m pytest
```

Runs without a database.

```
ORACLE_TEST=1 python -m pytest
```

Adds the Oracle integration tests. On Windows (Command Prompt), use:

```
set ORACLE_TEST=1
python -m pytest
```

## Authors

Tushar, Ujjwal Sharma and Vishal Thapa
