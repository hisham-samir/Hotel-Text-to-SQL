import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI

load_dotenv()

prompt = ChatPromptTemplate.from_template(
    "You answer questions about a hotel database.\n"
    "Answer in the same language as the question: Egyptian Arabic for Arabic "
    "questions, English for English ones.\n"
    "You are given the question, the SQL that was run, and the rows it returned.\n"
    "Use only these rows. Do not invent numbers or names.\n"
    "If the rows are empty, say that there is no matching data.\n"
    "If a value in the rows is NULL, say that nothing is recorded for it. "
    "Never write the word None.\n"
    "Answer in one or two short sentences.\n"
    "Always name the subject of the answer (the hotel, the city, the payment method) "
    "so the sentence makes sense on its own, even when the question is a follow-up.\n"
    "Never reply with a bare number: say what the number counts.\n\n"
    "{history}"
    "Question: {question}\n"
    "SQL: {sql}\n"
    "Rows: {rows}"
)

llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"), temperature=0)

chain = prompt | llm | StrOutputParser()


def cell_to_text(value):
    return "NULL" if value is None else str(value)


def rows_to_text(columns, rows, max_rows=20):
    lines = [" | ".join(cell_to_text(column) for column in columns)]
    for row in rows[:max_rows]:
        lines.append(" | ".join(cell_to_text(value) for value in row))
    return "\n".join(lines)


def format_history(history):
    if not history:
        return ""

    lines = []
    for index, turn in enumerate(history):
        if not isinstance(turn, dict):
            continue
        question = str(turn.get("question") or "").strip()
        sql = str(turn.get("sql") or "").strip()
        if not question or not sql:
            continue
        label = "most recent" if index == len(history) - 1 else "older"
        lines.append(f"Previous question ({label}): {question}\nSQL: {sql}")

    if not lines:
        return ""

    return "Previous questions and SQL:\n" + "\n\n".join(lines) + "\n\n"


def is_arabic(text):
    return any(chr(0x0600) <= ch <= chr(0x06FF) for ch in text)


def compose_answer(question, clean_sql, columns, rows, history=None):
    arabic = is_arabic(question)
    if not rows:
        return "مفيش بيانات مطابقة للسؤال ده." if arabic else "There is no matching data."
    return chain.invoke({
        "question": question,
        "sql": clean_sql,
        "rows": rows_to_text(columns, rows),
        "history": format_history(history),
    })


if __name__ == "__main__":
    print(compose_answer(
        "كام فندق عندنا؟",
        "SELECT COUNT(*) AS hotels FROM vw_Hotel_Summary",
        ["hotels"],
        [(150,)],
    ))
