# Loan Book Checker

Upload a loan file and see every problem in it, with the row number to fix.

Live demo: https://loan-book-checker.onrender.com. It needs an account, which I create on request.
It runs on a free plan, so the first visit after a quiet spell can take up to a minute.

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

Run the tests with `python manage.py test`.

To run it with Postgres, start Docker and run `docker compose up --build`. Then create your first
user with `docker compose exec web python manage.py createsuperuser`.

## Deploy

The `Dockerfile` is the production image: gunicorn, with static files served by whitenoise. Each
time it starts, it runs the migrations, which also create the Uploaders and Reviewers groups. Any
host that runs a Docker image and gives it a Postgres database will do. Set these on the host:

| Variable | Value |
| --- | --- |
| `DEBUG` | `0` |
| `SECRET_KEY` | A long random string, kept secret. Make one with `python -c "import secrets; print(secrets.token_urlsafe(50))"` |
| `DATABASE_URL` | The host's Postgres address, `postgres://user:password@host:5432/name` |
| `ALLOWED_HOSTS` | The address the app is served on, such as `loans.example.com` |
| `CSRF_TRUSTED_ORIGINS` | The same address with https, such as `https://loans.example.com` |
| `ADMIN_URL` | Where the admin is served, such as `manage-7f3k9q/`: no slash at the start, one at the end. Defaults to `admin/` |

With `DEBUG=0` the app only works over https:
- http is redirected to https;
- cookies are only sent over https;
- browsers are told to use https for an hour (`HSTS_SECONDS`, which I will raise once https is known
  to work).

The host must end https at its proxy and set `X-Forwarded-Proto`, which hosting platforms do.

After the first deploy, create the first user with `python manage.py createsuperuser` in the host's
shell. Then add the other users in the admin.

I set `ADMIN_URL` to an address that is hard to guess, so bots that scan for `/admin/` find
nothing. It comes from the environment because this repository is public. This only cuts down
noise: the admin is still protected by its login, strong passwords and https, and only my own
account has admin access. Make an address with
`python -c "import secrets; print(f'manage-{secrets.token_hex(6)}/')"`.

CI fails if `python manage.py check --deploy` gives any warning with these settings. I silenced one
check, HSTS preload, and the reason is in `config/settings.py`.

This is a demo: the upload page says to use made-up data only.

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
