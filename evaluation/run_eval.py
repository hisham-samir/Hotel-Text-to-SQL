import csv
import math
from datetime import datetime
from pathlib import Path

from app.generator import generate_sql
from app.validator import validate_sql
from app.db import run_query

QUESTIONS_FILE = Path(__file__).with_name("questions.csv")
RESULTS_FILE = Path(__file__).with_name("eval_results.csv")
RESULTS_HEADER = ["time", "question", "expected", "actual", "column", "status"]


def load_questions():
    with open(QUESTIONS_FILE, encoding="utf-8") as f:
        return list(csv.DictReader(f))


def first_cell(rows):
    if not rows or len(rows[0]) == 0:
        return None
    return rows[0][0]


def one_line(value):
    return " ".join(str(value).split())


def to_number(value):
    if value is None or isinstance(value, bool):
        return None
    try:
        number = float(value)
    except (TypeError, ValueError, OverflowError):
        return None
    if not math.isfinite(number):
        return None
    return number


def column_name(columns, index):
    if index < len(columns) and columns[index]:
        return str(columns[index])
    return f"column_{index + 1}"


def show_cell(cell):
    return "NULL" if cell is None else str(cell)


def show_row(row):
    return "(" + ", ".join(show_cell(cell) for cell in row) + ")"


def show_columns(columns):
    names = [column_name(columns, index) for index in range(len(columns))]
    return "[" + ", ".join(names) + "]"


def describe_result(columns, rows):
    if not rows:
        return f"الأعمدة {show_columns(columns)} ومن غير ولا صف"
    return (
        f"الأعمدة {show_columns(columns)} , عدد الصفوف {len(rows)} , "
        f"الصف الأول {show_row(rows[0])}"
    )


def score(expected, columns, rows, column_hint=""):
    if not rows:
        return False, "", None

    expected_number = to_number(expected)
    if expected_number is not None:
        cell = first_cell(rows)
        actual_number = to_number(cell)
        if actual_number is None:
            return False, "", cell
        tolerance = max(0.01, abs(expected_number) * 1e-9)
        if abs(actual_number - expected_number) <= tolerance:
            return True, column_name(columns, 0), cell
        return False, "", cell

    target = expected.strip().casefold()
    row = rows[0]

    if column_hint:
        names = [column_name(columns, index).casefold() for index in range(len(columns))]
        wanted = column_hint.strip().casefold()
        if wanted not in names:
            return False, "", None
        index = names.index(wanted)
        cell = row[index] if index < len(row) else None
        if cell is not None and str(cell).strip().casefold() == target:
            return True, column_name(columns, index), cell
        return False, "", cell

    for index, cell in enumerate(row):
        if cell is not None and str(cell).strip().casefold() == target:
            return True, column_name(columns, index), cell
    return False, "", None


def run_one(question):
    try:
        sql = generate_sql(question)
    except Exception as error:
        return [], [], "", f"generator: {error}"

    ok, message, clean_sql = validate_sql(sql)
    if not ok:
        return [], [], sql, f"validator: {message}"

    try:
        columns, rows = run_query(clean_sql)
    except Exception as error:
        return [], [], clean_sql, f"db: {error}"

    return columns, rows, clean_sql, None


def main():
    passed = 0
    failed = 0
    todo = 0
    results = []
    for item in load_questions():
        question = item["question"].strip()
        expected = (item.get("expected") or "").strip()
        column_hint = (item.get("column") or "").strip()
        columns, rows, sql, error = run_one(question)

        column = ""
        if error:
            failed += 1
            status = "fail"
            actual = error
            print(f"[FAIL] {question}")
            print(f"       {error}")
            print(f"       {one_line(sql)}")
        elif not expected:
            todo += 1
            status = "todo"
            actual = show_row(rows[0]) if rows else ""
            print(f"[TODO] {question}")
            print(f"       رجع {describe_result(columns, rows)} , سجّل الإجابة الصح في questions.csv")
        else:
            is_ok, column, cell = score(expected, columns, rows, column_hint)
            if is_ok:
                passed += 1
                status = "pass"
                actual = show_cell(cell)
                print(f"[OK]   {question} -> {actual} (العمود {column})")
            else:
                failed += 1
                status = "fail"
                column = ""
                actual = show_row(rows[0]) if rows else ""
                print(f"[FAIL] {question}")
                if not rows:
                    print(f"       متوقع {expected} والاستعلام ما رجّعش ولا صف , {describe_result(columns, rows)}")
                elif to_number(expected) is not None:
                    print(f"       متوقع {expected} وجايب {show_cell(first_cell(rows))} في أول عمود , {describe_result(columns, rows)}")
                else:
                    print(f"       متوقع {expected} ومش موجود في العمود المطلوب , {describe_result(columns, rows)}")
                print(f"       {one_line(sql)}")

        results.append([
            datetime.now().isoformat(timespec="seconds"),
            question,
            expected,
            one_line(actual),
            column,
            status,
        ])

    with open(RESULTS_FILE, "w", encoding="utf-8", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(RESULTS_HEADER)
        writer.writerows(results)

    print()
    print(f"نجح {passed} من {passed + failed} (و {todo} لسه من غير إجابة مرجعية)")
    print(RESULTS_FILE)


if __name__ == "__main__":
    main()