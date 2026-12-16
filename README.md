# Hotel Text-to-SQL

Ask a hotel database questions in Arabic. The app turns the question into SQL,
checks that the SQL is read-only, runs it, and answers in Arabic.

## Pipeline

1. `app/schema.py`     - which tables and columns the model is allowed to see
2. `app/generator.py`  - question -> SQL (LangChain + Gemini)
3. `app/validator.py`  - is this SQL safe to run? (SELECT only)
4. `app/db.py`         - connection and safe execution (timeout, row cap)
5. `app/answer.py`     - rows -> Arabic answer
6. `app/ui.py`         - Streamlit page
7. `evaluation/`       - questions with known answers, and the scoring script

## Requirements

- Python 3.11 or newer. The current releases of `streamlit`, `pyodbc` and `langchain-google-genai` all require 3.11+.
- Microsoft ODBC Driver 18 for SQL Server. `app/db.py` hardcodes `DRIVER={ODBC Driver 18 for SQL Server}`, so the driver name has to match exactly. Installer: https://learn.microsoft.com/en-us/sql/connect/odbc/download-odbc-driver-for-sql-server
  On Debian/Ubuntu, `pyodbc` also needs `unixodbc-dev` to build.
- A SQL Server instance with the `HOTEL` database and the five views under [Database](#database).
- A Google AI Studio API key for a Gemini model.

Confirm the driver is installed before anything else:

```
odbcinst -q -d -n "ODBC Driver 18 for SQL Server"
```

## Setup

From the repo root:

```
git clone https://github.com/hisham-samir/Hotel-Text-to-SQL
cd Hotel-Text-to-SQL

python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

`requirements.txt` is not pinned, so this installs the current releases.

conda works too: `conda create -n hotel-tsql python=3.12`, then `conda activate hotel-tsql` before `pip install`. Note that `.vscode/settings.json` sets VS Code's default environment manager to conda, so VS Code will not pick up a plain venv unless you select the interpreter yourself.

## Environment

Supply the variables below directly in your environment, or put them in a file named `.env` in the repo root. `.env` is git-ignored and is loaded by `python-dotenv`. If a variable is already set in the environment, that value takes precedence.

```
# SQL Server
DB_SERVER=localhost,1433
DB_NAME=HOTEL
DB_USER=hotel_app
DB_PASSWORD=<password-for-hotel_app>

# Google Gemini
GEMINI_MODEL=<gemini-model-id>
GOOGLE_API_KEY=<google-ai-studio-api-key>
```

- `DB_SERVER` uses SQL Server's `host,port` form. If SQL Server runs in Docker and the app runs on the host, publish the container's port `1433` to the host (for a local-only demo, use `-p 127.0.0.1:1433:1433`). If you publish to a different host port, use that port in `DB_SERVER`.
- `DB_USER` should be the read-only login from [Database](#database), not an admin account.
- `GEMINI_MODEL` is passed straight to `ChatGoogleGenerativeAI`, so use a model id your key can call.
- `GOOGLE_API_KEY` is read by `langchain-google-genai`, not by this code; `GEMINI_API_KEY` works as a fallback name.
- The connection string is built in `app/db.py` with `TrustServerCertificate=yes`, so a container using a self-signed certificate connects without extra settings.
- A missing database value fails at connect time with `Missing database settings in .env: <names>`.

## Database

The database is provisioned on the machine that runs the app. **This repository does not include a database dump, a backup or a seed script**, so a fresh clone has nothing to connect to until you create the database and the views yourself.

### The five views

The app never reads base tables. `app/schema.py` restricts the model to `ALLOWED_TABLES`, and every query runs against those five views:

| View | Contents |
| --- | --- |
| `dbo.vw_Reservation_Hotel` | reservations with their hotel and dates: `Reservation_id`, `Hotel_id`, `Hotel_name`, `City`, `Booking_date`, `Check_in_date`, `nights`, `rooms_booked`, `total_guests`, `room_charge`, `nightly_rate_total`, `Reservation_status` |
| `dbo.vw_Room_Hotel` | rooms with their hotel, including `Room_status` |
| `dbo.vw_Payment_Detail` | payments with `Payment_id`, `Amount`, `Payment_method`, `Payment_status` |
| `dbo.vw_Service_Delivery_Line` | one row per service delivered, joined to the hotel |
| `dbo.vw_Hotel_Summary` | one row per hotel: `Hotel_id`, `Hotel_name`, `City`, plus the current totals `available_rooms` and `reservation_count` |

The column names are part of the contract. `app/schema.py` reads them from `INFORMATION_SCHEMA.COLUMNS` at runtime, and `app/generator.py` names `Booking_date`, `Check_in_date`, `nights`, `rooms_booked`, `total_guests`, `room_charge`, `nightly_rate_total`, `available_rooms` and `reservation_count` in its prompt, so a view built with different names hands the model a schema that does not match its instructions. `get_allowed_values()` also reads the distinct values of `Reservation_status`, `Room_status`, `Payment_status`, `Payment_method` and `City`; when a view lacks one of those columns it logs a `[schema] skipped ...` line and the prompt goes out without that column's values.

Keep text values in English (`City = 'Cairo'`): the prompt tells the model to translate Arabic names before filtering.

### Read-only login

The app connects as a login that can only read those five views. The keyword guards in `app/validator.py` and `app/db.py` are a second layer; the database permissions are the wall. Run this once against the `HOTEL` database:

```sql
CREATE LOGIN hotel_app WITH PASSWORD = '<password-for-hotel_app>';
```

```sql
CREATE USER hotel_app FOR LOGIN hotel_app;

GRANT SELECT ON dbo.vw_Reservation_Hotel     TO hotel_app;
GRANT SELECT ON dbo.vw_Room_Hotel            TO hotel_app;
GRANT SELECT ON dbo.vw_Payment_Detail        TO hotel_app;
GRANT SELECT ON dbo.vw_Service_Delivery_Line TO hotel_app;
GRANT SELECT ON dbo.vw_Hotel_Summary         TO hotel_app;
```

Nothing else is granted: no base table, no write, no DDL, no EXECUTE. The views have to be owned by `dbo` so ownership chaining lets them read the base tables the login cannot touch, and those grants are also enough for `INFORMATION_SCHEMA.COLUMNS` to show the app the view columns.

Do not add `DENY SELECT ON SCHEMA::dbo` as a safety net: a schema-level DENY also blocks the view grants. `DENY CONTROL ON DATABASE` is worse, because it can block CONNECT as well.

## Run

With the environment active, from the repo root:

```
python -m app.db                # connect + read-only check
python -m app.schema            # the columns and values the model is allowed to see
python test_llm.py              # one Gemini call, no database needed
python -m app.generator         # question -> SQL only
python -m app.answer            # rows -> Arabic answer, no database needed
streamlit run app/ui.py         # the full app
python -m evaluation.run_eval   # score the pipeline against evaluation/questions.csv
```

`python -m app.db` prints `True Database connection is working.` followed by a hotel count from `vw_Hotel_Summary`. If it prints `False`, the problem is the login, the grants, the views or the server address, not the model.