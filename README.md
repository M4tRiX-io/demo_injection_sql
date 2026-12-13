# 🔍 Démonstration d'Injection SQL (Flask + SQLite)

Application web pédagogique en **Python (Flask)** avec une base **SQLite en mémoire** (`:memory:`) pour montrer concrètement comment fonctionne une **injection SQL** sur une recherche d'utilisateur et comment la corriger avec des **requêtes paramétrées**.

> ⚠️ **Usage pédagogique uniquement :** Ne jamais utiliser de requêtes construites par interpolation/concaténation de chaînes en production, ni stocker des mots de passe en clair.

---

## ⚙️ Ce que fait le code

* **Initialisation de la base (`init_db()`) :** crée une table `users` (`id`, `name`, `password`) en mémoire au lancement de l'application et insère 4 comptes de test (`Admin`, `User_A`, `User_B`, `Guest`). La base est réinitialisée à chaque redémarrage du serveur.
* **Route `/` (`mode="buggy"`) :** exécute une requête SQL vulnérable en injectant directement `user_input` dans une f-string :
  `SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';`
* **Route `/fix` (`mode="fixed"`) :** exécute la même recherche de manière sécurisée en passant les valeurs via des paramètres liés (`?`) :
  `SELECT * FROM users WHERE name = ? AND password = ?`
* **Interface web (`templates/index.html`) :** affiche le mode actif (`FAILLE (Buggy)` ou `CORRIGÉ (Fix)`), un formulaire de recherche par nom d'utilisateur, un tableau des résultats et un lien pour basculer entre les deux routes.

---

## 📁 Structure du projet

    demo_sql/
    ├── templates/
    │   └── index.html
    ├── app.py
    └── README.md

---

## 🚀 Installation et lancement

### 1. Installer les dépendances

Depuis un terminal, installe Flask :

    pip install flask

### 2. Lancer le serveur

Place-toi dans le dossier `demo_sql/` puis exécute :

    python app.py

*(Sur certains systèmes Linux/macOS où `python` pointe vers Python 2, utilise `python3 app.py`.)*

### 3. Ouvrir l'application

Ouvre ton navigateur sur l'adresse affichée dans le terminal :

    http://127.0.0.1:5000

---

## 🧪 Comment l'utiliser et tester la faille

1. **Recherche normale :** sur `/`, saisis `Admin` et clique sur **Rechercher**. Seule la ligne de `Admin` s'affiche.
2. **Test avec `' OR '1'='1` :** la requête devient :
   `SELECT * FROM users WHERE name = '' OR '1'='1' AND password = 'secret123';`
   Comme `AND` est prioritaire sur `OR` en SQL, seul `Admin` (qui a `password = 'secret123'`) est retourné.
3. **Extraction de tous les utilisateurs (`' OR '1'='1' --`) :** le `--` commente la fin de la requête (`AND password = 'secret123';`). La condition devient vraie pour toutes les lignes et **tous les utilisateurs** de la table s'affichent.
4. **Vérification du correctif :** clique sur **Passer au mode "Fix"** (route `/fix`) et rejoue `' OR '1'='1' --`. Aucun résultat n'est retourné car la chaîne est traitée comme un simple nom d'utilisateur littéral et non comme du code SQL.