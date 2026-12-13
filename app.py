import os
import sqlite3
from flask import Flask, render_template, request

app = Flask(__name__)


def init_db() -> sqlite3.Connection:
    """Initialise une base SQLite en mémoire avec des données de démonstration."""
    conn = sqlite3.connect(":memory:", check_same_thread=False)
    conn.row_factory = sqlite3.Row

    with conn:
        conn.execute(
            """
            CREATE TABLE users (
                id INTEGER PRIMARY KEY,
                name TEXT NOT NULL,
                password TEXT NOT NULL
            )
            """
        )
        users_data = [
            (1, "Admin", "secret123"),
            (2, "User_A", "pass456"),
            (3, "User_B", "pass789"),
            (4, "Guest", "welcome"),
        ]
        conn.executemany(
            "INSERT INTO users (id, name, password) VALUES (?, ?, ?)",
            users_data,
        )

    return conn


db_connection = init_db()


def search_users(user_input: str, mode: str) -> tuple[list[sqlite3.Row], str]:
    """Exécute la recherche selon le mode ('buggy' ou 'fixed') et retourne (résultats, sql_affiché)."""
    cursor = db_connection.cursor()

    if mode == "buggy":
        # Vulnérable : concaténation / interpolation directe de l'entrée utilisateur
        executed_sql = (
            f"SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';"
        )
        cursor.execute(executed_sql)
        display_sql = executed_sql
    else:
        # Sécurisé : requête paramétrée avec placeholders '?'
        sql = "SELECT * FROM users WHERE name = ? AND password = ?"
        cursor.execute(sql, (user_input, "secret123"))
        display_sql = f"{sql}  |  params = ({user_input!r}, 'secret123')"

    return cursor.fetchall(), display_sql


def handle_search(mode: str):
    results = []
    user_input = ""
    executed_sql = ""

    if request.method == "POST":
        user_input = request.form.get("user_input", "")
        results, executed_sql = search_users(user_input, mode)

    return render_template(
        "index.html",
        results=results,
        user_input=user_input,
        mode=mode,
        executed_sql=executed_sql,
    )


@app.route("/", methods=["GET", "POST"])
def index():
    return handle_search("buggy")


@app.route("/fix", methods=["GET", "POST"])
def fix():
    return handle_search("fixed")


if __name__ == "__main__":
    debug_enabled = os.environ.get("FLASK_DEBUG", "1") == "1"
    app.run(debug=debug_enabled)