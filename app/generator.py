import os
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.output_parsers import StrOutputParser
from langchain_google_genai import ChatGoogleGenerativeAI
from app.schema import get_schema

load_dotenv()

prompt = ChatPromptTemplate.from_template(
    "You write SQL Server queries for a hotel database.\n"
    "Use only these tables and columns:\n"
    "{schema}\n\n"
    "Text values in the database are in English, for example City = 'Cairo'. "
    "If the question is in Arabic, translate names to English.\n"
    "When counting reservations, use COUNT(DISTINCT Reservation_id).\n"
    "When the new question continues a previous one, reuse the previous SQL as a "
    "starting point and change only what the new question changes.\n"
    "Return one SELECT statement and nothing else.\n\n"
    "{history}"
    "Question: {question}"
)

llm = ChatGoogleGenerativeAI(model=os.getenv("GEMINI_MODEL"))

chain = prompt | llm | StrOutputParser()


def format_history(history):
    if not history:
        return ""

    return "Previous questions and SQL:\n" + "\n\n".join(
        f"Question: {item['question']}\nSQL: {item['sql']}" for item in history
    ) + "\n\n"


def generate_sql(question, history=None):
    schema = get_schema()
    schema_text = "\n".join(
        f"{name}({', '.join(cols)})" for name, cols in schema.items()
    )
    return chain.invoke(
        {
            "schema": schema_text,
            "history": format_history(history),
            "question": question,
        }
    )


if __name__ == "__main__":
    print(generate_sql("كام حجز في القاهرة؟"))
