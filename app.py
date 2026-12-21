import os, json, re
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import check_password_hash

import psycopg
from psycopg.rows import dict_row

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY")
if not app.secret_key:
    raise RuntimeError("Set SECRET_KEY in Vercel Environment Variables.")

ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH", "")
DATABASE_URL = os.environ.get("DATABASE_URL", "")

if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL to your Neon PostgreSQL connection string.")

def db():
    return psycopg.connect(DATABASE_URL, row_factory=dict_row, sslmode="require")

def init_db():
    with db() as con:
        con.execute("""
            CREATE TABLE IF NOT EXISTS recipes (
                output_id TEXT PRIMARY KEY,
                output_count INTEGER NOT NULL,
                ingredients JSONB NOT NULL
            )
        """)

def ensure_db():
    # Initialize on request so the Vercel module import itself does not require a DB connection.
    init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*args, **kwargs)
    return wrapped

@app.route("/")
def index():
    ensure_db()
    with db() as con:
        ids = [r["output_id"] for r in con.execute("SELECT output_id FROM recipes ORDER BY output_id").fetchall()]
    return render_template("index.html", item_ids=ids)

@app.get("/api/recipes")
def api_recipes():
    ensure_db()
    with db() as con:
        rows = con.execute("SELECT output_id, output_count, ingredients FROM recipes").fetchall()
    return jsonify({r["output_id"]: {"count": r["output_count"], "ingredients": r["ingredients"]} for r in rows})

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        username = request.form.get("username", "")
        password = request.form.get("password", "")
        valid_user = bool(ADMIN_USERNAME) and username == ADMIN_USERNAME
        if ADMIN_PASSWORD_HASH:
            valid_pass = check_password_hash(ADMIN_PASSWORD_HASH, password)
        else:
            valid_pass = bool(ADMIN_PASSWORD) and password == ADMIN_PASSWORD
        if valid_user and valid_pass:
            session.clear()
            session["admin"] = True
            return redirect(request.args.get("next") or url_for("admin"))
        flash("Invalid username or password.")
    return render_template("login.html")

@app.post("/logout")
def logout():
    session.clear()
    return redirect(url_for("index"))

@app.route("/admin", methods=["GET"])
@admin_required
def admin():
    ensure_db()
    with db() as con:
        rows = con.execute("SELECT output_id, output_count, ingredients FROM recipes ORDER BY output_id").fetchall()
    recipes = [{"output_id": r["output_id"], "output_count": r["output_count"], "ingredients": r["ingredients"]} for r in rows]
    return render_template("admin.html", recipes=recipes)

@app.post("/admin/save")
@admin_required
def save_recipe():
    ensure_db()
    output_id = request.form.get("output_id", "").strip()
    try:
        output_count = int(request.form.get("output_count", "1"))
    except ValueError:
        output_count = 0
    ids = request.form.getlist("ingredient_id[]")
    counts = request.form.getlist("ingredient_count[]")
    ingredients = []
    valid_id = re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
    if not valid_id.fullmatch(output_id) or output_count < 1:
        flash("Output ID must look like namespace:item_name and count must be positive.")
        return redirect(url_for("admin"))
    for item_id, count in zip(ids, counts):
        item_id = item_id.strip()
        try:
            amount = int(count)
        except ValueError:
            amount = 0
        if item_id and valid_id.fullmatch(item_id) and amount > 0:
            ingredients.append({"id": item_id, "count": amount})
    if not ingredients:
        flash("Add at least one valid ingredient.")
        return redirect(url_for("admin"))
    with db() as con:
        con.execute("""
            INSERT INTO recipes(output_id, output_count, ingredients)
            VALUES (%s, %s, %s)
            ON CONFLICT(output_id) DO UPDATE
            SET output_count=EXCLUDED.output_count, ingredients=EXCLUDED.ingredients
        """, (output_id, output_count, json.dumps(ingredients)))
    flash("Recipe saved sitewide.")
    return redirect(url_for("admin"))

@app.post("/admin/delete")
@admin_required
def delete_recipe():
    ensure_db()
    with db() as con:
        con.execute("DELETE FROM recipes WHERE output_id=%s", (request.form.get("output_id", ""),))
    flash("Recipe deleted.")
    return redirect(url_for("admin"))

# Vercel imports this Flask app as the serverless entry point.
