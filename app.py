import io
import json
import os
import zipfile

from flask import Flask, abort, flash, redirect, render_template, request, send_file, url_for
from flask_login import (
    LoginManager,
    current_user,
    login_required,
    login_user,
    logout_user,
)
import markdown as md_lib
from werkzeug.security import check_password_hash, generate_password_hash

from models import Book, User, db

basedir = os.path.abspath(os.path.dirname(__file__))

app = Flask(__name__)
app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", "dev-secret-change-me")
app.config["SQLALCHEMY_DATABASE_URI"] = "sqlite:///" + os.path.join(
    basedir, "instance", "bookshelf.db"
)
app.config["SQLALCHEMY_TRACK_MODIFICATIONS"] = False
app.config["MAX_CONTENT_LENGTH"] = 10 * 1024 * 1024  # 10 MB upload cap

db.init_app(app)

login_manager = LoginManager(app)
login_manager.login_view = "login"


@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))


def safe_filename(name, ext):
    cleaned = "".join(c if c.isalnum() or c in ("-", "_") else "_" for c in name).strip("_")
    return (cleaned or "book") + "." + ext


DEFAULT_BOOKS = [
    {
        "title": "Welcome to Book Shelf",
        "author": "Book Shelf Team",
        "genre": "guide",
        "format": "md",
        "content": (
            "# Welcome to Book Shelf\n\n"
            "This is a demo book so your shelf isn't empty on first run.\n\n"
            "## Getting started\n\n"
            "- Click **+ Add Book** to create your own\n"
            "- Mark a book *public* to share it on the Community Shelf\n"
            "- Write or upload in Markdown (`.md`) or plain text (`.txt`)\n"
            "- Export your library any time as JSON or a `.zip` of files\n"
        ),
    },
    {
        "title": "Markdown Cheat Sheet",
        "author": "Book Shelf Team",
        "genre": "reference",
        "format": "md",
        "content": (
            "# Markdown Cheat Sheet\n\n"
            "## Headings\nUse `#`, `##`, `###` for headings.\n\n"
            "## Emphasis\n*italic*, **bold**, ***bold italic***\n\n"
            "## Lists\n- item one\n- item two\n\n1. first\n2. second\n\n"
            "## Code\n`inline code` or a fenced block:\n\n```\nprint('hello')\n```\n"
        ),
    },
    {
        "title": "A Quiet Morning",
        "author": "Anon",
        "genre": "short story",
        "format": "txt",
        "content": (
            "A Quiet Morning\n\n"
            "The kettle clicked off just as the sun cleared the rooftops. Mara carried "
            "her cup to the window and watched the street wake up in pieces: a shutter "
            "rolled open, a bicycle bell, the baker's door propped with a brick. She "
            "didn't have anywhere to be for another hour, and that felt like the whole "
            "point of the morning."
        ),
    },
    {
        "title": "Changelog",
        "author": "Book Shelf Team",
        "genre": "notes",
        "format": "md",
        "content": (
            "# Changelog\n\n"
            "## v1.0\n"
            "- Accounts with My Shelf and a public Community Shelf\n"
            "- Markdown support with in-browser rendering\n"
            "- Import and export as JSON or Markdown/text files\n"
        ),
    },
]


def seed_default_books():
    if Book.query.count() > 0:
        return
    owner = User.query.filter_by(username="library").first()
    if not owner:
        # System account that owns the starter books; not meant to be logged into.
        owner = User(
            username="library",
            password_hash=generate_password_hash(os.urandom(16).hex()),
        )
        db.session.add(owner)
        db.session.flush()
    for b in DEFAULT_BOOKS:
        db.session.add(
            Book(
                title=b["title"],
                author=b["author"],
                genre=b["genre"],
                format=b["format"],
                content=b["content"],
                visibility="public",
                owner_id=owner.id,
            )
        )
    db.session.commit()


@app.route("/")
def index():
    if current_user.is_authenticated:
        return redirect(url_for("shelf"))
    return redirect(url_for("community"))


@app.route("/about")
def about():
    return render_template("about.html")


@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        if not username or not password:
            flash("Username and password are required.", "error")
            return render_template("register.html")
        if User.query.filter(db.func.lower(User.username) == username.lower()).first():
            flash("That username is already taken.", "error")
            return render_template("register.html")
        user = User(username=username, password_hash=generate_password_hash(password))
        db.session.add(user)
        db.session.commit()
        login_user(user)
        return redirect(url_for("shelf"))
    return render_template("register.html")


@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        password = request.form.get("password", "")
        user = User.query.filter(db.func.lower(User.username) == username.lower()).first()
        if not user or not check_password_hash(user.password_hash, password):
            flash("Invalid username or password.", "error")
            return render_template("login.html")
        login_user(user)
        return redirect(url_for("shelf"))
    return render_template("login.html")


@app.route("/logout")
@login_required
def logout():
    logout_user()
    return redirect(url_for("login"))


@app.route("/shelf")
@login_required
def shelf():
    query = request.args.get("q", "").strip()
    books_q = Book.query.filter_by(owner_id=current_user.id)
    if query:
        like = f"%{query}%"
        books_q = books_q.filter(db.or_(Book.title.ilike(like), Book.author.ilike(like)))
    books = books_q.order_by(Book.date_added.desc()).all()
    return render_template("shelf.html", books=books, query=query)


@app.route("/community")
def community():
    query = request.args.get("q", "").strip()
    books_q = Book.query.filter_by(visibility="public")
    if query:
        like = f"%{query}%"
        books_q = books_q.filter(db.or_(Book.title.ilike(like), Book.author.ilike(like)))
    books = books_q.order_by(Book.date_added.desc()).all()
    return render_template("community.html", books=books, query=query)


def _book_owned_or_404(book_id):
    book = Book.query.get_or_404(book_id)
    if book.owner_id != current_user.id:
        abort(403)
    return book


@app.route("/book/new", methods=["GET", "POST"])
@login_required
def book_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        if not title:
            flash("Title is required.", "error")
            return render_template("book_form.html", book=None)
        content = request.form.get("content", "")
        fmt = request.form.get("format", "txt")
        upload = request.files.get("file")
        if upload and upload.filename:
            content = upload.read().decode("utf-8", errors="replace")
            if upload.filename.lower().endswith(".md"):
                fmt = "md"
            elif upload.filename.lower().endswith(".txt"):
                fmt = "txt"
        book = Book(
            title=title,
            author=request.form.get("author", "").strip(),
            genre=request.form.get("genre", "").strip(),
            format=fmt,
            content=content,
            visibility="public" if request.form.get("visibility") == "public" else "private",
            owner_id=current_user.id,
        )
        db.session.add(book)
        db.session.commit()
        flash("Book added.", "success")
        return redirect(url_for("shelf"))
    return render_template("book_form.html", book=None)


@app.route("/book/<int:book_id>/edit", methods=["GET", "POST"])
@login_required
def book_edit(book_id):
    book = _book_owned_or_404(book_id)
    if request.method == "POST":
        book.title = request.form.get("title", "").strip() or book.title
        book.author = request.form.get("author", "").strip()
        book.genre = request.form.get("genre", "").strip()
        book.visibility = "public" if request.form.get("visibility") == "public" else "private"
        fmt = request.form.get("format", book.format)
        upload = request.files.get("file")
        if upload and upload.filename:
            book.content = upload.read().decode("utf-8", errors="replace")
            if upload.filename.lower().endswith(".md"):
                fmt = "md"
            elif upload.filename.lower().endswith(".txt"):
                fmt = "txt"
        else:
            book.content = request.form.get("content", book.content)
        book.format = fmt
        db.session.commit()
        flash("Book updated.", "success")
        return redirect(url_for("shelf"))
    return render_template("book_form.html", book=book)


@app.route("/book/<int:book_id>/delete", methods=["POST"])
@login_required
def book_delete(book_id):
    book = _book_owned_or_404(book_id)
    db.session.delete(book)
    db.session.commit()
    flash("Book deleted.", "success")
    return redirect(url_for("shelf"))


def _check_viewable(book):
    if book.visibility != "public" and (
        not current_user.is_authenticated or book.owner_id != current_user.id
    ):
        abort(403)


@app.route("/book/<int:book_id>/view")
def book_view(book_id):
    book = Book.query.get_or_404(book_id)
    _check_viewable(book)
    rendered = md_lib.markdown(book.content or "", extensions=["extra", "sane_lists"]) if book.format == "md" else None
    return render_template("read.html", book=book, rendered=rendered)


@app.route("/book/<int:book_id>/download")
def book_download(book_id):
    book = Book.query.get_or_404(book_id)
    _check_viewable(book)
    ext = book.format or "txt"
    buf = io.BytesIO((book.content or "").encode("utf-8"))
    mimetype = "text/markdown" if ext == "md" else "text/plain"
    return send_file(
        buf, as_attachment=True, download_name=safe_filename(book.title, ext), mimetype=mimetype
    )


@app.route("/export/json")
@login_required
def export_json():
    books = Book.query.filter_by(owner_id=current_user.id).all()
    data = [b.to_dict() for b in books]
    buf = io.BytesIO(json.dumps(data, indent=2).encode("utf-8"))
    return send_file(
        buf,
        as_attachment=True,
        download_name=f"{current_user.username}_bookshelf_export.json",
        mimetype="application/json",
    )


@app.route("/export/md")
@login_required
def export_md():
    books = Book.query.filter_by(owner_id=current_user.id).all()
    buf = io.BytesIO()
    used_names = set()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        for b in books:
            ext = b.format or "txt"
            name = safe_filename(b.title, ext)
            while name in used_names:
                name = safe_filename(b.title + "_" + os.urandom(2).hex(), ext)
            used_names.add(name)
            header = f"# {b.title}\n\n*by {b.author or 'Unknown'}*\n\n" if ext == "md" else ""
            zf.writestr(name, header + (b.content or ""))
    buf.seek(0)
    return send_file(
        buf,
        as_attachment=True,
        download_name=f"{current_user.username}_bookshelf_export.zip",
        mimetype="application/zip",
    )


@app.route("/import/json", methods=["POST"])
@login_required
def import_json():
    file = request.files.get("file")
    if not file or not file.filename:
        flash("No file selected.", "error")
        return redirect(url_for("shelf"))
    try:
        data = json.loads(file.read().decode("utf-8"))
        if not isinstance(data, list):
            raise ValueError("Invalid format")
        count = 0
        for item in data:
            if not isinstance(item, dict):
                continue
            visibility = item.get("visibility") if item.get("visibility") in ("public", "private") else "private"
            book = Book(
                title=(item.get("title") or "Untitled")[:200],
                author=(item.get("author") or "")[:200],
                genre=(item.get("genre") or "")[:100],
                format="md" if item.get("format") == "md" else "txt",
                content=item.get("content") or "",
                visibility=visibility,
                owner_id=current_user.id,
            )
            db.session.add(book)
            count += 1
        db.session.commit()
        flash(f"Imported {count} book(s) from JSON.", "success")
    except Exception:
        flash("Could not import file. Make sure it's a valid Book Shelf JSON export.", "error")
    return redirect(url_for("shelf"))


@app.route("/import/md", methods=["POST"])
@login_required
def import_md():
    files = request.files.getlist("files")
    count = 0
    for f in files:
        if not f.filename or "." not in f.filename:
            continue
        ext = f.filename.rsplit(".", 1)[-1].lower()
        if ext not in ("md", "txt"):
            continue
        content = f.read().decode("utf-8", errors="replace")
        title = f.filename.rsplit(".", 1)[0]
        book = Book(
            title=title[:200] or "Untitled",
            format=ext,
            content=content,
            visibility="private",
            owner_id=current_user.id,
        )
        db.session.add(book)
        count += 1
    db.session.commit()
    flash(f"Imported {count} file(s).", "success")
    return redirect(url_for("shelf"))


@app.errorhandler(403)
def forbidden(_e):
    return render_template("error.html", code=403, message="You don't have access to that book."), 403


@app.errorhandler(404)
def not_found(_e):
    return render_template("error.html", code=404, message="That page or book doesn't exist."), 404


def init_db():
    os.makedirs(os.path.join(basedir, "instance"), exist_ok=True)
    with app.app_context():
        db.create_all()
        seed_default_books()


# Run on import so the DB exists whether the app is started with
# `python app.py` or via a production server like gunicorn (`gunicorn app:app`).
init_db()

if __name__ == "__main__":
    app.run(debug=True)