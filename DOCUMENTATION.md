# DataPilot — Documentation du projet

> Application web d'analyse de données : on importe un tableau (CSV, Excel ou saisie manuelle), on choisit une analyse, et l'application produit un graphique et un tableau de résultats. Chaque utilisateur retrouve ses jeux de données dans un historique et peut relancer d'autres analyses dessus. Les administrateurs disposent d'un espace de gestion intégré au site.

**Sommaire**

1. [Démarrer le projet](#1-démarrer-le-projet)
2. [Technologies utilisées](#2-technologies-utilisées)
3. [Architecture générale](#3-architecture-générale)
4. [Arborescence des fichiers](#4-arborescence-des-fichiers)
5. [Modèle de données](#5-modèle-de-données)
6. [Les pages et leurs URL](#6-les-pages-et-leurs-url)
7. [Le code, fichier par fichier](#7-le-code-fichier-par-fichier)
8. [Parcours détaillés](#8-parcours-détaillés)
9. [Les cinq analyses](#9-les-cinq-analyses)
10. [Interface : gabarits et style](#10-interface--gabarits-et-style)
11. [Sécurité et droits d'accès](#11-sécurité-et-droits-daccès)
12. [Tests](#12-tests)
13. [Enjeux, limites et pistes d'amélioration](#13-enjeux-limites-et-pistes-damélioration)
14. [Mise en production : liste de contrôle](#14-mise-en-production--liste-de-contrôle)
15. [Glossaire](#15-glossaire)

---

## 1. Démarrer le projet

Toutes les commandes se lancent depuis le dossier du projet, dans un terminal PowerShell (ou le terminal de VS Code).

| Action | Commande |
|---|---|
| Lancer le serveur | `.venv\Scripts\python.exe manage.py runserver` puis ouvrir http://127.0.0.1:8000 |
| Lancer les tests | `.venv\Scripts\python.exe manage.py test analysis` |
| Appliquer les migrations | `.venv\Scripts\python.exe manage.py migrate` |
| Créer un administrateur | `.venv\Scripts\python.exe manage.py createsuperuser` |
| Changer un mot de passe | `.venv\Scripts\python.exe manage.py changepassword <nom>` |
| Réinstaller les dépendances | `.venv\Scripts\python.exe -m pip install -r requirements.txt` |

**Depuis VS Code** (dossier `.vscode/`) :
- `Ctrl+Maj+B` lance le serveur (tâche, aucune extension requise) ;
- `F5` lance le serveur avec le débogueur (points d'arrêt), nécessite l'extension *Python* de Microsoft ;
- *Terminal → Exécuter la tâche…* propose aussi « lancer les tests » et « appliquer les migrations ».

**Comptes** : les mots de passe sont stockés chiffrés (empreinte `pbkdf2_sha256`) et ne peuvent pas être relus. En cas d'oubli, utiliser `changepassword` ou le lien « Mot de passe oublié ? » (en développement, l'e-mail s'affiche dans le terminal du serveur).

---

## 2. Technologies utilisées

| Outil | Version | Rôle |
|---|---|---|
| Python | 3.14 | Langage |
| Django | 6.1.3 | Framework web : URL, vues, gabarits, ORM, authentification, sessions |
| SQLite | (inclus) | Base de données (fichier `db.sqlite3`) |
| pandas | 3.1 | Lecture des fichiers et calculs sur les tableaux |
| openpyxl | 3.1 | Lecture des fichiers Excel `.xlsx` (utilisé par pandas) |
| matplotlib | 3.11 | Production des graphiques (mode `Agg`, sans fenêtre) |
| seaborn | 0.13 | Graphiques statistiques au-dessus de matplotlib |
| SciPy | 1.18 | Tests d'hypothèse et lois de probabilité (statistique inférentielle) |
| NumPy | (avec pandas) | Calcul matriciel : valeurs propres, moindres carrés (algèbre linéaire) |

Aucun framework JavaScript ni CSS externe : le site est rendu côté serveur, avec une seule feuille de style maison et quelques lignes de JavaScript.

---

## 3. Architecture générale

Le projet suit l'architecture classique de Django, dite **MVT** (Modèle – Vue – Template) :

```
            Navigateur
                │  requête HTTP (GET / POST)
                ▼
   config/urls.py  ── associe chaque URL à une vue
                │
                ▼
   analysis/views.py         (pages utilisateur)
   analysis/admin_views.py   (pages d'administration)
        │            │
        │            └──► analysis/services.py  ── lecture des données + calculs
        │                         (pandas, matplotlib, seaborn)
        ▼
   analysis/models.py  ── ORM Django ──►  db.sqlite3
        │                                  media/ (fichiers importés)
        ▼
   analysis/templates/*.html + static/analysis/app.css
                │  page HTML
                ▼
            Navigateur
```

Le principe clé est la **séparation des responsabilités** :

| Couche | Fichier | Ce qu'elle fait | Ce qu'elle ne fait pas |
|---|---|---|---|
| Routage | `config/urls.py` | Associer une URL à une vue | Aucune logique |
| Vues | `views.py`, `admin_views.py` | Lire la requête, vérifier les droits, appeler les services, enregistrer en base, choisir la page à afficher | Aucun calcul statistique |
| Services | `services.py` | Lire les données et produire les analyses | Ne connaît ni HTTP ni la base (sauf `charger_jeu` qui lit un objet `Dataset`) |
| Modèles | `models.py` | Décrire les tables | Aucune logique d'affichage |
| Gabarits | `templates/` | Afficher les données | Aucun calcul |

Cette séparation permet par exemple de tester ou de réutiliser les analyses (`services.py`) sans passer par le site.

Le projet Django s'appelle **`config`** (réglages globaux) et contient une seule application, **`analysis`**, qui regroupe tout le métier.

---

## 4. Arborescence des fichiers

```
projet_AI.by/
├── manage.py                  Point d'entrée des commandes Django
├── requirements.txt           Dépendances Python (versions figées)
├── db.sqlite3                 Base de données (ignorée par git)
├── media/                     Fichiers importés par les utilisateurs (créé automatiquement)
├── DOCUMENTATION.md           Ce document
├── .gitignore
├── .vscode/                   Lancement depuis VS Code (launch, tasks, settings, extensions)
│
├── config/                    Réglages du projet
│   ├── settings.py            Configuration (applis, base, langue, connexion, médias…)
│   ├── urls.py                Table des URL
│   ├── wsgi.py / asgi.py      Points d'entrée pour un serveur de production
│
└── analysis/                  L'application
    ├── models.py              Tables : Dataset, DatasetColumn, AnalysisHistory
    ├── views.py               Pages utilisateur : accueil, historique, détail, inscription
    ├── admin_views.py         Pages d'administration : statistiques, utilisateurs, jeux
    ├── services.py            Lecture des données et analyses descriptives
    ├── inferentielle.py       Statistique inférentielle (tests, intervalles de confiance)
    ├── algebre.py             Algèbre linéaire (matrice des corrélations, ACP, régression multiple)
    ├── graphiques.py          Fonctions communes : types de colonnes, image du graphique
    ├── forms.py               Formulaire d'inscription
    ├── admin.py               Configuration de l'admin Django (accès de secours /admin/)
    ├── tests.py               50 tests automatisés
    ├── migrations/            Historique du schéma de la base
    ├── static/analysis/
    │   └── app.css            Feuille de style unique du site
    └── templates/
        ├── base.html          Squelette commun : menu latéral, barre du haut, messages
        ├── auth_base.html     Squelette des pages de compte (carte centrée)
        ├── _messages.html     Bandeaux de succès / d'erreur
        ├── _champs.html       Affichage générique des champs d'un formulaire
        ├── analysis/
        │   ├── index.html     Nouvelle analyse (formulaire)
        │   ├── historique.html Liste de mes jeux de données
        │   └── detail.html    Page d'un jeu : résultat, relance, colonnes, aperçu
        ├── gestion/
        │   ├── tableau_usage.html  Statistiques d'usage
        │   ├── utilisateurs.html   Gestion des comptes
        │   └── jeux.html           Gestion de tous les jeux
        └── registration/      Connexion, inscription, mot de passe oublié (4 pages)
```

---

## 5. Modèle de données

Trois tables métier, plus la table `User` fournie par Django.

```
 User (Django)
   │ 1
   │
   │ n                       1          n
 Dataset ───────────────────────────────── DatasetColumn
   │ 1     (jeu de données importé)          (une ligne par colonne du tableau)
   │
   │ n
 AnalysisHistory  ◄── (aussi lié à User)
   (une ligne par analyse lancée)
```

### `Dataset` — un jeu de données importé

| Champ | Type | Rôle |
|---|---|---|
| `owner` | lien vers `User` | Propriétaire. Suppression du compte ⇒ suppression du jeu (`CASCADE`) |
| `name` | texte (150) | Nom donné par l'utilisateur, ou nom du fichier, ou « Saisie manuelle » |
| `file` | fichier | Fichier d'origine, rangé dans `media/datasets/AAAA/MM/JJ/`. Pour une saisie manuelle, le tableau est enregistré en `saisie_manuelle.csv` |
| `row_count`, `column_count` | entiers | Dimensions du tableau |
| `preview` | JSON | Les 10 premières lignes, pour l'aperçu sans relire le fichier |
| `created_at` | date | Date d'import |

### `DatasetColumn` — description des colonnes

`dataset`, `position` (ordre), `name`, `data_type` (type pandas : `int64`, `float64`, `object`…). Sert à afficher les colonnes sur la page détail.

### `AnalysisHistory` — journal des analyses

| Champ | Rôle |
|---|---|
| `owner` | Utilisateur qui a lancé l'analyse |
| `dataset` | Jeu analysé (`SET_NULL` : l'historique survit si le jeu est supprimé) |
| `tool` | `descriptive`, `trends`, `combinations` ou `inferential` (libellés français dans `TOOL_CHOICES`) |
| `parameters` | JSON libre : la source (`fichier`, `saisie manuelle`, `relance depuis l'historique`) et, pour l'inférence, `variable`, `groupe`, `alpha`. Les propriétés `libelle` et `requete` en tirent le nom affiché et le lien « Revoir » |
| `created_at` | Date |

> **À retenir** : les *résultats* d'analyse (graphiques, tableaux) ne sont **pas** stockés. Ils sont recalculés à chaque affichage à partir du fichier conservé. Voir l'enjeu correspondant en §13.

---

## 6. Les pages et leurs URL

| URL | Nom Django | Vue | Accès | Rôle |
|---|---|---|---|---|
| `/` | `accueil` | `views.accueil` | connecté | Formulaire « Nouvelle analyse » |
| `/historique/` | `historique` | `views.historique` | connecté | Mes jeux de données |
| `/historique/<id>/` | `detail_jeu` | `views.detail_jeu` | propriétaire | Page d'un jeu ; `?outil=...` affiche un résultat |
| `/inscription/` | `inscription` | `views.inscription` | public | Création de compte |
| `/accounts/login/` | `login` | Django | public | Connexion |
| `/accounts/logout/` | `logout` | Django | connecté | Déconnexion (POST uniquement) |
| `/accounts/password_reset/…` | `password_reset`… | Django | public | Mot de passe oublié (4 étapes) |
| `/gestion/` | `tableau_usage` | `admin_views.tableau_usage` | administrateur | Statistiques d'usage |
| `/gestion/utilisateurs/` | `gestion_utilisateurs` | `admin_views.gestion_utilisateurs` | administrateur | Gestion des comptes |
| `/gestion/jeux/` | `gestion_jeux` | `admin_views.gestion_jeux` | administrateur | Gestion des jeux, export CSV |
| `/admin/` | — | admin Django | superutilisateur | Accès de secours, retiré du menu |

Dans les gabarits, on n'écrit jamais une URL en dur : on utilise `{% url 'nom' %}`, ce qui permet de changer une adresse dans `urls.py` sans toucher aux pages.

---

## 7. Le code, fichier par fichier

### `config/settings.py`

Réglages notables :
- `INSTALLED_APPS` : **`analysis` est placée en premier**. C'est volontaire : Django cherche les gabarits dans l'ordre des applications, et l'admin Django fournit lui aussi des pages `registration/…`. En premier, nos pages de connexion et de mot de passe remplacent celles de l'admin.
- `LANGUAGE_CODE = 'fr-fr'` : messages de Django (erreurs de formulaire, aide sur les mots de passe) en français.
- `LOGIN_URL`, `LOGIN_REDIRECT_URL`, `LOGOUT_REDIRECT_URL` : où aller avant / après connexion.
- `MEDIA_ROOT = media/` : dossier des fichiers importés ; servi par Django uniquement quand `DEBUG = True` (voir `urls.py`).
- `MAILERS` : en développement, les e-mails (mot de passe oublié) sont affichés dans la console.

### `analysis/views.py` — pages utilisateur

| Élément | Rôle |
|---|---|
| `OUTILS`, `DESCRIPTIONS` | Liste des analyses et leur description, utilisées pour construire le formulaire. Ajouter un outil = l'ajouter ici, dans `TOOL_CHOICES` et dans `services.ANALYSES` |
| `url_resultat(jeu, outil)` | Construit `/historique/<id>/?outil=<outil>` |
| `enregistrer_jeu(...)` | Crée le `Dataset` et ses `DatasetColumn` **dans une transaction** (tout ou rien). Conserve la saisie manuelle sous forme de fichier CSV |
| `accueil` | GET : affiche le formulaire. POST : lit les données, **teste l'analyse avant d'enregistrer** (aucune donnée n'est créée si l'analyse échoue), enregistre, puis **redirige** vers la page du résultat. En cas d'erreur, réaffiche le formulaire avec la saisie conservée et un message |
| `historique` | Liste les jeux de l'utilisateur connecté, avec leurs analyses (`prefetch_related` évite une requête SQL par ligne) |
| `detail_jeu` | `get_object_or_404(..., owner=request.user)` garantit qu'on ne voit que ses propres jeux. GET `?outil=` : recalcule et affiche le résultat sans rien enregistrer (« revoir »). POST : vérifie que l'analyse est possible, l'ajoute à l'historique, puis redirige |
| `inscription` | Formulaire d'inscription ; connecte automatiquement le nouvel utilisateur |

Le schéma **POST → redirection → GET** (dit *PRG*) évite qu'un rafraîchissement de la page ne relance l'analyse ou ne recrée un jeu.

### `analysis/services.py` — lecture et analyses

**Chargement**

| Fonction | Rôle |
|---|---|
| `_lire_fichier(fichier)` | Refuse au-delà de 10 Mo. `.xlsx` → `pd.read_excel`. `.csv` → décodage UTF-8 (ou Windows-1252 si les accents posent problème), puis détection automatique du séparateur `,` ou `;` |
| `_nettoyer(tableau)` | Nettoie les noms de colonnes, retire les lignes vides, refuse un tableau vide |
| `charger_tableau(fichier, donnees, separateur)` | Point d'entrée pour un nouvel import (fichier **ou** saisie manuelle). Renvoie `(tableau, nom_par_défaut)` |
| `charger_jeu(jeu)` | Recharge un jeu enregistré depuis son fichier. Pour les anciens jeux sans fichier, reconstruit le tableau à partir de l'aperçu **seulement si** celui-ci contient toutes les lignes ; sinon, message demandant de réimporter |

**Analyses**

| Fonction | Rôle |
|---|---|
| `_resultat(titre, tableau, dessiner)` | Utilitaire commun : crée la figure, appelle la fonction de dessin, convertit l'image en PNG **base64** (insérée directement dans la page, aucun fichier image écrit) et prépare le tableau HTML |
| `_numeriques`, `_categories`, `_est_une_date` | Classent les colonnes. Une colonne texte est considérée comme une date si au moins 80 % de ses valeurs se lisent comme des dates (format jour/mois prioritaire) |
| `statistiques_descriptives`, `tendances`, `combinaisons` | Les trois analyses (détail en §9) |
| `ANALYSES` + `analyser_tableau(tableau, outil)` | Table de correspondance nom → fonction, et point d'entrée unique |

Les erreurs « métier » (fichier trop gros, pas de colonne de date…) sont levées en `ValueError` avec un message en français, que les vues affichent tel quel.

### `analysis/admin_views.py` — administration intégrée

| Élément | Rôle |
|---|---|
| `admin_requis` | Décorateur : réservé aux comptes actifs ayant `is_staff`. Sinon, redirection vers la page de connexion du site |
| `tableau_usage` | Compteurs, analyses par jour (30 derniers jours d'activité), outils les plus utilisés, via des agrégations SQL (`annotate`, `Count`, `TruncDate`) |
| `gestion_utilisateurs` | Liste et recherche. Actions POST : activer/désactiver, nommer/retirer administrateur, supprimer (avec les fichiers de ses jeux). **Impossible d'agir sur son propre compte**, pour ne pas s'enfermer dehors |
| `gestion_jeux` | Liste et recherche de tous les jeux, suppression (fichier compris), export CSV |
| `exporter_csv` | CSV avec séparateur `;` et marque BOM pour qu'Excel affiche correctement les accents |

### `analysis/forms.py`

`InscriptionForm` étend le formulaire d'inscription de Django : ajoute un e-mail **obligatoire**, mis en minuscules, et **unique** (vérification insensible à la casse). Les règles de mot de passe viennent de `AUTH_PASSWORD_VALIDATORS` (longueur, mot de passe trop courant, trop proche du nom, uniquement des chiffres).

### `analysis/admin.py`

Configuration de l'admin Django (listes, filtres, export CSV, aperçu). Elle n'est plus dans le menu mais reste disponible sur `/admin/` comme accès de secours. Peut être supprimée avec la ligne `path("admin/", …)` de `urls.py` si on n'en veut plus.

---

## 8. Parcours détaillés

### Nouvelle analyse

```
Utilisateur remplit le formulaire (fichier OU saisie, outil, nom)
        │ POST /
        ▼
accueil()
  ├─ charger_tableau()          lit et nettoie les données
  ├─ analyser_tableau()         test : l'analyse est-elle possible ?
  │     └─ échec → message d'erreur, formulaire réaffiché, RIEN n'est enregistré
  ├─ enregistrer_jeu()          Dataset + DatasetColumn (transaction)
  ├─ AnalysisHistory.create()
  └─ redirection → /historique/<id>/?outil=<outil>
        │ GET
        ▼
detail_jeu()
  ├─ charger_jeu()              relit le fichier enregistré
  ├─ analyser_tableau()         produit graphique + tableau
  └─ affiche detail.html
```

### Revoir / relancer depuis l'historique

- **Revoir** (lien dans l'historique ou « Revoir » sur la page détail) : simple GET avec `?outil=`, le résultat est recalculé, **aucune ligne n'est ajoutée** à l'historique.
- **Lancer** (boutons sur la page détail) : POST, vérification, ajout à l'historique, puis redirection vers le résultat.

### Mot de passe oublié

Vues fournies par Django (`django.contrib.auth.urls`), avec nos gabarits : saisie de l'e-mail → e-mail avec lien à usage unique → choix du nouveau mot de passe → confirmation. Django ne révèle pas si l'adresse existe.

---

## 9. Les cinq analyses

### Statistiques descriptives (`descriptive`)

- **Tableau** : `describe()` de pandas sur toutes les colonnes — nombre de valeurs, moyenne, écart-type, min/max, quartiles ; pour le texte : valeurs distinctes, valeur la plus fréquente.
- **Graphique**, selon les données :
  - au moins 2 colonnes numériques → carte de chaleur des **corrélations** ;
  - 1 colonne numérique → **histogramme** de sa distribution ;
  - aucune → **diagramme en barres** des 10 valeurs les plus fréquentes de la première colonne.

### Tendances (`trends`)

- Cherche la **première colonne de dates** et la **première colonne numérique**.
- Calcule la moyenne de la valeur pour chaque date et trace une **courbe**.
- Le tableau montre les 30 premières dates.
- Erreur claire s'il manque une colonne de dates ou une colonne numérique.

### Analyse combinatoire (`combinations`)

Choisit automatiquement, dans cet ordre :
1. **2 colonnes catégorielles** (texte, hors dates) → tableau croisé des effectifs, limité aux 10 catégories les plus fréquentes de chaque côté, et carte de chaleur ;
2. **1 catégorielle + 1 numérique** → moyenne de la valeur par catégorie (10 premières), diagramme en barres ;
3. **2 numériques** → matrice de corrélations ;
4. sinon → message d'erreur.

### Statistique inférentielle (`inferential`) — fichier `inferentielle.py`

L'utilisateur choisit la variable étudiée, une seconde variable (ou aucune) et le seuil α (1 %, 5 %, 10 %) ; sans choix, l'application en propose. Le test dépend du type des variables :

| Variable étudiée | Seconde variable | Tests | Taille d'effet |
|---|---|---|---|
| numérique | aucune | IC de la moyenne, Shapiro-Wilk, t à un échantillon | — |
| numérique | qualitative, 2 groupes | Welch, Mann-Whitney, Levene, Shapiro-Wilk | d de Cohen |
| numérique | qualitative, 3+ groupes | ANOVA, Kruskal-Wallis, Levene, Shapiro-Wilk | η² |
| numérique | numérique | Pearson, Spearman, régression linéaire | r |
| qualitative | aucune | khi² d'adéquation (répartition uniforme) | — |
| qualitative | qualitative | khi² d'indépendance, Fisher si 2×2 | V de Cramér |

La conclusion s'appuie sur le test paramétrique si la normalité n'est rejetée dans aucun groupe (ou si chaque groupe a 30 valeurs ou plus), sinon sur le test non paramétrique. Chaque test est rendu comme une carte : H₀, statistique, p-valeur, conclusion en français (en vert si significatif).

### Algèbre linéaire (`algebra`) — fichier `algebre.py`

Les colonnes numériques non constantes (12 au plus) forment une matrice X de n lignes × p colonnes ; les lignes incomplètes sont écartées. L'utilisateur choisit la variable à expliquer.

| Calcul | Formule | Résultat affiché |
|---|---|---|
| Matrice des corrélations | R = ZᵀZ / (n − 1), Z centrée réduite | Matrice p × p ; rang, déterminant, conditionnement ; alerte si la matrice est presque singulière (rang incomplet ou conditionnement > 1000) |
| ACP | R = V Λ Vᵀ (`numpy.linalg.eigh`), valeurs triées par ordre décroissant | Valeurs propres, % de variance et cumul, vecteurs propres des 3 premières composantes, éboulis et plan factoriel (lignes + flèches des variables) |
| Régression multiple | β = (XᵀX)⁻¹Xᵀy par `numpy.linalg.lstsq` | Équation, β, erreur standard (σ²(XᵀX)⁻¹), t, p-valeur (loi de Student), R², R² ajusté |

Les coefficients sont affichés avec 4 chiffres significatifs, pour rester lisibles quelle que soit l'unité des colonnes.

> **Limite importante** : hors statistique inférentielle et algèbre linéaire, l'application choisit elle-même les colonnes (« la première colonne numérique », « les deux premières catégorielles »). L'utilisateur ne peut pas encore les choisir. C'est la principale amélioration fonctionnelle à prévoir (§13).

---

## 10. Interface : gabarits et style

### Héritage des gabarits

```
base.html                     <html>, CSS, menu latéral, barre du haut, messages
├── analysis/index.html       {% block content %} = formulaire
├── analysis/historique.html
├── analysis/detail.html
├── gestion/*.html
└── auth_base.html            remplace le bloc "body" : carte centrée, sans menu
    ├── registration/login.html
    ├── registration/inscription.html
    └── registration/password_reset_*.html
```

- Le menu met en surbrillance la page active grâce à `request.resolver_match.url_name`.
- La section **Administration** du menu n'apparaît que pour `user.is_staff`.
- `_messages.html` affiche les messages du framework `django.contrib.messages` (vert = succès, rouge = erreur) : c'est le seul mécanisme de notification du site.
- `_champs.html` affiche n'importe quel formulaire Django (libellé, champ, aide, erreurs) : utilisé par toutes les pages de compte.
- Un petit script dans `base.html` demande confirmation avant tout bouton portant l'attribut `data-confirmer` (suppressions).

### Feuille de style `static/analysis/app.css`

Une seule feuille pour tout le site, organisée en sections : variables de couleurs (`--blue`, `--navy`…), mise en page avec menu, composants (cartes, boutons, bandeaux, puces), tableaux, formulaires, pages de compte, écrans étroits. Pour changer la couleur principale du site, il suffit de modifier `--blue`.

Sous 850 px de large, le menu latéral passe en haut de la page ; sous 600 px, les grilles passent sur une colonne.

---

## 11. Sécurité et droits d'accès

| Protection | Où | Détail |
|---|---|---|
| Connexion obligatoire | `@login_required` | Toutes les pages d'analyse |
| Cloisonnement des données | `get_object_or_404(Dataset, pk=pk, owner=request.user)` | Un utilisateur qui devine l'id d'un autre jeu obtient une erreur 404 |
| Pages d'administration | `admin_requis` | Compte actif + `is_staff` |
| Pas d'auto-sabotage | `gestion_utilisateurs` | Un administrateur ne peut pas se désactiver, se retirer ses droits ou se supprimer |
| Formulaires | `{% csrf_token %}` | Protection CSRF de Django sur tous les POST, déconnexion comprise |
| Injection HTML | gabarits Django | Toutes les valeurs (y compris le contenu des fichiers importés) sont échappées automatiquement |
| Injection SQL | ORM Django | Aucune requête SQL écrite à la main |
| Mots de passe | Django | Stockés hachés, règles de robustesse, réinitialisation par lien à usage unique |
| Fichiers importés | `services._lire_fichier` | Extensions `.csv` / `.xlsx` uniquement, 10 Mo maximum |
| Suppressions | `data-confirmer` | Confirmation demandée côté navigateur |

---

## 12. Tests

`analysis/tests.py` contient **50 tests** (lancer : `.venv\Scripts\python.exe manage.py test analysis`). Ils utilisent une base temporaire et un dossier de médias temporaire : ils ne touchent jamais à `db.sqlite3`.

| Classe | Ce qui est vérifié |
|---|---|
| `AnalyseTests` | Connexion obligatoire ; les 3 analyses ; import CSV (UTF-8, Windows-1252, séparateur `;`) ; fichier refusé ; formulaire vide ; aucune donnée enregistrée en cas d'échec ; historique cloisonné ; revoir sans écrire dans l'historique ; relancer un autre outil ; anciens jeux sans fichier ; accès interdit au jeu d'un autre |
| `NavigationTests` | Menu, CSS et déconnexion présents sur toutes les pages ; lien actif ; liens d'administration réservés aux administrateurs ; déconnexion |
| `GestionTests` | Pages réservées ; recherche ; désactivation et nomination ; interdiction d'agir sur son propre compte ; suppression d'un utilisateur et de ses données ; liste, export CSV et suppression des jeux |
| `ComptesTests` | Inscription et connexion automatique ; e-mail déjà utilisé ; style des pages de compte ; liens de la page de connexion ; envoi de l'e-mail de réinitialisation |
| `AlgebreServiceTests` | La régression retrouve les coefficients d'un modèle connu ; valeurs propres identiques à NumPy ; colonne redondante détectée (rang 3 sur 4) ; une seule colonne numérique refusée |
| `AlgebreVueTests` | Lancement depuis l'accueil ; page de résultat et formulaire ; la variable choisie est enregistrée et restituée par « Revoir » |

**Bonne pratique** : lancer les tests avant et après chaque modification.

---

## 13. Enjeux, limites et pistes d'amélioration

### Enjeux fonctionnels

| Sujet | Situation actuelle | Piste |
|---|---|---|
| Choix des colonnes | Automatique (première colonne numérique, deux premières catégorielles…) | Ajouter sur la page détail une liste déroulante des colonnes, transmise à `analyser_tableau`, et l'enregistrer dans `AnalysisHistory.parameters` |
| Résultats non conservés | Recalculés à chaque affichage | Suffisant tant que les fichiers sont petits ; sinon mettre en cache le PNG et le tableau |
| Calcul en double | Une analyse est calculée une fois pour vérifier qu'elle fonctionne, puis une seconde fois pour l'affichage après redirection | Acceptable pour 10 Mo ; à optimiser (cache de session) si les fichiers grossissent |
| Détection des dates | Heuristique : 80 % de valeurs lisibles, jour/mois prioritaire | Laisser l'utilisateur indiquer la colonne de dates |
| Excel | Seule la première feuille est lue | Proposer le choix de la feuille |
| Export des résultats | Graphique visible à l'écran seulement | Bouton « Télécharger le PNG / le tableau en CSV » |

### Enjeux techniques et de performance

- **Calcul synchrone** : l'analyse se fait pendant la requête HTTP. Pour un gros fichier, la page peut mettre plusieurs secondes. Au-delà, il faudrait une file de tâches (Celery, RQ, ou les tâches d'arrière-plan de Django).
- **Mémoire** : le fichier entier est chargé en mémoire par pandas ; la limite de 10 Mo protège le serveur.
- **SQLite** : parfait pour le développement et un usage léger. Pour plusieurs utilisateurs simultanés en production, passer à PostgreSQL (seul `DATABASES` change).
- **Fichiers** : stockés sur le disque local (`media/`). En production, prévoir un stockage durable et sauvegardé, et un serveur web (pas Django) pour les servir.
- **Fuseau horaire** : `TIME_ZONE = 'UTC'`. Les dates affichées sont en UTC ; mettre par exemple `'Africa/Casablanca'` pour l'heure locale.

### Enjeux de sécurité et de données personnelles

- La **clé secrète** (`SECRET_KEY`) est écrite en clair dans `settings.py` : à sortir dans une variable d'environnement avant toute mise en ligne.
- **`DEBUG = True`** affiche le détail des erreurs (code, variables) : à désactiver en production.
- Les jeux importés peuvent contenir des **données personnelles** : en Europe et au Maroc (loi 09-08), cela implique d'informer les utilisateurs, de limiter la durée de conservation et de permettre la suppression. La suppression d'un compte efface déjà ses jeux et fichiers ; il manque une suppression d'un jeu par son propre propriétaire.
- Les **e-mails** partent dans la console : configurer un vrai serveur SMTP pour que « Mot de passe oublié » fonctionne réellement.

### Enjeux de maintenance

- **Pas de dépôt git** : aucun historique des modifications ni retour arrière possible. Recommandé : `git init` puis un premier commit (le `.gitignore` est déjà prêt).
- **Ajouter une analyse** : écrire une fonction dans `services.py`, l'ajouter à `ANALYSES`, à `AnalysisHistory.TOOL_CHOICES` (+ migration) et à `DESCRIPTIONS` dans `views.py`, puis écrire un test.
- **Code en français** : noms de fonctions et variables en français, sauf les modèles (`Dataset`, `owner`…) hérités du début du projet. Garder cette convention pour la cohérence.

---

## 14. Mise en production : liste de contrôle

- [ ] `DEBUG = False`
- [ ] `SECRET_KEY` lue depuis une variable d'environnement
- [ ] `ALLOWED_HOSTS` renseigné avec le nom de domaine
- [ ] Base PostgreSQL à la place de SQLite
- [ ] `STATIC_ROOT` défini et `python manage.py collectstatic`
- [ ] Fichiers `media/` servis par le serveur web, et sauvegardés
- [ ] Serveur d'applications (gunicorn / uvicorn, ou waitress sous Windows) derrière un serveur web, en HTTPS
- [ ] `SESSION_COOKIE_SECURE`, `CSRF_COOKIE_SECURE`, `SECURE_SSL_REDIRECT` activés
- [ ] Serveur d'e-mails réel (SMTP)
- [ ] `python manage.py check --deploy` sans avertissement
- [ ] Tests qui passent

---

## 15. Glossaire

| Terme | Signification |
|---|---|
| **Vue** | Fonction Python qui reçoit une requête et renvoie une réponse (page, redirection, fichier) |
| **Gabarit (template)** | Fichier HTML avec des balises `{{ … }}` et `{% … %}` remplies par Django |
| **ORM** | Couche qui permet de manipuler la base avec des objets Python au lieu de SQL |
| **Migration** | Fichier décrivant une évolution du schéma de la base |
| **DataFrame / tableau** | Structure pandas représentant un tableau de données |
| **Base64** | Encodage permettant d'insérer une image directement dans la page HTML |
| **CSRF** | Attaque où un site tiers ferait envoyer un formulaire à votre insu ; bloquée par le jeton `csrf_token` |
| **PRG** | Post / Redirect / Get : après un envoi de formulaire, on redirige pour éviter les doubles envois |
| **Staff / superutilisateur** | `is_staff` donne accès à l'administration du site ; `is_superuser` donne tous les droits dans l'admin Django |
