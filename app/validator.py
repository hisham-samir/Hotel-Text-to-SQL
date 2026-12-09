import re

BANNED_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "EXEC", "EXECUTE", "INTO", "TRUNCATE", "MERGE", "CALL",
    "GRANT", "REVOKE", "COMMIT", "ROLLBACK",
]
PATTERN = r"\b(" + "|".join(BANNED_KEYWORDS) + r")\b"


def validate_sql(sql):
    sql = sql.replace("```sql", "").replace("```", "").strip()
    sql = sql.rstrip(";").strip()
    if not sql.upper().startswith("SELECT"):
        return False, "SQL query must start with SELECT.", None
    if re.search(PATTERN, sql.upper()):
        return False, "SQL query contains banned keywords.", None
    if ";" in sql:
        return False, "SQL query must not contain semicolons.", None
    return True, "ok", sql


if __name__ == "__main__":
    tests = [
        "SELECT * FROM Hotel;",
        "SELECT * FROM Room WHERE Room_type = 'Executive Suite'",
        "DROP TABLE Hotel",
        "SELECT * INTO copy_table FROM Hotel",
    ]
    for t in tests:
        print(validate_sql(t)[:2], "<-", t)