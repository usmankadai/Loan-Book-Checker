# Loan Book Checker

Upload a loan file and see every problem in it, with the row number to fix.

> All data here is made up. `python manage.py make_sample` writes it.

## Run it

Needs Python 3.12 or newer.

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver
```

Open http://localhost:8000 and upload `sample_data/loans_messy.csv`.

Run the tests with `python manage.py test`. Run it with Postgres with `docker compose up --build`.

## What it checks

| Check | Example |
| --- | --- |
| Missing values | The borrower is blank |
| Dates | 31 February, or a loan that ends before it starts |
| Duplicates | Two rows with the same loan reference |
| Balances | Not written yet |

## How it works

`loans/checks/` is plain Python: it reads the rows and returns a list of issues. It does not know
about Django or the database, so each rule can be tested on its own.

## Design

The screens were drawn before they were built. The drawings are in `docs/design`.
