# 🔍 Démonstration d'Injection SQL (Flask + SQLite)

Application web pédagogique développée avec **Python**, **Flask** et **SQLite en mémoire** (`:memory:`) pour illustrer le fonctionnement d'une **injection SQL** sur une recherche d'utilisateur et la manière de la corriger avec des **requêtes paramétrées** et de bonnes pratiques de sécurité.

> ⚠️ **Usage pédagogique uniquement :** Ne jamais utiliser de requêtes construites par concaténation ou interpolation de chaînes en production, ne jamais exposer le mode `debug=True` en production, et ne jamais stocker des mots de passe en clair.

---

## ⚙️ Ce que fait le code

* **Initialisation en mémoire (`init_db()`) :** crée une base SQLite temporaire en mémoire (`sqlite3.connect(':memory:', check_same_thread=False)`) et une table `users` (`id`, `name`, `password`) contenant 4 utilisateurs (`Admin`, `User_A`, `User_B`, `Guest`). Toutes les données sont effacées et recréées à chaque redémarrage de l'application.
* **Route `/` (`mode="buggy"`) :** traite les requêtes `GET` et `POST`. En `POST`, récupère `user_input` et `mode` (`buggy` par défaut) et exécute une requête SQL construite par f-string :
  `SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';`
* **Route `/fix` (`mode="fixed"`) :** traite les requêtes `GET` et `POST` en forçant `mode="fixed"` et en utilisant des paramètres liés (`?`) :
  `SELECT * FROM users WHERE name = ? AND password = ?` avec le tuple `(user_input, 'secret123')`.
* **Interface HTML (`templates/index.html`) :** affiche le badge de statut (`FAILLE (Buggy)` ou `CORRIGÉ (Fix)`), un formulaire de recherche, un tableau (`ID`, `Nom`, `Mot de passe`) lorsque des lignes correspondent, un message si aucun résultat n'est trouvé, et un lien vers `/fix`.

---

## 📁 Structure du projet

    demo_sql/
    ├── templates/
    │   └── index.html
    ├── app.py
    └── README.md

---

## 🚀 Installation, lancement et commandes utiles

### Installer Flask

    pip install flask

### Lancer le serveur Flask

Depuis le dossier `demo_sql/` :

    python app.py

*(Ou `python3 app.py` selon l'environnement.)*

### Accéder à l'application

Ouvre ton navigateur sur :

    http://127.0.0.1:5000

### Commandes Git pour envoyer le projet sur GitHub

    git init
    git branch -M main
    git add .
    git commit -m "Ajout de la démo d'injection SQL avec Flask et README"
    git remote add origin https://github.com/TON_UTILISATEUR/NOM_DU_REPO.git
    git push -u origin main

---

## 🧪 Scénarios d'utilisation et réponses aux questions fréquentes

### Pourquoi `' OR '1'='1` ne retourne que `Admin` au lieu de tous les utilisateurs ?

La requête générée en mode `buggy` est :

    SELECT * FROM users WHERE name = '' OR '1'='1' AND password = 'secret123';

En SQL, l'opérateur **`AND` a une priorité supérieure à `OR`**. SQLite évalue donc d'abord `'1'='1' AND password = 'secret123'`. Comme `'1'='1'` est toujours vrai, ce bloc vaut vrai uniquement pour les lignes où `password = 'secret123'` (soit **Admin**). Ensuite, `name = ''` est faux pour toutes les lignes, donc **seul Admin** est retourné.

### Comment faire ressortir tous les utilisateurs en mode `buggy` ?

Saisis :

    ' OR '1'='1' --

La requête devient :

    SELECT * FROM users WHERE name = '' OR '1'='1' --' AND password = 'secret123';

En SQL, `--` (suivi d'un espace) démarre un commentaire qui ignore tout le reste de la ligne, y compris `AND password = 'secret123';`. La condition devient vraie pour toutes les lignes de la table `users`.

### Pourquoi la saisie `' OR '1'='1' --` ne fonctionne plus sur `/fix` ?

Sur `/fix`, les valeurs sont passées séparément de la structure SQL via `cursor.execute("SELECT * FROM users WHERE name = ? AND password = ?", (user_input, 'secret123'))`. Le pilote SQLite traite `' OR '1'='1' --` comme une simple valeur textuelle à comparer à `name`, et non comme des opérateurs SQL ou un commentaire.

### Pourquoi la base de données est-elle en mémoire (`:memory:`) ?

Pour éviter de créer un fichier `.db` sur le disque et repartir d'un état propre à chaque lancement. En contrepartie, les données sont volatiles et `check_same_thread=False` est nécessaire car Flask peut traiter des requêtes sur différents threads.

### Quels sont les autres défauts de sécurité de ce code de démonstration ?

* **Interpolation SQL en mode `buggy` :** expose à l'injection SQL.
* **Mots de passe en clair :** les mots de passe (`secret123`, `pass456`, etc.) ne sont pas hachés (`werkzeug.security` ou `bcrypt`/`argon2`) et `secret123` est codé en dur dans la requête.
* **Sélection de `SELECT *` :** renvoie toutes les colonnes (y compris `password`) au lieu de ne sélectionner que les colonnes nécessaires (`id, name`).
* **`app.run(debug=True)` :** active le débogueur interactif Werkzeug, dangereux s'il est exposé ou laissé activé hors développement local.
* **Absence de clé secrète / protection CSRF / en-têtes HTTP de sécurité :** à prévoir sur une vraie application web.
* **Petits bugs d'interface dans `templates/index.html` :** la classe CSS `.status` est définie mais non appliquée sur le `<span>`, et le lien en bas renvoie toujours vers `/fix` même lorsqu'on est déjà sur `/fix`.

---

## 🛡️ Code et instructions à ajouter pour rendre l'application plus sécurisée

Voici les ajouts et modifications clés à intégrer dans `app.py` (et un exemple de hachage de mot de passe) pour durcir l'application :

### 1. Hacher les mots de passe avec `werkzeug.security`

    from werkzeug.security import generate_password_hash, check_password_hash

    # Lors de l'insertion en base :
    hashed_pw = generate_password_hash("secret123")

    # Lors de la vérification d'un mot de passe :
    is_valid = check_password_hash(stored_hash, candidate_password)

### 2. Utiliser uniquement des requêtes paramétrées et limiter les colonnes sélectionnées

    query = "SELECT id, name FROM users WHERE name = ?"
    cursor.execute(query, (user_input,))
    results = cursor.fetchall()

### 3. Valider et nettoyer l'entrée utilisateur (`user_input`)

    user_input = (request.form.get("user_input") or "").strip()
    if len(user_input) > 100:
        return "Entrée trop longue", 400

### 4. Désactiver le mode debug et contrôler l'hôte / le port via variables d'environnement

    import os

    if __name__ == "__main__":
        debug_mode = os.environ.get("FLASK_DEBUG", "0") == "1"
        host = os.environ.get("FLASK_HOST", "127.0.0.1")
        port = int(os.environ.get("FLASK_PORT", "5000"))
        app.run(host=host, port=port, debug=debug_mode)

### 5. Ajouter des en-têtes HTTP de sécurité via `@app.after_request`

    @app.after_request
    def add_security_headers(response):
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Content-Security-Policy"] = "default-src 'self' 'unsafe-inline'"
        return response

### 6. Configurer une `SECRET_KEY` forte (si sessions ou formulaires protégés CSRF)

    app.config["SECRET_KEY"] = os.environ.get("SECRET_KEY", os.urandom(32))