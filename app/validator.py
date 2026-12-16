import re
from app.schema import get_schema

BANNED_KEYWORDS = [
    "INSERT", "UPDATE", "DELETE", "DROP", "ALTER", "CREATE",
    "EXEC", "EXECUTE", "INTO", "TRUNCATE", "MERGE", "CALL",
    "GRANT", "REVOKE", "COMMIT", "ROLLBACK",
]
BANNED_PATTERN = re.compile(r"\b(" + "|".join(BANNED_KEYWORDS) + r")\b")

COMMENT_PATTERN = re.compile(r"--[^\n]*|/\*.*?\*/", re.DOTALL)
# SQL Server permits an N prefix on Unicode string literals.
STRING_PATTERN = re.compile(r"(?:(?<!\w)N)?'(?:[^']|'')*'")

KEYWORDS = {
    "SELECT", "FROM", "JOIN", "INNER", "LEFT", "RIGHT", "FULL", "OUTER", "CROSS", "ON",
    "WHERE", "GROUP", "BY", "HAVING", "ORDER", "ASC", "DESC", "AS", "AND", "OR", "NOT",
    "IN", "IS", "NULL", "LIKE", "BETWEEN", "DISTINCT", "TOP", "WITH", "UNION", "ALL",
    "EXISTS", "CASE", "WHEN", "THEN", "ELSE", "END", "OVER", "PARTITION", "OFFSET",
    "FETCH", "NEXT", "ROWS", "ONLY", "USING", "APPLY", "DBO", "PERCENT", "TIES",
    "COUNT", "SUM", "AVG", "MIN", "MAX", "CAST", "CONVERT", "ROUND", "DATEPART",
    "GETDATE", "ISNULL", "COALESCE", "ROW_NUMBER", "LEN", "UPPER", "LOWER", "YEAR",
    "MONTH", "DAY", "INT", "DECIMAL", "VARCHAR", "NVARCHAR", "DATE", "FLOAT",
    "COUNT_BIG", "DATEDIFF", "DATEDIFF_BIG", "DATEADD", "DATENAME", "DATETRUNC", "DATE_BUCKET",
}

TABLE_REF_PATTERN = re.compile(
    r"\b(?:FROM|JOIN)\s+(?:[A-Za-z_]\w*\.)?([A-Za-z_]\w*)(?:\s+(?:AS\s+)?([A-Za-z_]\w*))?",
    re.IGNORECASE,
)
COLUMN_REF_PATTERN = re.compile(r"\b([A-Za-z_]\w*)\.([A-Za-z_]\w*)\b")
IDENT_PATTERN = re.compile(r"\b([A-Za-z_]\w*)\b")
SELECT_ALIAS_PATTERN = re.compile(r"\bAS\s+([A-Za-z_]\w*)", re.IGNORECASE)
SPACED_BRACKET_ALIAS_PATTERN = re.compile(r"(\bAS\s+)\[\w+(?: +\w+)+\]", re.IGNORECASE)
CTE_PATTERN = re.compile(r"(?:\bWITH\b|,)\s*([A-Za-z_]\w*)\s+AS\s*\(", re.IGNORECASE)
DERIVED_ALIAS_PATTERN = re.compile(r"\)\s+(?:AS\s+)?([A-Za-z_]\w*)", re.IGNORECASE)

CLAUSE_TOKEN_PATTERN = re.compile(r'\[(?:[^\]]|\]\])*\]|"(?:[^"]|"")*"|\w+|[(),]')
FROM_END = {"SELECT", "WHERE", "GROUP", "HAVING", "ORDER", "UNION", "EXCEPT", "INTERSECT", "OPTION", "FOR"}
COUNT_STAR_PATTERN = re.compile(r"\bCOUNT(?:_BIG)?\s*\(\s*\*\s*\)", re.IGNORECASE)
OUTPUT_STAR_PATTERN = re.compile(
    r"\.\s*\*|\*(?=\s*(?:[,)]|$|\b(?:FROM|WHERE|GROUP|HAVING|ORDER|UNION|EXCEPT|INTERSECT|OPTION|FOR)\b))",
    re.IGNORECASE,
)
DATEPART_ARG_PATTERN = re.compile(
    r"(\b(?:DATEADD|DATEDIFF(?:_BIG)?|DATEPART|DATENAME|DATETRUNC|DATE_BUCKET)\s*\(\s*)"
    r"(?:year|yy|yyyy|quarter|qq|q|month|mm|m|dayofyear|dy|y|day|dd|d|week|wk|ww|"
    r"weekday|dw|w|hour|hh|minute|mi|n|second|ss|s|millisecond|ms|microsecond|mcs|"
    r"nanosecond|ns|tzoffset|tz|iso_week|isowk|isoww)(?=\s*,)",
    re.IGNORECASE,
)


def mask_code(sql):
    sql = COMMENT_PATTERN.sub(" ", sql)
    sql = STRING_PATTERN.sub("''", sql)
    return sql


def has_comma_join(code):
    # Track FROM separately at each parenthesis depth. A comma inside a function
    # or a SELECT list is not a comma between data sources.
    in_from = [False]
    for match in CLAUSE_TOKEN_PATTERN.finditer(code):
        token = match.group().upper()
        if token == "(":
            in_from.append(False)
        elif token == ")":
            if len(in_from) > 1:
                in_from.pop()
        elif token == "FROM":
            in_from[-1] = True
        elif token in FROM_END:
            in_from[-1] = False
        elif token == "," and in_from[-1]:
            return True
    return False


def _normalise(schema):
    return {table.lower(): cols for table, cols in schema.items()}


def _columns_of(schema, table):
    return {c.split(" ")[0].lower() for c in schema[table]}


def _all_columns(schema):
    cols = set()
    for table in schema:
        cols |= _columns_of(schema, table)
    return cols


def _aliases(code):
    aliases = {}
    for match in TABLE_REF_PATTERN.finditer(code):
        table, alias = match.group(1), match.group(2)
        if alias and alias.upper() not in KEYWORDS:
            aliases[alias.lower()] = table
    return aliases


def _cte_names(code):
    return {match.group(1).lower() for match in CTE_PATTERN.finditer(code)}


def check_tables(code, schema):
    schema = _normalise(schema)
    known = set(schema)
    ctes = _cte_names(code)
    bad = []
    for match in TABLE_REF_PATTERN.finditer(code):
        name = match.group(1)
        if name.lower() in known or name.lower() in ctes:
            continue
        if name not in bad:
            bad.append(name)
    return bad

def check_columns(code, schema):
    # Ignore these only during the column-name scan, not the safety checks above it.
    code = SPACED_BRACKET_ALIAS_PATTERN.sub(r"\1", code)
    code = DATEPART_ARG_PATTERN.sub(r"\1", code)
    schema = _normalise(schema)
    tables = {table: table for table in schema}
    all_columns = _all_columns(schema)
    aliases = _aliases(code)
    alias_names = set(aliases)
    select_aliases = {m.group(1).lower() for m in SELECT_ALIAS_PATTERN.finditer(code)}
    ctes = _cte_names(code)
    derived = {
        m.group(1).lower()
        for m in DERIVED_ALIAS_PATTERN.finditer(code)
        if m.group(1).upper() not in KEYWORDS
    }

    bad = []

    for match in COLUMN_REF_PATTERN.finditer(code):
        prefix, column = match.group(1).lower(), match.group(2).lower()
        table = aliases.get(prefix) or tables.get(prefix)
        if table is None:
            continue
        if column not in _columns_of(schema, table.lower()):
            bad.append(f"{match.group(1)}.{match.group(2)}")

    for match in IDENT_PATTERN.finditer(code):
        word = match.group(1)
        low = word.lower()
        if low in alias_names or low in select_aliases or low in tables or low in ctes or low in derived:
            continue
        if low in all_columns or word.upper() in KEYWORDS:
            continue
        end = match.end()
        if end < len(code) and code[end] == "(":
            continue
        if match.start() > 0 and code[match.start() - 1] == ".":
            continue
        if end < len(code) and code[end] == ".":
            continue
        if word not in bad:
            bad.append(word)

    return bad

def validate_sql(sql, schema=None):
    sql = sql.replace("```sql", "").replace("```", "").strip()
    sql = sql.rstrip(";").strip()

    code = mask_code(sql)

    if not re.match(r"^(SELECT|WITH)\b", code, re.IGNORECASE):
        return False, "SQL query must start with SELECT.", None
    if BANNED_PATTERN.search(code.upper()):
        return False, "SQL query contains banned keywords.", None
    if ";" in code:
        return False, "SQL query must not contain semicolons.", None
    if has_comma_join(code):
        return False, "Comma joins are not allowed. Use an explicit JOIN.", None
    if OUTPUT_STAR_PATTERN.search(COUNT_STAR_PATTERN.sub("0", code)):
        return False, "Wildcard columns are not allowed. List the columns explicitly.", None

    schema = schema if schema is not None else get_schema()

    bad_tables = check_tables(code, schema)
    if bad_tables:
        return False, "Unknown table(s): " + ", ".join(sorted(bad_tables)), None

    bad_columns = check_columns(code, schema)
    if bad_columns:
        return False, "Unknown column(s): " + ", ".join(sorted(bad_columns)), None

    return True, "ok", sql