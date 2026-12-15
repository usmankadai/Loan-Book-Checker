# Loan Book Checker

A small Django app that checks loan files for mistakes. It supports an application for a Junior
Developer role on a finance team that automates manual work with Python, Django and SQL.

## How to work with me

- I am learning Django. I know React, TypeScript, PHP and SQL. Explain new Django ideas by
  comparing them with those, in two or three sentences.
- **Do not write anything marked "mine" below.** Give hints, ask questions and review what I write.
  If I ask you to write it anyway, remind me once that I need to explain it in an interview.
- One milestone at a time. Stop at the end of each, and ask me to explain one part of it back.
- Say when you are unsure. Check the docs for the Django version in `requirements.txt`.

## Rules for the code

- Money is always `Decimal`, never `float`.
- `loans/checks/` stays plain Python, with no Django imports.
- Views stay thin: they read the request, call a function and render a template.
- No query inside a loop. Use `select_related`, `prefetch_related`, `bulk_create` or an aggregate.
- Anything that changes data is a POST with a CSRF token.
- Every rule and every view has a test. `python manage.py test` passes before each commit.
- No new packages without asking me. No JavaScript framework.
- Plain English in the interface. Labels on every field, and it must work with a keyboard.

## Milestones

### 1. Models and the first rule (Wednesday)

- **Mine:** the three models in `loans/models.py`, using the notes in that file.
- **Mine:** `duplicate_refs` in `loans/checks/rules.py`. Delete the `@skip` above its tests.
- **You:** `loans/admin.py`, once my models exist. Then walk me through `makemigrations` and `migrate`.

Done when: I can add a loan in the admin, and the duplicate tests pass.

### 2. Save the upload (Wednesday)

- **Mine:** `balance_mismatch`, with its tests switched on.
- **You:** a function that saves an import, its loans and its issues in one transaction, and returns
  the import. If anything fails, nothing is saved. After an upload, redirect to that import's page.
- Values that cannot be read become null. The issue message keeps the original text.

Done when: the sample file gives exactly 16 issues (4 missing, 3 bad dates, 2 ending early,
3 duplicates, 4 balances), and a test checks that.

### 3. Set up the design (Thursday)

The screens are already drawn. **Build from them. Do not invent a different design.**

- **Canvas:** https://claude.ai/artifact/MsCWqMJg38H9dvxniS7c85
- **The same screens as files:** `docs/design/*.dc.html`. Read these if you cannot open the link. The
  link is private to my account. They are drawings to copy from, so never serve or import them.

| File | Screen |
| --- | --- |
| `Main.dc.html` | **Review page (chosen):** a list of problems |
| `ReviewB.dc.html` | Not chosen: rows as they are in the file |
| `ReviewC.dc.html` | Not chosen: one problem at a time |
| `Upload.dc.html`, `UploadError.dc.html` | Upload, and upload with an error |
| `Correct.dc.html` | Correct one value, showing the sum behind it |
| `Done.dc.html` | Nothing left to review |
| `Summary.dc.html`, `History.dc.html`, `SignIn.dc.html` | Summary, history of changes, sign in |
| `ReviewPhone.dc.html`, `CorrectPhone.dc.html` | Phone layouts |

**The review page is option A, `Main.dc.html`. Build that one.** It is the quickest to scan and the
simplest to build, and its Correct button opens `Correct.dc.html`, which shows the sum behind the
problem. B needs a wide screen, and C is slower for a long list. Ignore `ReviewB.dc.html` and
`ReviewC.dc.html`: they are kept only to show what was considered.

**Put these in `loans/static/loans/style.css` as CSS variables,** and use only them in the rest of the CSS:

| Use | Value |
| --- | --- |
| Text | `#16211D` |
| Quieter text | `#52605A` |
| Thin lines | `#CDD6D1` |
| Actions only: buttons and links | `#14573F` |
| The wrong value, always next to words that say what is wrong | `#FFE39A` |
| Errors | `#9B2317` |
| Keyboard focus | `#B87400` |
| Background of a notice | `#F3F6F4` |

- Font: Public Sans, saved in the project and served by us, with `font-variant-numeric: tabular-nums`.
- Headings 30px and 20px, text 16px, tables 15px. Buttons 44px tall, or 36px inside a desktop table.
- Money is right-aligned when it is in a column of its own. Corners are 4px. No shadows, gradients or icons.
- Below 700px wide, the review table becomes the list in `ReviewPhone.dc.html`.
- The names, times and history in the drawings are examples. Everything on the real pages comes from
  the database. Only show **Accept** to reviewers.

Done when: the colours, type and spacing are in the CSS, and the upload page matches its drawing.

### 4. Review page (Thursday)

- **You:** build it to match `docs/design/Main.dc.html`: an import's issues, filtered by open, fixed and accepted, with
  a button to accept each one, and a form to correct the value. Show 50 at a time.
- A correction runs the checks again for that import. Fixing one value can create or clear others,
  especially duplicates.
- Compare a screenshot of the real page with the design, at desktop and phone widths, and list the
  differences before saying it is finished.

Done when: I can take the sample file from 16 open issues to none, and the page matches the design.

### 5. Summary in SQL (Thursday)

- **Mine:** the SQL, written by hand first in `docs/summary.sql`: total lent, total outstanding,
  number and value of late loans, and the five borrowers who owe the most.
- **You:** the same figures with the Django ORM, on a summary page, with a test that compares them
  with numbers I worked out by hand from a handful of loans.

Done when: the page and my SQL agree.

### 6. Sign in and change history

- Use Django's built-in authentication. Do not write our own password handling. There is no public
  sign-up: I create users in the admin.
- Every page except sign in needs a signed-in user.
- Two groups, created in a migration: **Uploaders** can upload and correct values, and **Reviewers** can
  also accept issues. Check this in the view, not only by hiding the button.
- **Mine:** a `Change` model: who, when, which loan, which field, the old value, the new value, and
  whether it was a correction or an acceptance.
- **You:** record the change in the same transaction as the edit, so one can never be saved without the
  other. Changes are read-only everywhere, including the admin.
- Show the history on the import page, newest first.

Tests to include: a signed-out visitor is sent to sign in, an uploader who posts straight to the accept
URL gets a 403, and a failed edit leaves no history behind.

Done when: those tests pass, and I can say why hiding a button is not security.

### 7. Ship it

- `docker compose up --build` works, CI is green and it is deployed with `DEBUG=0` and a real
  `SECRET_KEY`.
- **Do not deploy publicly before milestone 6.** Say on the upload page that this is a demo and only
  made-up data should be used.
- Run `python manage.py check --deploy` with the production settings and deal with each warning.

## Leave out

AI features, charts, React, an API, multiple currencies and interest calculations. If there is time
left, use it to practise explaining the code.
