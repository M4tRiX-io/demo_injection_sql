from flask import Flask, render_template, request
import sqlite3

app = Flask(__name__)


def init_db():
    # Connexion en mémoire (parfait pour une démo rapide)
    # Pour tout afficher il faut écrure ' OR '1'='1' --
    conn = sqlite3.connect(':memory:', check_same_thread=False)
    cursor = conn.cursor()
    cursor.execute("CREATE TABLE users (id INTEGER, name TEXT, password TEXT)")

    data = [
        (1, 'Admin', 'secret123'),
        (2, 'User_A', 'pass456'),
        (3, 'User_B', 'pass789'),
        (4, 'Guest', 'welcome'),
    ]
    cursor.executemany("INSERT INTO users VALUES (?, ?, ?)", data)
    conn.commit()
    return conn


# Initialisation de la base de données
db_connection = init_db()


@app.route('/', methods=['GET', 'POST'])
def index():
    results = []
    mode = "buggy"
    user_input = ""

    if request.method == 'POST':
        user_input = request.form.get('user_input', '')
        mode = request.form.get('mode', 'buggy')
        cursor = db_connection.cursor()

        if mode == "buggy":
            # Vulnérable : interpolation directe dans la chaîne SQL
            query = f"SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';"
            cursor.execute(query)
        else:
            # Sécurisé : requêtes paramétrées
            query = "SELECT * FROM users WHERE name = ? AND password = ?"
            cursor.execute(query, (user_input, 'secret123'))

        results = cursor.fetchall()

    return render_template('index.html', results=results, user_input=user_input, mode=mode)


@app.route('/fix', methods=['GET', 'POST'])
def fix():
    results = []
    user_input = ""

    if request.method == 'POST':
        user_input = request.form.get('user_input', '')
        cursor = db_connection.cursor()
        query = "SELECT * FROM users WHERE name = ? AND password = ?"
        cursor.execute(query, (user_input, 'secret123'))
        results = cursor.fetchall()

    return render_template('index.html', results=results, user_input=user_input, mode="fixed")


if __name__ == '__main__':
    app.run(debug=True)