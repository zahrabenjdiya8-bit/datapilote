"""Outils communs aux analyses : types de colonnes et mise en forme des résultats."""
from base64 import b64encode
from io import BytesIO

import matplotlib
matplotlib.use("Agg")

import matplotlib.pyplot as plt
import pandas as pd


def _image(fig):
    """Convertit une figure matplotlib en PNG base64 (inséré directement dans la page)."""
    image = BytesIO()
    fig.savefig(image, format="png", bbox_inches="tight", dpi=120)
    plt.close(fig)
    return b64encode(image.getvalue()).decode("ascii")


def _resultat(titre, tableau, dessiner, taille=(8, 4)):
    """Construit le contexte affiché : titre, tableau et graphique."""
    fig, ax = plt.subplots(figsize=taille)
    dessiner(ax)
    ax.set_title(titre)

    tableau = tableau.fillna("").astype(str)
    return {
        "resultat_titre": titre,
        "tableau_colonnes": list(tableau.columns),
        "tableau_lignes": tableau.values.tolist(),
        "graphique": _image(fig),
    }


def _numeriques(tableau):
    return list(tableau.select_dtypes(include="number").columns)


def _est_une_date(serie):
    dates = pd.to_datetime(serie, errors="coerce", dayfirst=True, format="mixed")
    return dates.notna().mean() >= 0.8 and dates.nunique() > 1


def _categories(tableau):
    """Colonnes texte, sans les colonnes de dates (inutiles à croiser)."""
    colonnes = tableau.select_dtypes(include=["object", "category", "bool", "string"]).columns
    return [colonne for colonne in colonnes if not _est_une_date(tableau[colonne])]
