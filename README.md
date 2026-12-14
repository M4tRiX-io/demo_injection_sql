# Démonstration d’injection SQL — Flask et SQLite

Projet pédagogique qui montre **comment naît une faille d’injection SQL**, **ce qu’elle permet de faire** et **comment la corriger** avec des requêtes préparées.

Le dépôt contient une application web volontairement vulnérable, sa version corrigée, un site de présentation interactif et un diaporama.

> ⚠️ **Avertissement légal et pédagogique**
> Ce projet est destiné uniquement à l’apprentissage et à la démonstration en local, avec des données fictives. Tester ces techniques sur un système sans **autorisation écrite** de son propriétaire est illégal (en France, articles 323-1 et suivants du Code pénal). Ne déployez jamais cette application sur un réseau public.

---

## Sommaire

1. [Démarrage rapide](#démarrage-rapide)
2. [Structure du projet](#structure-du-projet)
3. [Comprendre l’injection SQL](#comprendre-linjection-sql)
4. [Analyse détaillée du code](#analyse-détaillée-du-code)
5. [Installation pas à pas](#installation-pas-à-pas)
6. [Guide de démonstration](#guide-de-démonstration)
7. [Les requêtes préparées](#les-requêtes-préparées)
8. [Supports de présentation](#supports-de-présentation)
9. [FAQ technique](#faq-technique)
10. [Durcir l’application](#durcir-lapplication)
11. [Dépannage](#dépannage)
12. [Workflow Git](#workflow-git)
13. [Pour aller plus loin](#pour-aller-plus-loin)

---

## Démarrage rapide

```bash
git clone https://github.com/matrixrobbe-creator/demo_injection_sql.git
cd demo_injection_sql
python -m venv venv
source venv/bin/activate        # Windows PowerShell : .\venv\Scripts\Activate.ps1
pip install flask
python app.py
```

| Adresse | Mode | Comportement |
| :--- | :--- | :--- |
| <http://127.0.0.1:5000/> | Faille (Buggy) | La saisie est collée dans la requête SQL |
| <http://127.0.0.1:5000/fix> | Corrigé (Fix) | La saisie est transmise comme paramètre |

Essayez `' OR '1'='1' --` sur les deux pages et comparez.

---

## Structure du projet

```text
demo_injection_sql/
├── app.py                 # Serveur Flask, base SQLite en mémoire, requêtes
├── templates/
│   └── index.html         # Interface (HTML, CSS, Jinja2)
├── Une apostrophe suffit _ les failles SQL.html       # Site de présentation
├── Injection-SQL-voir-la-faille-comprendre-le-correctif.pptx  # Diaporama
└── README.md              # Cette documentation
```

| Fichier | Rôle |
| :--- | :--- |
| `app.py` | Crée la base au démarrage, définit les routes `/` et `/fix`, exécute la requête vulnérable ou sécurisée, transmet les résultats au template. |
| `templates/index.html` | Affiche le mode courant, le formulaire, la requête exécutée, les résultats et le lien vers l’autre mode. |
| Site de présentation (`.html`) | Présentation autonome avec démonstrations **simulées** dans le navigateur. Ne nécessite ni Python ni Flask. |
| Diaporama (`.pptx`) | Support de 8 diapositives pour une démonstration d’environ 10 minutes. |

---

## Comprendre l’injection SQL

### Le principe

Une base de données reçoit des instructions écrites en SQL. Une application construit souvent ces instructions à partir de ce que l’utilisateur saisit. Si elle **mélange le code et la donnée dans une même chaîne de texte**, la base ne peut plus savoir qui a écrit quoi. La saisie peut alors modifier la logique de la requête.

```text
Ce que le développeur imagine :   name = 'Admin'
Ce que l’attaquant envoie :       name = '' OR '1'='1' --'
                                          └── du SQL, plus une donnée
```

### Les trois éléments de l’attaque de cette démo

| Élément | Effet |
| :--- | :--- |
| `'` | Ferme la chaîne de texte ouverte par le développeur. La suite est lue comme du SQL. |
| `OR '1'='1'` | Ajoute une condition toujours vraie. |
| `--` | Ouvre un commentaire : la fin de la ligne est ignorée. |

### La priorité de `AND` sur `OR`

SQL évalue `AND` avant `OR`, comme une multiplication avant une addition.

```sql
WHERE name = '' OR '1'='1' AND password = 'secret123'
-- est lu comme :
WHERE (name = '') OR ('1'='1' AND password = 'secret123')
```

C’est pourquoi une injection sans commentaire ne retourne ici que le compte `Admin`.

### Les grandes familles d’injection SQL

| Famille | Idée générale | Présente dans la démo |
| :--- | :--- | :--- |
| Contournement de condition | Modifier le `WHERE` pour passer un contrôle | Oui |
| `UNION` | Ajouter les résultats d’une autre requête | Expliquée et simulée dans le site |
| Par les erreurs | Exploiter des messages d’erreur trop détaillés | Test de l’apostrophe seule |
| À l’aveugle (booléenne ou temporelle) | Déduire des informations du comportement ou du temps de réponse | Expliquée dans le site |
| Second ordre | Une donnée enregistrée est réutilisée plus tard sans protection | Non |

### Les conséquences possibles

Elles dépendent du code et des droits du compte qui accède à la base : connexion à la place d’un autre utilisateur, fuite de données personnelles (avec des obligations au titre du RGPD), modification ou suppression de données, perte de confiance.

### Classement OWASP

L’injection SQL appartient à la catégorie **A05:2025 – Injection** du [Top 10 OWASP 2025](https://owasp.org/Top10/2025/A05_2025-Injection/). Le 5ᵉ rang concerne toute la catégorie (qui inclut aussi d’autres injections, comme le XSS), et non le SQL seul. Elle était 3ᵉ dans l’édition 2021.

---

## Analyse détaillée du code

### 1. Imports et application

```python
import os
import sqlite3
from flask import Flask, render_template, request

app = Flask(__name__)
```

* `os` lit la variable d’environnement `FLASK_DEBUG`.
* `sqlite3` fait partie de la bibliothèque standard : aucun serveur de base de données à installer.
* `render_template` génère la page à partir du dossier `templates/` ; `request` donne accès aux données du formulaire.

### 2. La base de données : `init_db()`

```python
conn = sqlite3.connect(":memory:", check_same_thread=False)
conn.row_factory = sqlite3.Row
```

* `:memory:` : la base vit en mémoire vive et repart de zéro à chaque démarrage.
* `check_same_thread=False` : autorise l’usage de la connexion par les différents threads du serveur.
* `sqlite3.Row` : permet d’écrire `row["name"]` au lieu de `row[1]`.
* `with conn:` : valide (`commit`) si tout réussit, annule (`rollback`) en cas d’erreur. Il ne ferme pas la connexion.

Table `users` créée au démarrage :

| `id` | `name` | `password` | Intérêt pour la démo |
| :--- | :--- | :--- | :--- |
| 1 | `Admin` | `secret123` | Seul compte dont le mot de passe correspond à la valeur fixée dans le code |
| 2 | `User_A` | `pass456` | Utilisateur standard |
| 3 | `User_B` | `pass789` | Utilisateur standard |
| 4 | `Guest` | `welcome` | Compte invité |

### 3. Le cœur du sujet : `search_users(user_input, mode)`

La fonction retourne deux choses : les lignes trouvées et le texte de la requête à afficher.

**Mode vulnérable (`"buggy"`)**

```python
executed_sql = (
    f"SELECT * FROM users WHERE name = '{user_input}' AND password = 'secret123';"
)
cursor.execute(executed_sql)
```

La f-string assemble le texte **avant** de l’envoyer à SQLite. La saisie fait alors partie du code.

**Mode corrigé (toute autre valeur, ici `"fixed"`)**

```python
sql = "SELECT * FROM users WHERE name = ? AND password = ?"
cursor.execute(sql, (user_input, "secret123"))
```

Les `?` sont des emplacements. La structure est fixée par le code et les valeurs sont transmises à part.

> Le mot de passe `secret123` est écrit dans le code : le formulaire ne demande que le nom. C’est une simplification pour isoler la faille, et non un système d’authentification.

### 4. Les routes

| Route | Méthodes | Appel |
| :--- | :--- | :--- |
| `/` | `GET`, `POST` | `handle_search("buggy")` |
| `/fix` | `GET`, `POST` | `handle_search("fixed")` |

Lors d’un `GET`, le formulaire est vide et aucune requête n’est exécutée. Lors d’un `POST`, `request.form.get("user_input", "")` lit la saisie, puis la recherche est lancée. `handle_search` évite de dupliquer ce code entre les deux routes.

### 5. L’interface : `templates/index.html`

| Élément | Fonctionnement |
| :--- | :--- |
| Badge de mode | Classe `.buggy` (rouge) ou `.fixed` (vert) selon `mode` |
| Champ de saisie | Pré-rempli avec `{{ user_input }}` |
| Encadré SQL | Affiché si `executed_sql` n’est pas vide : c’est le point d’observation de la démo |
| Tableau | Boucle `{% for row in results %}` sur `id`, `name`, `password` |
| Message vide | « Aucun résultat trouvé. » quand la liste est vide, y compris à la première visite |
| Lien du bas | Bascule entre `/` et `/fix` |

---

## Installation pas à pas

### Prérequis

* **Python 3.9 ou supérieur**
* **pip**
* **Git** (pour cloner le dépôt)

### Environnement virtuel

```bash
python -m venv venv
```

| Système | Activation |
| :--- | :--- |
| Linux / macOS | `source venv/bin/activate` |
| Windows PowerShell | `.\venv\Scripts\Activate.ps1` |
| Windows CMD | `venv\Scripts\activate.bat` |

### Dépendance et lancement

```bash
pip install flask
python app.py          # ou python3 app.py
```

Ouvrez <http://127.0.0.1:5000>. Arrêtez le serveur avec `Ctrl + C`.

Le mode debug est **activé par défaut** (`FLASK_DEBUG` vaut `"1"` s’il n’est pas défini). Pour le désactiver :

```bash
FLASK_DEBUG=0 python app.py                    # Linux, macOS, Git Bash
```

```powershell
$env:FLASK_DEBUG="0"; python app.py            # PowerShell
```

---

## Guide de démonstration

### Scénario 1 — Comportement normal

Sur `/`, saisissez `Admin` :

```sql
SELECT * FROM users WHERE name = 'Admin' AND password = 'secret123';
```

**Résultat :** 1 ligne (`Admin`). Avec `User_A`, aucun résultat, car son mot de passe n’est pas `secret123`. La comparaison est sensible à la casse : `admin` ne trouve rien.

### Scénario 2 — Injection partielle

Saisie : `' OR '1'='1`

```sql
SELECT * FROM users WHERE name = '' OR '1'='1' AND password = 'secret123';
```

**Résultat :** `Admin` seulement, à cause de la priorité de `AND`. À dire au public : « La requête a déjà été modifiée, mais pas encore assez. »

### Scénario 3 — Extraction de toute la table

Saisie : `' OR '1'='1' --`

```sql
SELECT * FROM users WHERE name = '' OR '1'='1' --' AND password = 'secret123';
```

**Résultat :** les 4 comptes et leurs mots de passe. La clause utile se réduit à `name = '' OR '1'='1'`, vraie pour chaque ligne.

### Scénario 4 — Cibler un compte

Saisie : `User_B' --`

```sql
SELECT * FROM users WHERE name = 'User_B' --' AND password = 'secret123';
```

**Résultat :** `User_B`, sans connaître son mot de passe.

### Scénario 5 — L’apostrophe seule

Saisie : `'`

```text
sqlite3.OperationalError: near "secret123": syntax error
```

L’erreur révèle que la saisie est interprétée comme du SQL. Le texte exact peut varier selon la version de SQLite.

> Avec le debug actif, Flask affiche la page d’erreur détaillée. Faites ce test uniquement en local.

### Scénario 6 — Le correctif

Sur `/fix`, saisissez `' OR '1'='1' --` :

```text
SELECT * FROM users WHERE name = ? AND password = ?  |  params = ("' OR '1'='1' --", 'secret123')
```

**Résultat :** aucun. SQLite cherche un utilisateur dont le nom est exactement cette chaîne de 15 caractères.

### Tableau récapitulatif

| Saisie | `/` | `/fix` |
| :--- | :--- | :--- |
| `Admin` | Admin | Admin |
| `User_A` | aucun | aucun |
| `' OR '1'='1` | Admin | aucun |
| `' OR '1'='1' --` | 4 comptes | aucun |
| `User_B' --` | User_B | aucun |
| `'` | erreur SQL | aucun |

### Déroulé conseillé (10 minutes)

| Durée | Étape |
| :--- | :--- |
| 2 min | Présenter le prototype et la ligne fautive |
| 5 min | Scénarios 1, 2, 3, puis 6 |
| 3 min | Expliquer la mécanique, les protections, répondre aux questions |

---

## Les requêtes préparées

Une requête préparée se déroule en trois temps :

1. **Préparer :** la base analyse la forme de la requête, avec des emplacements vides.
2. **Lier :** les valeurs sont attachées aux emplacements.
3. **Exécuter :** la base applique la requête déjà comprise. Une valeur ne peut plus en changer la structure.

### Dans différents langages

```python
# Python (sqlite3)
cursor.execute("SELECT * FROM users WHERE name = ?", (name,))
```

```php
// PHP (PDO)
$st = $pdo->prepare('SELECT * FROM users WHERE name = ?');
$st->execute([$name]);
```

```java
// Java (JDBC)
PreparedStatement ps = con.prepareStatement("SELECT * FROM users WHERE name = ?");
ps.setString(1, name);
ResultSet rs = ps.executeQuery();
```

```javascript
// Node.js (mysql2)
const [rows] = await db.execute('SELECT * FROM users WHERE name = ?', [name]);
```

### Les pièges

* **Concaténer avant de préparer** ne protège rien.
* **Écrire `'?'`** entre apostrophes crée un texte, pas un emplacement.
* **Les noms de tables, de colonnes et les mots-clés** (`ASC`, `DESC`) ne se paramètrent pas : utilisez une liste autorisée.
* **Avec `LIKE`**, `%` et `_` restent des jokers : échappez-les si nécessaire.
* **Les requêtes SQL brutes d’un ORM** doivent aussi être paramétrées.

```python
COLONNES = {"nom": "name", "identifiant": "id"}
colonne = COLONNES.get(choix, "id")          # jamais la saisie directement
cursor.execute(f"SELECT id, name FROM users ORDER BY {colonne}")
```

Ici la f-string est acceptable : la valeur insérée vient uniquement du dictionnaire défini par le développeur.

---

## Supports de présentation

### Site interactif

Ouvrez le fichier [`Une apostrophe suffit _ les failles SQL.html`](<Une apostrophe suffit _ les failles SQL.html>) après l’avoir téléchargé : un double-clic suffit. GitHub affiche seulement son code source. Une connexion Internet permet de charger les polices.

| Page | Contenu |
| :--- | :--- |
| Accueil, Danger | Introduction et enjeux |
| OWASP, Cas réel | Classement A05:2025 et cas TalkTalk (2015) |
| Types | Familles d’injection |
| Attaque admin | 4 étapes, test compte par compte, journal simulé |
| Vol de données | Produits cachés et vol d’e-mails sur une boutique fictive, protection activable |
| Cause, Requêtes préparées, Langages, Pièges | Explications et correctifs |
| Défense, Quiz | Mesures complémentaires, 5 questions corrigées |

Navigation : menu, boutons « Précédent » et « Suivant », flèches du clavier.

> Le site **simule** les attaques en JavaScript, avec ses propres données fictives (`admin`, `lea`, `hugo`). Il ne communique pas avec `app.py`. Pour une démonstration réelle, lancez l’application Flask.

### Diaporama

Le fichier `.pptx` contient 8 diapositives et des notes pour l’orateur, adaptées à un format de 10 minutes.

---

## FAQ technique

### Quelle différence entre une requête interpolée et une requête paramétrée ?

Dans la première, Python fabrique un texte unique contenant code et données. Dans la seconde, le code SQL et les valeurs sont transmis séparément.

### Pourquoi `?` ici, et `%s` ailleurs ?

Chaque pilote a sa syntaxe. `sqlite3` accepte `?` et `:nom`. `psycopg` (PostgreSQL) et `PyMySQL` utilisent `%s`. Ce `%s` n’est sûr que si les valeurs sont passées en second argument, jamais avec l’opérateur `%` de Python.

### Pourquoi la virgule dans `(name,)` ?

`("Admin")` est une chaîne ; `("Admin",)` est un tuple d’un élément. Sans la virgule, chaque caractère est pris pour un paramètre : `Incorrect number of bindings supplied`.

### Pourquoi `'; DROP TABLE users; --` ne supprime-t-il rien ?

`cursor.execute()` de `sqlite3` n’exécute qu’une instruction à la fois et lève ici `ProgrammingError: You can only execute one statement at a time.` Ce n’est **pas** une protection contre l’injection : les autres attaques fonctionnent. D’autres pilotes ou `executescript()` peuvent accepter plusieurs instructions.

### Échapper les apostrophes suffit-il ?

Non. L’échappement manuel est fragile et facile à oublier. Utilisez les paramètres liés.

### Une procédure stockée protège-t-elle ?

Pas automatiquement : si elle assemble du SQL avec ses arguments, elle reste vulnérable.

### Pourquoi `POST` plutôt que `GET` ?

`POST` évite que la saisie apparaisse dans l’URL et l’historique. Cela **ne protège pas** contre l’injection.

### Jinja2 protège-t-il contre l’injection SQL ?

Non. Son échappement automatique protège l’affichage HTML contre le XSS. Il n’agit pas sur les requêtes SQL.

### Pourquoi une base en mémoire ?

Pour repartir d’un état identique à chaque démarrage et ne pas versionner de fichier binaire.

### La connexion partagée est-elle un bon choix ?

Elle suffit pour une démo. Une vraie application ouvre une connexion par requête ou utilise un gestionnaire de connexions.

---

## Durcir l’application

La requête préparée ferme la faille, mais le prototype garde d’autres faiblesses volontaires :

| Faiblesse | Correction |
| :--- | :--- |
| Mots de passe en clair | Empreintes salées |
| `SELECT *` et mots de passe affichés | Sélectionner le strict nécessaire |
| Mot de passe fixé dans le code | Le demander à l’utilisateur |
| Debug actif par défaut | Le désactiver |
| Aucune limite sur la saisie | Valider longueur et format |
| Pas de protection CSRF | Ajouter un jeton |
| Pas de limite de tentatives | Limiter le débit des connexions |

### Exemple complet : `app_securise.py`

Ce fichier autonome ne fait pas partie du dépôt. Créez-le si vous voulez montrer une version plus solide.

```python
import sqlite3
from flask import Flask, g, render_template_string, request
from werkzeug.security import check_password_hash, generate_password_hash

app = Flask(__name__)
HASH = generate_password_hash("secret123")   # valeur de démonstration

PAGE = """
<form method="post">
  <input name="name" placeholder="Nom" maxlength="50" required>
  <input name="password" type="password" placeholder="Mot de passe" required>
  <button>Connexion</button>
</form>
<p>{{ message }}</p>
"""

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(":memory:")
        g.db.execute("CREATE TABLE users (name TEXT UNIQUE, password TEXT)")
        g.db.execute("INSERT INTO users VALUES (?, ?)", ("Admin", HASH))
    return g.db

@app.teardown_appcontext
def close_db(_error=None):
    db = g.pop("db", None)
    if db is not None:
        db.close()

@app.after_request
def headers(response):
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response

@app.route("/", methods=["GET", "POST"])
def login():
    message = ""
    if request.method == "POST":
        name = request.form.get("name", "")
        password = request.form.get("password", "")
        row = None
        if 0 < len(name) <= 50:
            row = get_db().execute(
                "SELECT password FROM users WHERE name = ?", (name,)
            ).fetchone()
        ok = row is not None and check_password_hash(row[0], password)
        message = "Connexion réussie." if ok else "Identifiants incorrects."
    return render_template_string(PAGE, message=message)

if __name__ == "__main__":
    app.run(debug=False)
```

La base est recréée à chaque requête pour garder l’exemple autonome. En pratique, elle serait persistante.

### Protection CSRF

```bash
pip install flask-wtf
```

```python
import os
from flask_wtf.csrf import CSRFProtect

app.config["SECRET_KEY"] = os.environ["SECRET_KEY"]
csrf = CSRFProtect(app)
```

Ajoutez ensuite dans chaque formulaire `POST` :

```html
<input type="hidden" name="csrf_token" value="{{ csrf_token() }}">
```

### Liste de contrôle en revue de code

- [ ] Aucune requête SQL construite avec une f-string, `+`, `%` ou `.format()` à partir d’une saisie
- [ ] Les noms de colonnes dynamiques viennent d’une liste autorisée
- [ ] Le compte de base de données a les droits minimaux
- [ ] Les erreurs détaillées ne sont pas montrées aux utilisateurs
- [ ] Des tests automatisés rejouent les saisies d’injection
- [ ] Les accès suspects sont journalisés et surveillés

---

## Dépannage

| Problème | Solution |
| :--- | :--- |
| `ModuleNotFoundError: No module named 'flask'` | Activez l’environnement virtuel puis `pip install flask` |
| Port 5000 déjà utilisé (fréquent sur macOS avec AirPlay) | `flask --app app run --port 5001` |
| PowerShell refuse d’activer le venv | `Set-ExecutionPolicy -Scope Process RemoteSigned` |
| `TemplateNotFound: index.html` | Vérifiez que le fichier est dans `templates/` |
| L’injection ne fonctionne pas | Vérifiez l’adresse (`/` et non `/fix`) et utilisez l’apostrophe droite `'`, pas `’` |

---

## Workflow Git

```bash
git status
git add README.md
git commit -m "docs: refonte complète du README"
git pull --rebase
git push
```

Ne versionnez pas l’environnement virtuel. Fichier `.gitignore` conseillé :

```gitignore
venv/
__pycache__/
*.pyc
.env
*.db
```

---

## Pour aller plus loin

* [OWASP — SQL Injection Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/SQL_Injection_Prevention_Cheat_Sheet.html)
* [OWASP — A05:2025 Injection](https://owasp.org/Top10/2025/A05_2025-Injection/)
* [PortSwigger — comprendre l’injection SQL](https://portswigger.net/web-security/sql-injection)
* [PortSwigger — les attaques UNION](https://portswigger.net/web-security/sql-injection/union-attacks)
* [ICO — l’enquête sur l’attaque de TalkTalk](https://ico.org.uk/about-the-ico/media-centre/talktalk-cyber-attack-how-the-ico-investigation-unfolded)
* [Python — documentation du module sqlite3](https://docs.python.org/3/library/sqlite3.html)

---

**À retenir : une donnée saisie par un utilisateur ne doit jamais devenir du code.**
