# DataPilot

Application web d'analyse de données, en français. On importe un tableau (CSV, Excel ou saisie manuelle), on choisit une analyse, et l'application affiche un graphique, des tableaux de résultats et une conclusion rédigée. Chaque utilisateur retrouve ses jeux de données dans un historique et peut relancer d'autres analyses dessus.

![Page de résultat d'une analyse](rapport/captures/3_anova_graphique.jpg)

## Fonctionnalités

- **Import** d'un fichier CSV (séparateur `,` ou `;`, UTF-8 ou Windows-1252) ou Excel `.xlsx` de 10 Mo maximum, ou saisie manuelle.
- **Cinq analyses** :

  | Analyse | Ce qu'elle produit |
  |---|---|
  | Statistiques descriptives | Effectif, moyenne, écart-type, quartiles ; histogramme ou barres |
  | Tendances | Moyenne d'une valeur par date ; courbe |
  | Analyse combinatoire | Tableau croisé, moyennes par catégorie ou corrélations ; carte de chaleur |
  | Statistique inférentielle | Tests d'hypothèse (t de Welch, ANOVA, Mann-Whitney, Kruskal-Wallis, khi², Fisher, Pearson, Spearman…), intervalles de confiance, tailles d'effet, conclusion au seuil α choisi |
  | Algèbre linéaire | Matrice des corrélations (rang, déterminant), valeurs et vecteurs propres (ACP), régression linéaire multiple par moindres carrés |

- **Historique** : chaque analyse est enregistrée avec ses paramètres et peut être rouverte à l'identique.
- **Comptes** : inscription, connexion, mot de passe oublié.
- **Administration intégrée** (comptes administrateurs) : statistiques d'usage, gestion des utilisateurs, gestion et export CSV des jeux de données.

## Installation

Prérequis : Python 3.14 (Windows).

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe manage.py migrate
.venv\Scripts\python.exe manage.py createsuperuser
```

## Lancement

```powershell
.venv\Scripts\python.exe manage.py runserver
```

Puis ouvrir http://127.0.0.1:8000.

Depuis VS Code : `Ctrl+Maj+B` lance le serveur, `F5` le lance avec le débogueur (extension *Python* requise).

## Tests

```powershell
.venv\Scripts\python.exe manage.py test analysis
```

50 tests automatisés. Ils utilisent une base et un dossier de fichiers temporaires : ils ne touchent pas à `db.sqlite3`.

## Structure

```
config/                  Réglages Django et table des URL
analysis/                L'application
├── models.py            Tables : Dataset, DatasetColumn, AnalysisHistory
├── views.py             Pages utilisateur
├── admin_views.py       Pages d'administration
├── services.py          Lecture des fichiers et trois premières analyses
├── inferentielle.py     Statistique inférentielle
├── algebre.py           Algèbre linéaire
├── graphiques.py        Fonctions communes aux graphiques
├── templates/           Pages HTML
├── static/analysis/     Feuille de style
└── tests.py             Tests automatisés
rapport/                 Jeux de démonstration et captures d'écran
DOCUMENTATION.md         Documentation complète : architecture, code, sécurité, limites
```

Jeux de démonstration : `rapport/enquete_clients.csv` (120 réponses d'enquête) et `rapport/ventes_2026.csv` (240 ventes datées).

## Technologies

Django 6.1 · SQLite · pandas · NumPy · SciPy · matplotlib · seaborn · openpyxl

## Avant une mise en ligne

Le projet est configuré pour le développement : passer `DEBUG` à `False`, sortir la `SECRET_KEY` du code, renseigner `ALLOWED_HOSTS`, configurer un serveur d'e-mails et lancer `manage.py check --deploy`. La liste complète est au § 14 de [DOCUMENTATION.md](DOCUMENTATION.md).

## Documentation

Tout le détail (architecture, fichiers, parcours, méthodes statistiques, sécurité, limites) est dans [DOCUMENTATION.md](DOCUMENTATION.md).
