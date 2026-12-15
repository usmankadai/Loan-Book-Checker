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
python manage.py createsuperuser
python manage.py runserver
```

Every page needs a signed-in user, and there is no sign-up. Sign in to http://localhost:8000/admin
with the superuser, add a user, and put them in **Uploaders** or **Reviewers**. Then sign in as them
at http://localhost:8000 and upload `sample_data/loans_messy.csv`.

Run the tests with `python manage.py test`. Run it with Postgres with `docker compose up --build`.

## What it checks

| Check | Example |
| --- | --- |
| Missing values | The borrower is blank |
| Dates | 31 February, or a loan that ends before it starts |
| Duplicates | Two rows with the same loan reference |
| Balances | The balance is not the amount lent minus what has been repaid |

## How it works

`loans/checks/` is plain Python: it reads the rows and returns a list of issues. It does not know
about Django or the database, so each rule can be tested on its own.

## Who can do what

| Group | Upload | Correct a value | Accept a value as it is |
| --- | --- | --- | --- |
| Uploaders | Yes | Yes | No |
| Reviewers | Yes | Yes | Yes |

A migration creates the two groups. Each view checks the permission itself, so a user who posts
straight to a URL gets a 403 even though the page never showed them the button. Hiding a button
only tidies the page; it does not stop anyone.

Every correction and acceptance is saved with who made it, when, and the old and new value, in the
same transaction as the change. I made this history read-only everywhere, including the admin. A
user or loan with history cannot be deleted, so the record cannot be lost by accident.

## Design

The screens were drawn before they were built. The drawings are in `docs/design`.
