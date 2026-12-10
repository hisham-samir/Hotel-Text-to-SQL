import sys
import csv
from datetime import datetime
from pathlib import Path

sys.path.append(str(Path(__file__).resolve().parent.parent))

import streamlit as st
from app.generator import generate_sql
from app.validator import validate_sql
from app.db import run_query
from app.answer import compose_answer

LOG_FILE = Path(__file__).resolve().parent.parent / "evaluation" / "run_log.csv"


def log_run(question, sql, answer, status):
    new_file = not LOG_FILE.exists()
    with open(LOG_FILE, "a", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        if new_file:
            writer.writerow(["time", "status", "question", "sql", "answer"])
        writer.writerow([datetime.now().isoformat(timespec="seconds"), status, question, sql, answer])


st.set_page_config(page_title="اسأل داتابيز الفندق", page_icon="🏨")
st.title("اسأل داتابيز الفندق")
st.caption("اكتب سؤالك بالعربي. البرنامج يحوّله SQL، يتأكد إنه آمن، ينفّذه، ويرجعلك الإجابة.")

if "history" not in st.session_state:
    st.session_state["history"] = []

question = st.text_input("سؤالك", placeholder="مثال: كام حجز في القاهرة؟")

if st.button("اسأل") and question.strip():
    with st.spinner("بيفكر..."):
        sql = generate_sql(question, history=st.session_state["history"])
        ok, message, clean_sql = validate_sql(sql)

    if not ok:
        log_run(question, sql, message, "rejected")
        st.error(f"الـ SQL اترفض: {message}")
        st.code(sql, language="sql")
    else:
        try:
            columns, rows = run_query(clean_sql)
        except Exception as error:
            log_run(question, clean_sql, str(error), "error")
            st.error(f"الاستعلام فشل: {error}")
            st.code(clean_sql, language="sql")
        else:
            answer = compose_answer(question, clean_sql, columns, rows)
            st.session_state["history"].append(
                {"question": question, "sql": clean_sql}
            )
            del st.session_state["history"][:-2]
            log_run(question, clean_sql, answer, "ok")
            st.success(answer)
            st.code(clean_sql, language="sql")
            if rows:
                st.dataframe([dict(zip(columns, row)) for row in rows])
            else:
                st.info("الاستعلام رجع صفر صفوف.")
