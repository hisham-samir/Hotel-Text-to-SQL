import csv
from pathlib import Path

from app.generator import generate_sql
from app.validator import validate_sql
from app.db import run_query

QUESTIONS_FILE = Path(__file__).with_name("questions.csv")


def load_questions():
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def first_cell(rows):
    if not rows:
        return None
    return rows[0][0]


def same_value(expected, actual):
    if actual is None:
        return False
    expected = str(expected).strip()
    actual = str(actual).strip()
    try:
        return float(expected) == float(actual)
    except ValueError:
        return expected.lower() == actual.lower()


def run_one(question):
    sql = generate_sql(question)
    ok, message, clean_sql = validate_sql(sql)
    if not ok:
        return None, sql, f"validator: {message}"
    try:
        columns, rows = run_query(clean_sql)
    except Exception as error:
        return None, clean_sql, f"db: {error}"
    return first_cell(rows), clean_sql, None


def main():
    passed = 0
    failed = 0
    todo = 0
    for item in load_questions():
        question = item["question"].strip()
        expected = (item.get("expected") or "").strip()
        actual, sql, error = run_one(question)

        if error:
            failed += 1
            print(f"[FAIL] {question}")
            print(f"       {error}")
            print(f"       {sql}")
        elif not expected:
            todo += 1
            print(f"[TODO] {question}")
            print(f"       رجع {actual} , سجّل الرقم الصح في questions.csv")
        elif same_value(expected, actual):
            passed += 1
            print(f"[OK]   {question} -> {actual}")
        else:
            failed += 1
            print(f"[FAIL] {question}")
            print(f"       متوقع {expected} وجايب {actual}")
            print(f"       {sql}")

    print()
    print(f"نجح {passed} من {passed + failed} (و {todo} لسه من غير إجابة مرجعية)")


if __name__ == "__main__":
    main()
