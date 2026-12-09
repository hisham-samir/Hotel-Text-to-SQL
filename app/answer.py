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
    "Answer in one or two short sentences.\n\n"
    "Question: {question}\n"
    "SQL: {sql}\n"
    "Rows: {rows}"
)

llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"))

chain = prompt | llm | StrOutputParser()


def rows_to_text(columns, rows, max_rows=20):
    lines = [" | ".join(columns)]
    for row in rows[:max_rows]:
        lines.append(" | ".join(str(value) for value in row))
    return "\n".join(lines)


def is_arabic(text):
    return any(chr(0x0600) <= ch <= chr(0x06FF) for ch in text)


def compose_answer(question, sql, columns, rows):
    arabic = is_arabic(question)
    if not rows:
        return "مفيش بيانات مطابقة للسؤال ده." if arabic else "There is no matching data."
    if len(rows) == 1 and len(columns) == 1:
        label = "الإجابة" if arabic else "Answer"
        return f"{label}: {rows[0][0]}"
    return chain.invoke({
        "question": question,
        "sql": sql,
        "rows": rows_to_text(columns, rows),
    })


if __name__ == "__main__":
    print(compose_answer("كام فندق عندنا؟", "SELECT COUNT(*) FROM Hotel", ["c"], [(3,)]))