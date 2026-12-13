# 🔍 Démonstration d'Injection SQL (SQLi) — Flask & SQLite

Application web pédagogique complète développée en **Python (Flask)** avec une base de données **SQLite en mémoire** (`:memory:`).  
Ce projet a pour objectif d'illustrer par la pratique :
1. **Comment naît une faille d'injection SQL** lorsqu'une entrée utilisateur est interpolée directement dans une chaîne de requête.
2. **Comment un attaquant peut exploiter la priorité des opérateurs logiques (`AND` vs `OR`) et les commentaires SQL (`--`)** pour contourner un filtre d'authentification ou extraire toute une table.
3. **Comment corriger définitivement la vulnérabilité** à l'aide de **requêtes paramétrées** (*Prepared Statements* / paramètres liés `?`).
4. **Quelles bonnes pratiques supplémentaires** (hachage des mots de passe, moindre privilège sur les colonnes, validation des entrées, désactivation du mode debug, en-têtes HTTP de sécurité) sont indispensables dans une application réelle.

> ⚠️ **Avertissement légal et pédagogique :**  
> Ce projet est conçu exclusivement à des fins d'apprentissage, de démonstration en cours ou en laboratoire local. N'utilisez jamais de requêtes SQL construites par concaténation ou interpolation de chaînes (`f"..."`, `+`, `%`) en production, ne stockez jamais de mots de passe en clair et n'exposez jamais une application Flask avec `debug=True` sur un réseau public.

---

## 📑 Sommaire

1. [Architecture et structure du projet](#-architecture-et-structure-du-projet)
2. [Analyse détaillée du fonctionnement du code](#-analyse-détaillée-du-fonctionnement-du-code)
3. [Prérequis et installation pas à pas](#-prérequis-et-installation-pas-à-pas)
4. [Lancement de l'application](#-lancement-de-lapplication)
5. [Guide de démonstration et scénarios de test](#-guide-de-démonstration-et-scénarios-de-test)
6. [FAQ technique complète (toutes les questions sur le code)](#-faq-technique-complète-toutes-les-questions-sur-le-code)
7. [Guide de durcissement et améliorations de sécurité](#-guide-de-durcissement-et-améliorations-de-sécurité)
8. [Workflow Git et déploiement sur GitHub](#-workflow-git-et-déploiement-sur-github)

---

## 📁 Architecture et structure du projet

Le dépôt est volontairement minimaliste pour faciliter la lecture du code lors d'une présentation :

    demo_sql/
    ├── templates/
    │   └── index.html    # Interface utilisateur (HTML5 / CSS3 / moteur de templates Jinja2)
    ├── app.py            # Serveur web Flask, base SQLite en mémoire et logique de requêtage
    └── README.md         # Documentation technique, pédagogique et guide de sécurisation

### Rôle de chaque fichier

* **`app.py`** : point d'entrée unique de l'application. Il initialise la base de données SQLite en mémoire au démarrage, définit les routes HTTP (`/` et `/fix`), exécute les requêtes SQL en mode vulnérable ou sécurisé, et transmet les données au template HTML.
* **`templates/index.html`** : gère l'affichage visuel. Grâce au moteur **Jinja2** intégré à Flask, il adapte dynamiquement le badge de statut (`FAILLE (Buggy)` ou `CORRIGÉ (Fix)`), pré-remplit le champ texte avec la dernière saisie (`{{ user_input }}`), affiche la requête SQL générée (`{{ executed_sql }}`), génère le tableau des résultats (`{{ results }}`) et inverse le lien de navigation en bas de page.

---

## ⚙️ Analyse détaillée du fonctionnement du code

### 1. Imports et instanciation Flask (`app.py`)

    import os
    import sqlite3
    from flask import Flask, render_template, request

    app = Flask(__name__)

* `os` : permet de lire les variables d'environnement du système (notamment `FLASK_DEBUG`) afin d'éviter de coder en dur la configuration de débogage.
* `sqlite3` : module natif de la bibliothèque standard Python permettant d'interagir avec une base SQLite sans installer de serveur de base de données externe.
* `Flask`, `render_template`, `request` : composants principaux de Flask pour créer l'application web, compiler les fichiers du dossier `templates/` et lire les données envoyées via les formulaires HTTP `POST`.

### 2. Initialisation de la base de données (`init_db()`)

    def init_db() -> sqlite3.Connection:
        conn = sqlite3.connect(":memory:", check_same_thread=False)
        conn.row_factory = sqlite3.Row

* **`:memory:`** : indique à SQLite de créer la base intégralement en mémoire vive (RAM) plutôt que dans un fichier `.db` sur le disque. Dès que le processus Python s'arrête, la base est détruite ; à chaque redémarrage, elle repart dans un état propre et prévisible.
* **`check_same_thread=False`** : par défaut, SQLite interdit qu'une connexion créée dans un thread soit réutilisée dans un autre thread. Or, le serveur de développement Flask traite les requêtes HTTP sur plusieurs threads : ce paramètre évite une exception `sqlite3.ProgrammingError`.
* **`conn.row_factory = sqlite3.Row`** : transforme chaque ligne retournée par `fetchall()` en un objet hybride (accessible à la fois par index `row[0]` et par nom de colonne `row["name"]`), ce qui rend le template HTML beaucoup plus lisible et maintenable.
* **`with conn:`** : gestionnaire de contexte SQLite qui exécute automatiquement un `commit()` si toutes les instructions réussissent, ou un `rollback()` en cas d'erreur.

#### Jeu de données initial inséré dans la table `users`

| `id` (INTEGER PK) | `name` (TEXT) | `password` (TEXT) | Rôle dans la démonstration |
| :--- | :--- | :--- | :--- |
| `1` | `Admin` | `secret123` | Compte cible dont le mot de passe correspond à la clause fixe `password = 'secret123'` |
| `2` | `User_A` | `pass456` | Utilisateur standard (mot de passe différent) |
| `3` | `User_B` | `pass789` | Utilisateur standard (mot de passe différent) |
| `4` | `Guest` | `welcome` | Compte invité (mot de passe différent) |

### 3. Exécution des requêtes (`search_users(user_input, mode)`)

Cette fonction centralise l'accès aux données pour éviter toute duplication de code entre les routes :

* **Mode `"buggy"` (vulnérable)** :

      executed_sql = (
          f"SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';"
      )
      cursor.execute(executed_sql)

  La chaîne `user_input` est directement injectée à l'intérieur des apostrophes simples `'...'`. Le moteur SQLite reçoit une seule chaîne SQL complète et ne fait aucune distinction entre les mots-clés écrits par le développeur (`SELECT`, `WHERE`, `AND`) et les caractères tapés par l'utilisateur (`'`, `OR`, `--`).

* **Mode `"fixed"` (sécurisé)** :

      sql = "SELECT * FROM users WHERE name = ? AND password = ?"
      cursor.execute(sql, (user_input, "secret123"))

  La structure de la requête est compilée séparément des valeurs. Les marqueurs `?` (*placeholders*) indiquent au pilote SQLite que les éléments du tuple `(user_input, "secret123")` doivent être strictement traités comme des données littérales (chaînes de caractères), jamais comme des instructions ou opérateurs SQL.

### 4. Contrôleur mutualisé et routes (`handle_search`, `/`, `/fix`)

* **`GET /` et `POST /`** : appellent `handle_search("buggy")`.
* **`GET /fix` et `POST /fix`** : appellent `handle_search("fixed")`.
* Lors d'une visite initiale (`GET`), `results` vaut `[]`, `user_input` vaut `""` et `executed_sql` vaut `""`.
* Lors de la soumission du formulaire (`POST`), `request.form.get("user_input", "")` récupère la saisie (avec une chaîne vide par défaut si le champ est absent), exécute `search_users()` et renvoie la page rendue avec le détail de la requête SQL exécutée.

### 5. Fonctionnement de l'interface (`templates/index.html`)

* **Badge de statut** : applique dynamiquement `.status.buggy` (rouge `#ff7675`) ou `.status.fixed` (vert menthe `#55efc4`) selon la variable `mode`.
* **Encadré SQL (`.sql-box`)** : s'affiche uniquement si `executed_sql` est non vide (`{% if executed_sql %}`), permettant de visualiser en direct l'effet de l'injection sur la requête générée.
* **Tableau de résultats** : boucle sur `results` (`{% for row in results %}`) et affiche `row["id"]`, `row["name"]` et `row["password"]`. Si `results` est vide, affiche `"Aucun résultat trouvé."`.
* **Navigation contextuelle** : affiche un lien vers `/fix` en mode `"buggy"` et un lien de retour vers `/` en mode `"fixed"`.

---

## 🚀 Prérequis et installation pas à pas

### 1. Prérequis système
* **Python 3.10 ou supérieur** (nécessaire pour les annotations de type `tuple[list[sqlite3.Row], str]`).
* **pip** (gestionnaire de paquets Python).
* **Git** (optionnel, uniquement pour pousser le projet sur GitHub).

### 2. Création d'un environnement virtuel (recommandé)

Depuis le dossier `demo_sql/` :

    # Créer l'environnement virtuel
    python -m venv venv

    # Activer l'environnement virtuel sous Windows (PowerShell)
    .\venv\Scripts\Activate.ps1

    # Activer l'environnement virtuel sous Linux / macOS
    source venv/bin/activate

### 3. Installation de Flask

    pip install flask

*(SQLite étant intégré nativement à Python via le module `sqlite3`, aucune dépendance supplémentaire n'est requise.)*

---

## ▶️ Lancement de l'application

1. Place-toi dans le dossier contenant `app.py` :

       cd demo_sql

2. Démarre le serveur web Flask :

       python app.py

   *(Sur certaines distributions Linux ou macOS, utilise `python3 app.py`.)*

3. Ouvre ton navigateur web à l'adresse suivante :

       http://127.0.0.1:5000

4. Tu arrives directement sur la route `/` en mode **FAILLE (Buggy)**.

---

## 🧪 Guide de démonstration et scénarios de test

Suis ces étapes dans l'ordre lors d'une démonstration pour montrer la progression de l'attaque puis l'efficacité du correctif :

### Scénario 1 : Comportement normal attendu
* **Route :** `/` (`Buggy`)
* **Saisie :** `Admin`
* **Requête exécutée :**

      SELECT * FROM users WHERE name = 'Admin' AND password = 'secret123';

* **Résultat :** 1 ligne retournée (`1 | Admin | secret123`).
* **Saisie alternative :** `User_A` -> 0 résultat retourné, car son mot de passe en base est `pass456` et non `secret123`.

---

### Scénario 2 : Injection SQL partielle (piège de la priorité `AND` / `OR`)
* **Route :** `/` (`Buggy`)
* **Saisie :** `' OR '1'='1`
* **Requête exécutée :**

      SELECT * FROM users WHERE name = '' OR '1'='1' AND password = 'secret123';

* **Résultat :** **1 seule ligne retournée (`Admin`)** au lieu de toute la table.
* **Explication détaillée :**  
  En SQL (comme en algèbre booléenne classique), l'opérateur **`AND` est prioritaire sur `OR`**. La requête est donc évaluée comme :

      WHERE (name = '') OR ('1'='1' AND password = 'secret123')

  * `name = ''` est **Faux** pour tous les utilisateurs.
  * `'1'='1'` est toujours **Vrai**, donc la seconde parenthèse dépend uniquement de `password = 'secret123'`, qui n'est **Vrai** que pour `Admin`.

---

### Scénario 3 : Extraction complète de la table (neutralisation par commentaire SQL)
* **Route :** `/` (`Buggy`)
* **Saisie :** `' OR '1'='1' --`
* **Requête exécutée :**

      SELECT * FROM users WHERE name = '' OR '1'='1' --' AND password = 'secret123';

* **Résultat :** **Les 4 utilisateurs (`Admin`, `User_A`, `User_B`, `Guest`) et leurs mots de passe s'affichent.**
* **Explication détaillée :**  
  En SQLite, la séquence `--` indique le début d'un commentaire jusqu'à la fin de la ligne. Tout ce qui suit (`' AND password = 'secret123';`) est ignoré par le moteur SQL. La clause `WHERE` se réduit à `name = '' OR '1'='1'`, qui est **toujours vraie** pour chaque ligne de la table `users`.

---

### Scénario 4 : Autres charges utiles (*payloads*) testables en mode `Buggy`
* **Cibler un utilisateur précis sans connaître son mot de passe :**
  * Saisie : `User_B' --`
  * Requête générée : `SELECT * FROM users WHERE name = 'User_B' --' AND password = 'secret123';`
  * Résultat : affiche uniquement `User_B` (`pass789`).
* **Provoquer une erreur de syntaxe SQL (test de détection de faille) :**
  * Saisie : `'`
  * Requête générée : `SELECT * FROM users WHERE name = ''' AND password = 'secret123';`
  * Résultat : lève une `sqlite3.OperationalError: unrecognized token` (visible dans le débogueur Werkzeug si `FLASK_DEBUG=1`), ce qui confirme immédiatement à un attaquant que l'entrée n'est pas échappée.

---

### Scénario 5 : Validation du correctif sur `/fix`
* **Action :** cliquer sur **Passer au mode "Fix"** en bas de la carte (redirige vers `http://127.0.0.1:5000/fix`).
* **Saisie :** `' OR '1'='1' --`
* **Requête exécutée :**

      SELECT * FROM users WHERE name = ? AND password = ?  |  params = ("' OR '1'='1' --", 'secret123')

* **Résultat :** `"Aucun résultat trouvé."`
* **Explication détaillée :** SQLite cherche littéralement un utilisateur dont le nom exact est la chaîne de 14 caractères `' OR '1'='1' --`. Aucun caractère spécial (`'`, `=`, `--`) n'est interprété comme du langage SQL.

---

## ❓ FAQ technique complète (toutes les questions sur le code)

### 1. Quelle est la différence exacte entre une requête interpolée (`f"..."`) et une requête paramétrée (`?`) ?
Dans une requête interpolée, Python assemble une chaîne de texte **avant** de l'envoyer à SQLite : la base de données reçoit du code SQL déjà modifié et ne peut pas savoir quelle partie provient du développeur ou de l'utilisateur.  
Dans une requête paramétrée, l'arbre syntaxique SQL (`SELECT ... WHERE name = ? AND password = ?`) est analysé et figé **avant** l'injection des valeurs : les paramètres ne peuvent jamais modifier la structure de la requête ni ajouter de nouvelles clauses (`OR`, `UNION`, `--`).

### 2. Pourquoi utiliser `?` en SQLite alors qu'on voit souvent `%s` ou `:nom` ailleurs ?
Chaque pilote de base de données en Python (norme PEP 249 / DB-API 2.0) utilise son propre style de *placeholder* :
* **SQLite (`sqlite3`)** : utilise `?` (style *qmark*) ou `:cle` (style *named* avec un dictionnaire).
* **PostgreSQL (`psycopg`) et MySQL (`mysql-connector` / `PyMySQL`)** : utilisent `%s` (style *format*).

### 3. Pourquoi `cursor.execute(sql, (user_input,))` a-t-il besoin d'une virgule quand il n'y a qu'un seul paramètre ?
En Python, `("Admin")` entre parenthèses reste une simple chaîne de caractères (`str`), alors que `("Admin",)` avec une virgule finale est un **tuple** à un élément. La méthode `cursor.execute()` attend une séquence (tuple ou liste) comme second argument : sans la virgule, SQLite itérerait caractère par caractère sur la chaîne (`'A'`, `'d'`, `'m'`, `'i'`, `'n'`) et lèverait une `sqlite3.ProgrammingError: Incorrect number of bindings supplied`.

### 4. Pourquoi l'injection empilée (`'; DROP TABLE users; --`) ne supprime-t-elle pas la table ici ?
Par mesure de sécurité intégrée, la méthode `cursor.execute()` du module `sqlite3` de Python **refuse d'exécuter plus d'une instruction SQL par appel** (elle lève `sqlite3.Warning: You can only execute one statement at a time`). Seule `cursor.executescript()` permet d'enchaîner plusieurs requêtes séparées par `;`. En revanche, des injections par `OR`, `AND`, `LIKE` ou `UNION SELECT` fonctionnent parfaitement dans un seul `execute()`.

### 5. Pourquoi la base de données est-elle en mémoire (`:memory:`) plutôt que dans un fichier `.db` ?
1. **Isolation et reproductibilité :** à chaque redémarrage du serveur, la table `users` repart exactement avec les 4 mêmes lignes.
2. **Propreté du dépôt :** aucun fichier binaire `database.db` ne vient polluer le dossier ou les commits Git.
3. **Rapidité :** toutes les opérations s'effectuent en RAM.

### 6. À quoi sert `check_same_thread=False` dans `sqlite3.connect()` ?
Par sécurité, `sqlite3` associe chaque objet `Connection` au thread Python qui l'a créé (`init_db()` est exécuté au démarrage dans le thread principal). Lorsque Flask reçoit une requête HTTP sur un thread secondaire, tenter d'utiliser `db_connection` déclenche une erreur sans `check_same_thread=False`. Dans une application en production avec forte concurrence, on préfère ouvrir une connexion par requête (via le contexte `flask.g`) plutôt que partager une connexion globale entre threads.

### 7. Pourquoi `cursor.fetchall()` retourne-t-il une liste de `sqlite3.Row` ?
Par défaut, `fetchall()` retourne une liste de tuples (`[(1, 'Admin', 'secret123')]`). En définissant `conn.row_factory = sqlite3.Row`, chaque ligne se comporte comme un dictionnaire en lecture seule : on peut écrire `row["name"]` dans `index.html`, ce qui évite les erreurs si l'ordre des colonnes change dans le `SELECT`.

### 8. Quelle est la différence entre `render_template()` et `render_template_string()` ?
* `render_template("index.html", ...)` charge un fichier HTML externe depuis le dossier `templates/` (architecture propre séparant la présentation de la logique).
* `render_template_string(HTML_STRING, ...)` compile directement une chaîne Python en mémoire (utile uniquement si l'on veut tout regrouper dans un seul fichier `.py`).

### 9. Pourquoi le formulaire utilise-t-il `method="POST"` plutôt que `method="GET"` ?
Avec `GET`, les paramètres saisis apparaissent en clair dans la barre d'adresse de l'URL (`/?user_input=...`), dans l'historique du navigateur et dans les journaux d'accès des serveurs proxy. `POST` transmet les données dans le corps de la requête HTTP, ce qui est la convention standard pour les formulaires d'authentification ou de soumission de données.

### 10. Jinja2 protège-t-il automatiquement contre les failles XSS dans `index.html` ?
Oui : par défaut, Jinja2 échappe automatiquement toutes les variables affichées via `{{ ... }}` (comme `{{ user_input }}` ou `{{ row["name"] }}`). Si un utilisateur saisit `<script>alert(1)</script>`, Jinja2 le convertit en entités HTML (`&lt;script&gt;...`) au lieu de l'exécuter dans le navigateur.

---

## 🛡️ Guide de durcissement et améliorations de sécurité

Le code actuel contient volontairement des simplifications pédagogiques. Pour transformer ce prototype en une application respectant les standards de sécurité (OWASP Top 10), voici **toutes les commandes et blocs de code à ajouter** :

### 1. Désactiver le mode debug hors développement local

Le débogueur interactif Werkzeug (`debug=True`) permet d'exécuter du code Python arbitraire depuis le navigateur en cas d'exception.  
Lance toujours l'application avec `FLASK_DEBUG=0` hors environnement de test local :

    # Linux / macOS / Git Bash
    FLASK_DEBUG=0 python app.py

    # Windows PowerShell
    $env:FLASK_DEBUG="0"; python app.py

    # Windows CMD
    set FLASK_DEBUG=0 && python app.py

### 2. Hacher les mots de passe (ne jamais stocker ni comparer en clair)

Utilise `werkzeug.security` (déjà installé automatiquement avec Flask) pour générer des empreintes salées et vérifier le mot de passe côté Python après avoir récupéré l'utilisateur via une requête paramétrée :

    from werkzeug.security import generate_password_hash, check_password_hash

    # 1. À l'insertion en base (init_db) :
    users_data = [
        (1, "Admin", generate_password_hash("secret123")),
        (2, "User_A", generate_password_hash("pass456")),
        (3, "User_B", generate_password_hash("pass789")),
        (4, "Guest", generate_password_hash("welcome")),
    ]

    # 2. Lors de la vérification de connexion :
    cursor.execute("SELECT id, name, password FROM users WHERE name = ?", (user_input,))
    user = cursor.fetchone()

    if user and check_password_hash(user["password"], submitted_password):
        # Authentification réussie
        ...

### 3. Appliquer le principe du moindre privilège sur les colonnes (`SELECT`)

Évite `SELECT *` et ne renvoie jamais la colonne `password` (même hachée) vers le template HTML :

    sql = "SELECT id, name FROM users WHERE name = ?"
    cursor.execute(sql, (user_input,))
    results = cursor.fetchall()

### 4. Valider et borner les entrées utilisateur

Rejette les entrées vides, trop longues ou contenant des caractères inattendus avant même d'interroger la base de données :

    import re

    user_input = request.form.get("user_input", "").strip()

    if not user_input or len(user_input) > 50:
        return "Nom d'utilisateur invalide (1 à 50 caractères attendus).", 400

    if not re.fullmatch(r"[A-Za-z0-9_-]+", user_input):
        return "Caractères non autorisés dans le nom d'utilisateur.", 400

### 5. Gérer une connexion SQLite par requête (`flask.g`)

Plutôt qu'une connexion globale partagée avec `check_same_thread=False`, ouvre et ferme proprement la connexion par requête HTTP :

    from flask import g

    def get_db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = sqlite3.connect("app.db")
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(exception=None):
        db = g.pop("db", None)
        if db is not None:
            db.close()

### 6. Ajouter des en-têtes HTTP de sécurité (`@app.after_request`)

Protège l'application contre le *clickjacking*, le *MIME-sniffing* et restreint le chargement de scripts :

    @app.after_request
    def apply_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; style-src 'self' 'unsafe-inline';"
        )
        return response

### 7. Définir une `SECRET_KEY` et activer la protection CSRF

Si tu ajoutes des sessions utilisateur ou des formulaires authentifiés, configure une clé secrète forte et installe `Flask-WTF` :

    pip install flask-wtf

    import os
    from flask_wtf.csrf import CSRFProtect

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY") or os.urandom(32)
    csrf = CSRFProtect(app)

---

## 🐙 Workflow Git et déploiement sur GitHub

### 1. Créer un fichier `.gitignore` (bonne pratique avant le premier commit)

Évite d'envoyer ton environnement virtuel `venv/` ou les caches Python `__pycache__/` sur GitHub :

    # Créer le fichier .gitignore depuis le terminal
    echo -e "venv/\n__pycache__/\n*.pyc\n*.db" > .gitignore

### 2. Initialiser le dépôt local et pousser sur GitHub

1. Crée un dépôt vide sur [github.com/new](https://github.com/new) (sans cocher *Add a README*).
2. Exécute ces commandes dans le dossier `demo_sql/` :

       git init
       git branch -M main
       git add .
       git commit -m "Initialisation : démo injection SQL (Flask/SQLite) et documentation complète"
       git remote add origin https://github.com/TON_UTILISATEUR/NOM_DU_REPO.git
       git push -u origin main

### 3. Mettre à jour le dépôt après une modification

    git status
    git add .
    git commit -m "Mise à jour du code ou du README"
    git push