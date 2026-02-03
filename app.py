import os
import math
from datetime import datetime

from dotenv import load_dotenv
from flask import Flask, render_template, request, redirect, url_for, session, flash, abort

load_dotenv()

app = Flask(__name__)
app.config["SECRET_KEY"] = os.getenv("SECRET_KEY", "dev-secret")

DEBUG = os.getenv("FLASK_DEBUG", "0") == "1"
PORT = int(os.getenv("FLASK_PORT", "5000"))

ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD", "1234")

BOOKS = []
NEXT_ID = 1


def seed():
    global BOOKS, NEXT_ID
    if BOOKS:
        return
    samples = [
        (
            "La Promesse de l'aube",
            "Romain Gary",
            1960,
            "Récit autobiographique où Romain Gary raconte son enfance et l'amour inconditionnel de sa mère, qui nourrit chez lui l'ambition et la force de devenir un grand homme."
        ),
        (
            "À l'ombre des jeunes filles en fleurs",
            "Marcel Proust",
            1919,
            "Deuxième tome de 'À la recherche du temps perdu', le narrateur découvre l'amour et les premières émotions adolescentes dans un univers marqué par la mémoire et le temps."
        ),
        (
            "Voyage au bout de la nuit",
            "Louis-Ferdinand Céline",
            1932,
            "Roman sombre et puissant qui suit Bardamu à travers la guerre, l'Afrique coloniale et l'Amérique industrielle, dénonçant l'absurdité et la brutalité du monde moderne."
        ),
        (
            "Stupeur et Tremblements",
            "Amélie Nothomb",
            1999,
            "Roman inspiré de l'expérience de l'auteure au Japon, décrivant avec humour et ironie les différences culturelles et la hiérarchie rigide du monde professionnel japonais."
        ),
        (
            "L'Insoutenable Légèreté de l'être",
            "Milan Kundera",
            1984,
            "Roman philosophique explorant l'amour, la liberté et le poids des choix humains dans le contexte du Printemps de Prague et de l'occupation soviétique."
        ),
        (
            "Les Raisins de la colère",
            "John Steinbeck",
            1939,
            "Fresque sociale relatant l'exode d'une famille américaine pendant la Grande Dépression, confrontée à la misère, à l'injustice et à la lutte pour la dignité."
        ),
    ]
    for t, a, y, d in samples:
        add_book({"title": t, "author": a, "year": y, "description": d})


def add_book(data):
    global NEXT_ID, BOOKS
    now = datetime.utcnow().isoformat()
    book = {
        "id": NEXT_ID,
        "title": data["title"],
        "author": data["author"],
        "year": data["year"],
        "description": data.get("description", ""),
        "created_at": now,
        "updated_at": now,
    }
    BOOKS.append(book)
    NEXT_ID += 1
    return book


def get_book_or_404(book_id: int):
    for b in BOOKS:
        if b["id"] == book_id:
            return b
    abort(404)


def validate_book_form(form):
    errors = {}
    title = (form.get("title") or "").strip()
    author = (form.get("author") or "").strip()
    year_raw = (form.get("year") or "").strip()
    description = (form.get("description") or "").strip()

    if len(title) < 2:
        errors["title"] = "Titre trop court (min 2 caractères)."

    if len(author) < 2:
        errors["author"] = "Auteur trop court (min 2 caractères)."

    year = None
    if not year_raw:
        errors["year"] = "Année obligatoire."
    else:
        try:
            year = int(year_raw)
            if year < 1000 or year > datetime.now().year + 1:
                errors["year"] = "Année invalide."
        except ValueError:
            errors["year"] = "Année invalide (nombre attendu)."

    cleaned = {"title": title, "author": author, "year": year, "description": description}
    return cleaned, errors


def is_logged_in():
    return bool(session.get("user_email"))


def require_login():
    if not is_logged_in():
        flash("Vous devez être connecté pour accéder à cette page.", "error")
        return redirect(url_for("login", next=request.path))
    return None


@app.before_request
def _before():
    seed()


@app.get("/")
def home():
    if not is_logged_in():
        return redirect(url_for("login"))
    return redirect(url_for("books_list"))


@app.get("/login")
def login():
    if is_logged_in():
        return redirect(url_for("books_list"))
    next_url = request.args.get("next") or url_for("books_list")
    return render_template("login.html", next_url=next_url)


@app.post("/login")
def login_post():
    email = (request.form.get("email") or "").strip().lower()
    password = (request.form.get("password") or "").strip()
    next_url = request.form.get("next_url") or url_for("books_list")

    if not email or "@" not in email:
        flash("Email invalide.", "error")
        return render_template("login.html", next_url=next_url)

    if password != ADMIN_PASSWORD:
        flash("Mot de passe incorrect.", "error")
        return render_template("login.html", next_url=next_url)

    session["user_email"] = email
    flash("Connexion réussie.", "success")
    return redirect(next_url)


@app.get("/logout")
def logout():
    session.clear()
    flash("Déconnexion réussie.", "success")
    return redirect(url_for("login"))


@app.get("/books")
def books_list():
    guard = require_login()
    if guard:
        return guard

    q = (request.args.get("q") or "").strip().lower()
    author_filter = (request.args.get("author") or "").strip().lower()

    try:
        page = max(1, int(request.args.get("page", "1")))
    except ValueError:
        page = 1

    per_page = 5

    filtered = BOOKS[:]
    if q:
        filtered = [b for b in filtered if q in b["title"].lower()]
    if author_filter:
        filtered = [b for b in filtered if author_filter in b["author"].lower()]

    total = len(filtered)
    total_pages = max(1, math.ceil(total / per_page))
    if page > total_pages:
        page = total_pages

    start = (page - 1) * per_page
    end = start + per_page
    items = filtered[start:end]

    return render_template(
        "books_list.html",
        books=items,
        q=request.args.get("q", ""),
        author=request.args.get("author", ""),
        page=page,
        total_pages=total_pages,
        total=total,
    )


@app.get("/books/<int:book_id>")
def book_detail(book_id):
    guard = require_login()
    if guard:
        return guard
    book = get_book_or_404(book_id)
    return render_template("book_detail.html", book=book)


@app.get("/books/new")
def book_new():
    guard = require_login()
    if guard:
        return guard
    return render_template("book_form.html", mode="create", book=None, errors={}, form_data={})


@app.post("/books/new")
def book_new_post():
    guard = require_login()
    if guard:
        return guard

    cleaned, errors = validate_book_form(request.form)
    if errors:
        flash("Veuillez corriger les erreurs.", "error")
        return render_template("book_form.html", mode="create", book=None, errors=errors, form_data=request.form)

    book = add_book(cleaned)
    flash("Livre ajouté.", "success")
    return redirect(url_for("book_detail", book_id=book["id"]))


@app.get("/books/<int:book_id>/edit")
def book_edit(book_id):
    guard = require_login()
    if guard:
        return guard
    book = get_book_or_404(book_id)
    return render_template("book_form.html", mode="edit", book=book, errors={}, form_data=book)


@app.post("/books/<int:book_id>/edit")
def book_edit_post(book_id):
    guard = require_login()
    if guard:
        return guard

    book = get_book_or_404(book_id)
    cleaned, errors = validate_book_form(request.form)
    if errors:
        flash("Veuillez corriger les erreurs.", "error")
        return render_template("book_form.html", mode="edit", book=book, errors=errors, form_data=request.form)

    book["title"] = cleaned["title"]
    book["author"] = cleaned["author"]
    book["year"] = cleaned["year"]
    book["description"] = cleaned["description"]
    book["updated_at"] = datetime.utcnow().isoformat()

    flash("Livre modifié.", "success")
    return redirect(url_for("book_detail", book_id=book["id"]))


@app.get("/books/<int:book_id>/delete")
def book_delete_confirm(book_id):
    guard = require_login()
    if guard:
        return guard
    book = get_book_or_404(book_id)
    return render_template("confirm_delete.html", book=book)


@app.post("/books/<int:book_id>/delete")
def book_delete(book_id):
    guard = require_login()
    if guard:
        return guard

    get_book_or_404(book_id)

    global BOOKS
    BOOKS = [b for b in BOOKS if b["id"] != book_id]

    flash("Livre supprimé.", "success")
    return redirect(url_for("books_list"))


@app.errorhandler(404)
def not_found(e):
    return render_template("404.html"), 404


@app.errorhandler(500)
def server_error(e):
    return render_template("500.html"), 500


if __name__ == "__main__":
    app.run(debug=DEBUG, port=PORT)
