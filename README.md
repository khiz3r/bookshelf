# Book Shelf (Flask backend)

A small digital library web app: accounts, a private "My Shelf" and a public
"Community Shelf", Markdown support, and import/export in both JSON and
Markdown.

## Setup

```bash
cd bookshelf
python -m venv venv
source venv/bin/activate      # Windows: venv\Scripts\activate
pip install -r requirements.txt
python app.py
```

Then open http://127.0.0.1:5000 in your browser. The SQLite database is
created automatically at `instance/bookshelf.db` on first run.

## Features

- **Accounts** — register/login with hashed passwords (Flask-Login).
- **Database** — SQLite via SQLAlchemy (`User`, `Book` tables). Swap
  `SQLALCHEMY_DATABASE_URI` in `app.py` for Postgres/MySQL later if you want.
- **Visibility** — every book is marked `public` or `private`. Private books
  only you can see; public ones show up on the Community Shelf for everyone,
  logged in or not.
- **Markdown** — write or upload `.md` files; they're rendered to HTML on the
  read page. `.txt` books are shown as plain text.
- **Import/Export**
  - Export your shelf as a single JSON file, or as a `.zip` of individual
    `.md`/`.txt` files.
  - Import a JSON export (adds the books to your shelf).
  - Import one or more `.md`/`.txt` files directly as new books.
- **About page** at `/about`.

## Project layout

```
bookshelf/
  app.py            # routes
  models.py         # User, Book (SQLAlchemy models)
  requirements.txt
  templates/        # Jinja templates
  static/style.css
  instance/         # SQLite DB lives here (created at runtime)
```

## Notes / next steps

- `SECRET_KEY` defaults to a dev value — set the `SECRET_KEY` environment
  variable before deploying anywhere real.
- There's no admin panel yet; every user manages only their own books.
- File uploads are capped at 10 MB (`MAX_CONTENT_LENGTH` in `app.py`).
