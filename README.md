# Hotel Text-to-SQL

Ask a hotel database questions in Arabic. The app turns the question into SQL,
checks that the SQL is read-only, runs it, and answers in Arabic.

## Pipeline

1. `app/schema.py`     - which tables and columns the model is allowed to see
2. `app/generator.py`  - question -> SQL (LangChain + Gemini)
3. `app/validator.py`  - is this SQL safe to run? (SELECT only)
4. `app/db.py`         - connection and safe execution (timeout, row cap)
5. `app/answer.py`     - rows -> Arabic answer
6. `app/ui.py`         - Streamlit page
7. `evaluation/`       - questions with known answers, and the scoring script

## Run

```
conda activate data
pip install -r requirements.txt

python -m app.generator         # question -> SQL only
streamlit run app/ui.py         # the full app
python -m evaluation.run_eval   # score the pipeline
```

## Database

SQL Server in Docker, database `HOTEL`. Credentials live in `.env`,
which is not committed.
