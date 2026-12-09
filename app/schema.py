from app.db import get_connection

ALLOWED_TABLES = ["Hotel", "Room", "Room_Amenity", "Reservation", "Reservation_Room", "Payment", "Service", "Service_Delivery"]
HIDDEN_COLUMNS = ["Passport_number", "Phone", "Salary"]

def get_schema():
    conn = get_connection()
    cur = conn.cursor()
    cur.execute("""
        SELECT TABLE_NAME, COLUMN_NAME,
        DATA_TYPE FROM INFORMATION_SCHEMA.COLUMNS
        ORDER BY TABLE_NAME, ORDINAL_POSITION
    """)

    tables = {}
    for table, column, dtype in cur.fetchall():
        if table not in ALLOWED_TABLES:
            continue
        if table not in tables:
            tables[table] = []
        if column not in HIDDEN_COLUMNS:
            tables[table].append(f"{column} ({dtype})")
    return tables

if __name__ == "__main__":
    for name, cols in get_schema().items():
        print(f"{name}({', '.join(cols)})")