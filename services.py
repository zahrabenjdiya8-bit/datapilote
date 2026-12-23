from io import StringIO
from pathlib import Path

import pandas as pd
import seaborn as sns

from .graphiques import _categories, _est_une_date, _numeriques, _resultat
from .algebre import algebre_lineaire
from .inferentielle import statistique_inferentielle

TAILLE_MAX = 10 * 1024 * 1024


# ---------------------------------------------------------------- Chargement

def _lire_fichier(fichier):
    if fichier.size > TAILLE_MAX:
        raise ValueError("Le fichier dépasse la limite de 10 Mo.")

    extension = Path(fichier.name).suffix.lower()

    if extension == ".xlsx":
        return pd.read_excel(fichier)

    if extension == ".csv":
        # Le fichier envoyé est binaire : on le décode nous-mêmes pour que
        # pandas puisse détecter le séparateur (, ou ;) sur du texte.
        contenu = fichier.read()
        try:
            texte = contenu.decode("utf-8-sig")
        except UnicodeDecodeError:
            texte = contenu.decode("cp1252")
        return pd.read_csv(StringIO(texte), sep=None, engine="python")

    raise ValueError("Choisis un fichier CSV ou Excel .xlsx.")


def _nettoyer(tableau):
    tableau.columns = tableau.columns.map(str).str.strip()
    tableau = tableau.dropna(how="all")

    if tableau.empty or len(tableau.columns) == 0:
        raise ValueError("Le tableau ne contient pas de données à analyser.")

    return tableau


def charger_tableau(fichier, donnees, separateur):
    """Lit un fichier envoyé ou une saisie CSV ; renvoie (tableau, nom par défaut)."""
    if fichier:
        tableau = _lire_fichier(fichier)
        fichier.seek(0)
        return _nettoyer(tableau), Path(fichier.name).stem

    if donnees:
        sep = separateur if separateur in (",", ";") else ","
        return _nettoyer(pd.read_csv(StringIO(donnees), sep=sep)), "Saisie manuelle"

    raise ValueError("Saisis des données ou choisis un fichier.")


def charger_jeu(jeu):
    """Recharge les données complètes d'un jeu enregistré."""
    if jeu.file:
        try:
            with jeu.file.open("rb") as fichier:
                return _nettoyer(_lire_fichier(fichier))
        except FileNotFoundError:
            raise ValueError("Le fichier d’origine de ce jeu de données est introuvable.")

    # Anciens jeux sans fichier : l'aperçu suffit s'il contient toutes les lignes.
    if jeu.preview and len(jeu.preview) >= jeu.row_count:
        tableau = pd.DataFrame(jeu.preview).replace("", pd.NA)
        for colonne in tableau.columns:
            converti = pd.to_numeric(tableau[colonne], errors="coerce")
            if converti.notna().sum() == tableau[colonne].notna().sum():
                tableau[colonne] = converti
        return _nettoyer(tableau)

    raise ValueError(
        "Les données d’origine de ce jeu n’ont pas été conservées : "
        "importe-le à nouveau pour relancer une analyse."
    )


# ---------------------------------------------------------------- Analyses

INDICATEURS = {
    "count": "Effectif", "unique": "Modalités", "top": "Plus fréquente", "freq": "Fréquence",
    "mean": "Moyenne", "std": "Écart-type", "min": "Min", "25%": "Q1", "50%": "Médiane",
    "75%": "Q3", "max": "Max",
}


def _arrondi(valeur):
    """2 décimales au plus, entiers sans « .0 », cases vides pour les valeurs absentes."""
    if isinstance(valeur, bool) or not isinstance(valeur, (int, float)):
        return valeur
    if pd.isna(valeur):
        return ""
    return int(valeur) if float(valeur).is_integer() else round(float(valeur), 2)


def statistiques_descriptives(tableau):
    numeriques = _numeriques(tableau)
    statistiques = (
        tableau.describe(include="all").transpose()
        .rename(columns=INDICATEURS).map(_arrondi)
        .reset_index().rename(columns={"index": "Variable"})
    )

    if len(numeriques) >= 2:
        titre = "Corrélation entre les variables numériques"
        dessiner = lambda ax: sns.heatmap(tableau[numeriques].corr(), annot=True, cmap="Blues", ax=ax)
    elif numeriques:
        titre = f"Distribution de {numeriques[0]}"
        dessiner = lambda ax: (sns.histplot(data=tableau, x=numeriques[0], ax=ax), ax.set_ylabel("Effectif"))
    else:
        colonne = tableau.columns[0]
        frequences = (
            tableau[colonne].astype(str).value_counts().head(10)
            .rename_axis("Catégorie").reset_index(name="Effectif")
        )
        titre = f"Valeurs fréquentes de {colonne}"
        dessiner = lambda ax: sns.barplot(data=frequences, x="Effectif", y="Catégorie", ax=ax)

    resultat = _resultat(titre, statistiques, dessiner)
    resultat["resultat_titre"] = "Statistiques descriptives"
    return resultat


def _colonne_de_dates(tableau):
    for colonne in tableau.columns:
        if pd.api.types.is_numeric_dtype(tableau[colonne]):
            continue
        if _est_une_date(tableau[colonne]):
            return colonne, pd.to_datetime(tableau[colonne], errors="coerce", dayfirst=True, format="mixed")
    return None, None


def tendances(tableau):
    colonne_date, dates = _colonne_de_dates(tableau)
    numeriques = _numeriques(tableau)

    if colonne_date is None or not numeriques:
        raise ValueError(
            "Pour analyser une tendance, ajoute une colonne de dates "
            "et au moins une colonne numérique."
        )

    valeur = numeriques[0]
    serie = (
        pd.DataFrame({"Date": dates, "Valeur moyenne": tableau[valeur]})
        .dropna().groupby("Date")["Valeur moyenne"].mean().map(_arrondi).reset_index()
    )

    def dessiner(ax):
        sns.lineplot(data=serie, x="Date", y="Valeur moyenne", marker="o", ax=ax)
        ax.tick_params(axis="x", rotation=30)

    return _resultat(f"Tendance de « {valeur} » selon « {colonne_date} »", serie.assign(Date=serie["Date"].dt.strftime("%d/%m/%Y")).head(30), dessiner)


def combinaisons(tableau):
    categories = _categories(tableau)
    numeriques = _numeriques(tableau)

    if len(categories) >= 2:
        col1, col2 = categories[:2]
        croise = tableau[[col1, col2]].dropna()
        # Limite l'affichage aux 10 catégories les plus fréquentes.
        for colonne in (col1, col2):
            croise = croise[croise[colonne].isin(croise[colonne].value_counts().head(10).index)]
        croisement = pd.crosstab(croise[col1], croise[col2])
        return _resultat(
            f"Croisement de « {col1} » et « {col2} »",
            croisement.reset_index(),
            lambda ax: sns.heatmap(croisement, annot=True, fmt="g", cmap="Blues", ax=ax),
            taille=(8, 5),
        )

    if categories and numeriques:
        categorie, valeur = categories[0], numeriques[0]
        groupes = (
            tableau.groupby(categorie, dropna=True)[valeur].mean()
            .sort_values(ascending=False).head(10).round(2).reset_index()
        )
        return _resultat(
            f"Moyenne de « {valeur} » par « {categorie} »",
            groupes,
            lambda ax: sns.barplot(data=groupes, x=valeur, y=categorie, ax=ax),
        )

    if len(numeriques) >= 2:
        correlations = tableau[numeriques].corr().round(2)
        return _resultat(
            "Corrélations entre variables numériques",
            correlations.reset_index(),
            lambda ax: sns.heatmap(correlations, annot=True, cmap="Blues", ax=ax),
            taille=(8, 5),
        )

    raise ValueError(
        "Pour le croisement, il faut deux colonnes catégorielles, "
        "ou une colonne catégorielle et une colonne numérique."
    )


ANALYSES = {
    "descriptive": statistiques_descriptives,
    "trends": tendances,
    "combinations": combinaisons,
    "inferential": statistique_inferentielle,
    "algebra": algebre_lineaire,
}


def analyser_tableau(tableau, outil, options=None):
    """Lance une analyse. `options` : variable, groupe, alpha (inférence) ou variable (algèbre)."""
    if outil not in ANALYSES:
        raise ValueError("Choisis un type d’analyse reconnu.")
    sns.set_theme(style="whitegrid")
    if outil == "inferential":
        return statistique_inferentielle(tableau, **(options or {}))
    if outil == "algebra":
        return algebre_lineaire(tableau, (options or {}).get("variable"))
    return ANALYSES[outil](tableau)
