import os
from dotenv import load_dotenv
import pyodbc

load_dotenv()

MAX_ROWS = 100
QUERY_TIMEOUT = 10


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
    conn = get_connection()
    try:
        conn.timeout = QUERY_TIMEOUT
        cur = conn.cursor()
        cur.execute(sql)
        columns = [d[0] for d in cur.description]
        rows = cur.fetchmany(max_rows)
        return columns, rows
    finally:
        conn.close()


if __name__ == "__main__":
    columns, rows = run_query("SELECT COUNT(*) AS hotels FROM Hotel")
    print(columns)
    print(rows)