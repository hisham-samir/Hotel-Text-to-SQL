import logging
import os
from dotenv import load_dotenv
import pyodbc

load_dotenv()

MAX_ROWS = 100
QUERY_TIMEOUT = 10

logger = logging.getLogger(__name__)

MSG_UNREACHABLE = (
    "The database is not reachable right now. "
    "Please try again in a few minutes."
)
MSG_TIMEOUT = (
    "The database took too long to answer. "
    "Please try again, or ask a simpler question."
)
MSG_QUERY_FAILED = (
    "The database could not complete this request. "
    "Please try rephrasing your question."
)


class DatabaseError(Exception):
    """Database problem described in plain language for non-technical users.

    str(exc) is safe to show on screen. The original pyodbc error is kept in
    exc.__cause__ and written to the log.
    """

    def __init__(self, message=MSG_UNREACHABLE):
        super().__init__(message)


def _sqlstate(exc):
    return str(exc.args[0]) if exc.args else ""


def _friendly_error(exc):
    state = _sqlstate(exc)
    if state in ("HYT00", "HYT01"):
        return DatabaseError(MSG_TIMEOUT)
    # 08xxx = connection problems (including connection lost mid-query),
    # 28000 = login failed, IM002 = ODBC driver missing, 01000 = network errors
    if state.startswith("08") or state in ("28000", "IM002", "01000"):
        return DatabaseError(MSG_UNREACHABLE)
    return DatabaseError(MSG_QUERY_FAILED)


def get_connection():
    return pyodbc.connect(
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={os.getenv('DB_SERVER')};"
        f"DATABASE={os.getenv('DB_NAME')};"
        f"UID={os.getenv('DB_USER')};"
        f"PWD={os.getenv('DB_PASSWORD')};"
        "TrustServerCertificate=yes;"
    )


def run_query(sql, max_rows=MAX_ROWS):
    try:
        conn = get_connection()
    except pyodbc.Error as exc:
        logger.error("Database connection failed: %s", exc)
        raise DatabaseError(MSG_UNREACHABLE) from exc

    try:
        conn.timeout = QUERY_TIMEOUT
        cur = conn.cursor()
        cur.execute(sql)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows)
        return columns, rows
    except pyodbc.Error as exc:
        logger.error("Database query failed: %s", exc)
        raise _friendly_error(exc) from exc
    finally:
        conn.close()


def health_check():
    """Return (True, message) if a simple connection works, else (False, message)."""
    try:
        conn = get_connection()
    except pyodbc.Error as exc:
        logger.error("Health check: connection failed: %s", exc)
        return False, MSG_UNREACHABLE

    try:
        conn.timeout = QUERY_TIMEOUT
        conn.cursor().execute("SELECT 1").fetchone()
        return True, "Database connection is working."
    except pyodbc.Error as exc:
        logger.error("Health check: test query failed: %s", exc)
        return False, str(_friendly_error(exc))
    finally:
        conn.close()


if __name__ == "__main__":
    ok, message = health_check()
    print(ok, message)
    if ok:
        columns, rows = run_query("SELECT COUNT(*) AS hotels FROM Hotel")
        print(columns)
        print(rows)
