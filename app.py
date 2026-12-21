import os, sqlite3, math
from functools import wraps
from flask import Flask, render_template, request, redirect, url_for, session, flash, jsonify
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "change-this-secret-before-deploying")
DB_PATH = os.environ.get("DATABASE_PATH", "/var/data/recipes.db")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD_HASH = os.environ.get("ADMIN_PASSWORD_HASH")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD")

def db():
    folder=os.path.dirname(DB_PATH)
    if folder: os.makedirs(folder,exist_ok=True)
    con=sqlite3.connect(DB_PATH)
    con.row_factory=sqlite3.Row
    return con

def init_db():
    with db() as con:
        con.execute("""CREATE TABLE IF NOT EXISTS recipes (
            output_id TEXT PRIMARY KEY, output_count INTEGER NOT NULL,
            ingredients TEXT NOT NULL
        )""")
init_db()

def admin_required(fn):
    @wraps(fn)
    def wrapped(*args,**kwargs):
        if not session.get("admin"):
            return redirect(url_for("login", next=request.path))
        return fn(*args,**kwargs)
    return wrapped

@app.route("/")
def index():
    with db() as con:
        ids=[r["output_id"] for r in con.execute("SELECT output_id FROM recipes ORDER BY output_id")]
    return render_template("index.html", item_ids=ids)

@app.get("/api/recipes")
def api_recipes():
    with db() as con:
        rows=con.execute("SELECT output_id, output_count, ingredients FROM recipes").fetchall()
    import json
    return jsonify({r["output_id"]: {"count":r["output_count"],"ingredients":json.loads(r["ingredients"])} for r in rows})

@app.route("/login", methods=["GET","POST"])
def login():
    if request.method=="POST":
        username=request.form.get("username","")
        password=request.form.get("password","")
        valid_user=username==ADMIN_USERNAME
        if ADMIN_PASSWORD_HASH:
            valid_pass=check_password_hash(ADMIN_PASSWORD_HASH,password)
        else:
            valid_pass=bool(ADMIN_PASSWORD) and password==ADMIN_PASSWORD
        if valid_user and valid_pass:
            session.clear()
            session["admin"]=True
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
    import json
    with db() as con:
        rows=con.execute("SELECT output_id, output_count, ingredients FROM recipes ORDER BY output_id").fetchall()
    recipes=[{"output_id":r["output_id"],"output_count":r["output_count"],"ingredients":json.loads(r["ingredients"])} for r in rows]
    return render_template("admin.html",recipes=recipes)

@app.post("/admin/save")
@admin_required
def save_recipe():
    import json,re
    output_id=request.form.get("output_id","").strip()
    try: output_count=int(request.form.get("output_count","1"))
    except ValueError: output_count=0
    ids=request.form.getlist("ingredient_id[]")
    counts=request.form.getlist("ingredient_count[]")
    ingredients=[]
    valid_id=re.compile(r"^[a-z0-9_.-]+:[a-z0-9_./-]+$")
    if not valid_id.fullmatch(output_id) or output_count<1:
        flash("Output ID must look like minecraft:item_name and count must be positive.")
        return redirect(url_for("admin"))
    for item_id,count in zip(ids,counts):
        item_id=item_id.strip()
        try: amount=int(count)
        except ValueError: amount=0
        if item_id and valid_id.fullmatch(item_id) and amount>0:
            ingredients.append({"id":item_id,"count":amount})
    if not ingredients:
        flash("Add at least one valid ingredient.")
        return redirect(url_for("admin"))
    with db() as con:
        con.execute("INSERT INTO recipes(output_id,output_count,ingredients) VALUES(?,?,?) ON CONFLICT(output_id) DO UPDATE SET output_count=excluded.output_count, ingredients=excluded.ingredients",
                    (output_id,output_count,json.dumps(ingredients)))
    flash("Recipe saved sitewide.")
    return redirect(url_for("admin"))

@app.post("/admin/delete")
@admin_required
def delete_recipe():
    with db() as con:
        con.execute("DELETE FROM recipes WHERE output_id=?",(request.form.get("output_id",""),))
    flash("Recipe deleted.")
    return redirect(url_for("admin"))

if __name__=="__main__":
    app.run(host="0.0.0.0",port=int(os.environ.get("PORT",5000)))
