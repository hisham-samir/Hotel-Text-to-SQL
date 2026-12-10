import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from app.schema import get_schema, get_allowed_values


load_dotenv()

prompt = ChatPromptTemplate.from_template(
    "You write SQL Server queries for a hotel database.\n"
    "Use only these tables and columns:\n"
    "{schema}\n\n"
     "Use only these exact values for these columns, never invent a value:\n"
    "{values}\n\n"
    "Text values in the database are in English, for example City = 'Cairo'. "
    "If the question is in Arabic, translate names to English.\n"
    "When counting reservations, use COUNT(DISTINCT Reservation_id).\n"

    "When the question compares two things, compare them at the same level: a hotel with other hotels, or a city with other cities, never one hotel with a whole city.\n"
    "Compute both sides of a comparison the same way, using the same tables and the same filters.\n"
    "Use only the table and column names exactly as they appear in the schema above. Never invent a table name or a column name.\n"
    "When the new question continues a previous one, reuse the most recent previous SQL as a "
    "starting point and change only what the new question changes.\n"
    "If the new question is unrelated to the previous one, ignore the previous SQL "
    "completely and write a fresh query.\n"
    "Return one SELECT statement and nothing else.\n\n"
    "{history}"
    "Question: {question}"
)

llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"), temperature=0)

chain = prompt | llm | StrOutputParser()


def format_history(history):
    if not history:
        return ""

    return "Previous questions and SQL:\n" + "\n\n".join(
        f"Previous question ({'most recent' if index == len(history) - 1 else 'older'}): "
        f"{item['question']}\nSQL: {item['sql']}"
        for index, item in enumerate(history)
    ) + "\n\n"


def generate_sql(question, history=None):
    try:
        schema = get_schema()
        allowed = get_allowed_values()
    except Exception as error:
        raise RuntimeError(f"Could not read the database schema: {error}") from error

    schema_text = "\n".join(
        f"{name}({', '.join(cols)})" for name, cols in schema.items()
    )
    values_text = "\n".join(
        f"{column}: {', '.join(str(value) for value in vals)}"
        for column, vals in allowed.items()
    )
    inputs = {
        "schema": schema_text,
        "history": format_history(history),
        "question": question,
        "values": values_text
    }
    try:
        return chain.invoke(inputs)
    except Exception:
        try:
            return chain.invoke(inputs)
        except Exception as error:
            raise RuntimeError(f"SQL generation failed: {error}") from error


if __name__ == "__main__":
    print(generate_sql("كام حجز في القاهرة؟"))
