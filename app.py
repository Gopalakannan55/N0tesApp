import os
from flask import Flask, render_template, request, redirect, session, url_for, g, flash
import psycopg2
import psycopg2.extras
from werkzeug.security import generate_password_hash, check_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "dev-secret")  # override in Render env

def get_db():
    if 'db' not in g:
        DATABASE_URL = os.environ.get("DATABASE_URL")
        if not DATABASE_URL:
            raise RuntimeError("DATABASE_URL not set.")
        # For Render Postgres, passing the URL works
        g.db = psycopg2.connect(DATABASE_URL, sslmode='require')
    return g.db

@app.teardown_appcontext
def close_connection(exception):
    db = g.pop('db', None)
    if db is not None:
        db.close()

@app.route("/")
def index():
    if "user_id" in session:
        return redirect(url_for("notes"))
    return render_template("index.html")

@app.route("/register", methods=["GET", "POST"])
def register():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = generate_password_hash(request.form["password"])
        db = get_db()
        cur = db.cursor()
        try:
            cur.execute("INSERT INTO users (username, password) VALUES (%s, %s)", (username, password))
            db.commit()
            flash("Account created. Please log in.", "success")
            return redirect(url_for("login"))
        except Exception:
            db.rollback()
            flash("Username already exists or error creating user.", "error")
    return render_template("register.html")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form["username"].strip()
        password = request.form["password"]
        db = get_db()
        cur = db.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        if user and check_password_hash(user['password'], password):
            session["user_id"] = user['id']
            session["username"] = user['username']
            return redirect(url_for("notes"))
        flash("Invalid credentials", "error")
    return render_template("login.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/notes", methods=["GET", "POST"])
def notes():
    if "user_id" not in session:
        return redirect(url_for("login"))

    db = get_db()
    cur = db.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    # Handle add note via POST
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "").strip()
        if not title:
            title = "Untitled"
        if content:
            cur.execute(
                "INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
                (session["user_id"], title, content)
            )
            db.commit()
        return redirect(url_for("notes"))

    # GET: list/search
    q = request.args.get("q", "").strip()
    if q:
        cur.execute(
            "SELECT * FROM notes WHERE user_id=%s AND (title ILIKE %s OR content ILIKE %s) ORDER BY created_at DESC",
            (session["user_id"], f"%{q}%", f"%{q}%")
        )
    else:
        cur.execute("SELECT * FROM notes WHERE user_id=%s ORDER BY created_at DESC", (session["user_id"],))
    notes = cur.fetchall()
    return render_template("notes.html", notes=notes, q=q)

@app.route("/add_note", methods=["GET", "POST"])
def add_note():
    if "user_id" not in session:
        return redirect(url_for("login"))
    if request.method == "POST":
        title = request.form.get("title", "").strip() or "Untitled"
        content = request.form.get("content", "").strip()
        if content:
            db = get_db()
            cur = db.cursor()
            cur.execute("INSERT INTO notes (user_id, title, content) VALUES (%s, %s, %s)",
                        (session["user_id"], title, content))
            db.commit()
            return redirect(url_for("notes"))
    return render_template("add_note.html")

@app.route("/edit/<int:note_id>", methods=["GET", "POST"])
def edit(note_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    db = get_db()
    cur = db.cursor(cursor_factory=psycopg2.extras.RealDictCursor)

    if request.method == "POST":
        title = request.form.get("title", "").strip() or "Untitled"
        content = request.form.get("content", "").strip()
        cur.execute("UPDATE notes SET title=%s, content=%s, updated_at=NOW() WHERE id=%s AND user_id=%s",
                    (title, content, note_id, session["user_id"]))
        db.commit()
        return redirect(url_for("notes"))

    cur.execute("SELECT * FROM notes WHERE id=%s AND user_id=%s", (note_id, session["user_id"]))
    note = cur.fetchone()
    if not note:
        flash("Note not found or not permitted.", "error")
        return redirect(url_for("notes"))
    return render_template("edit.html", note=note)

@app.route("/delete/<int:note_id>", methods=["POST"])
def delete(note_id):
    if "user_id" not in session:
        return redirect(url_for("login"))
    db = get_db()
    cur = db.cursor()
    cur.execute("DELETE FROM notes WHERE id=%s AND user_id=%s", (note_id, session["user_id"]))
    db.commit()
    return redirect(url_for("notes"))

if __name__ == "__main__":
    app.run(debug=True)
