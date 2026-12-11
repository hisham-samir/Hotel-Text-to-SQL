import logging
import os
import re
from dotenv import load_dotenv
import pyodbc

load_dotenv()

MAX_ROWS = 100
QUERY_TIMEOUT = 10


class _ConnectError(RuntimeError):
    pass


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
    server = os.environ.get("DB_SERVER")
    database = os.environ.get("DB_NAME")
    user = os.environ.get("DB_USER")
    password = os.environ.get("DB_PASSWORD")

    missing = [
        name
        for name, value in (
            ("DB_SERVER", server),
            ("DB_NAME", database),
            ("DB_USER", user),
            ("DB_PASSWORD", password),
        )
        if not value
    ]

    if missing:
        raise RuntimeError(
            "Missing database settings in .env: " + ", ".join(missing)
        )

    connection_string = (
        "DRIVER={ODBC Driver 18 for SQL Server};"
        f"SERVER={server};"
        f"DATABASE={database};"
        "TrustServerCertificate=yes;"
        "APP=hotel-text-to-sql;"
    )

    try:
        return pyodbc.connect(
            connection_string,
            uid=user,
            pwd=password,
            timeout=5,
            autocommit=True,
        )
    except pyodbc.Error as err:
        raise _ConnectError(
            f"Cannot connect to SQL Server at {server}/{database}: {err}"
        ) from err

_BANNED_IN_READ_QUERY = re.compile(
    r"\b(INSERT|UPDATE|DELETE|MERGE|DROP|ALTER|CREATE|TRUNCATE|"
    r"EXEC|EXECUTE|GRANT|REVOKE|INTO|BULK)\b",
    re.IGNORECASE,
)
_STRING_LITERAL = re.compile(r"'(?:[^']|'')*'")


def _read_only_problem(sql):
    scan = _STRING_LITERAL.sub("''", sql)
    scan = re.sub(r"--[^\n]*", " ", scan)
    scan = re.sub(r"/\*.*?\*/", " ", scan, flags=re.DOTALL).strip()

    if ";" in scan.rstrip(";"):
        return "it contains more than one statement"

    scan = scan.rstrip(";").strip()

    if not re.match(r"(SELECT|WITH)\b", scan, re.IGNORECASE):
        return "it does not start with SELECT or WITH"

    match = _BANNED_IN_READ_QUERY.search(scan)
    if match:
        return f"it contains {match.group(1).upper()}"
    return None


def run_query(sql, max_rows=MAX_ROWS):
    sql = sql.strip()

    problem = _read_only_problem(sql)
    if problem:
        raise ValueError(
            f"run_query only accepts a single SELECT statement: {problem}"
        )
    
    cap = (
        max_rows
        if isinstance(max_rows, int) and 1 <= max_rows <= MAX_ROWS
        else MAX_ROWS
    )

    try:
        conn = get_connection()
    except (_ConnectError, RuntimeError) as exc:
        logger.error("Database connection failed: %s", exc)
        raise DatabaseError(MSG_UNREACHABLE) from exc

    try:
        conn.timeout = QUERY_TIMEOUT
        cur = conn.cursor()

        cur.execute(f"SET ROWCOUNT {cap}")
        cur.execute(sql)

        if cur.description is None:
            return [], []

        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(cap)

        return columns, rows

    except pyodbc.Error as err:
        raise _friendly_error(err) from err

    finally:
        try:
            conn.rollback()
        except Exception:
            pass

        try:
            conn.close()
        except pyodbc.Error:
            pass


def health_check():
    """Return (True, message) if a simple connection works, else (False, message)."""
    try:
        conn = get_connection()
    except (pyodbc.Error, RuntimeError) as exc:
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
        try:
            conn.close()
        except pyodbc.Error:
            pass


if __name__ == "__main__":
    ok, message = health_check()
    print(ok, message)
    if ok:
        columns, rows = run_query("SELECT COUNT(*) AS hotels FROM dbo.vw_Hotel_Summary")
        print(columns)
        print(rows)