"""Statistique inférentielle : intervalles de confiance et tests d'hypothèse.

Le test est choisi selon le type des variables :

| Variable étudiée | Seconde variable      | Tests                                                      |
|------------------|-----------------------|------------------------------------------------------------|
| numérique        | aucune                | IC de la moyenne, normalité (Shapiro-Wilk), t de Student à un échantillon |
| numérique        | catégorielle, 2 groupes | Welch, Mann-Whitney, Levene, normalité, d de Cohen       |
| numérique        | catégorielle, 3+ groupes | ANOVA, Kruskal-Wallis, Levene, normalité, êta²          |
| numérique        | numérique             | Pearson, Spearman, régression linéaire                     |
| catégorielle     | aucune                | khi² d'adéquation à une répartition uniforme               |
| catégorielle     | catégorielle          | khi² d'indépendance (+ Fisher en 2×2), V de Cramér         |
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy import stats

from .graphiques import _categories, _image, _numeriques

SEUILS = (0.01, 0.05, 0.10)
MAX_GROUPES = 10


# ---------------------------------------------------------------- Mise en forme

def _nombre(valeur, decimales=3):
    if valeur is None or not np.isfinite(valeur):
        return "—"
    return f"{valeur:.{decimales}f}"


def _p(p):
    return "p < 0.001" if p < 0.001 else f"p = {p:.3f}"


def _pourcentage(alpha):
    return f"{alpha * 100:g} %"


def _intensite(valeur, paliers):
    """Traduit une taille d'effet en mot : paliers = (faible, moyen, fort)."""
    valeur = abs(valeur)
    if valeur < paliers[0]:
        return "négligeable"
    if valeur < paliers[1]:
        return "faible"
    if valeur < paliers[2]:
        return "moyen"
    return "fort"


def _test(nom, h0, statistique, p, alpha, si_rejet, si_non_rejet):
    significatif = bool(p < alpha)
    return {
        "nom": nom,
        "h0": h0,
        "statistique": statistique,
        "p": _p(p),
        "significatif": significatif,
        "conclusion": si_rejet if significatif else si_non_rejet,
    }


def _intervalle_moyenne(serie, alpha):
    n = len(serie)
    moyenne = serie.mean()
    if n < 2:
        return moyenne, np.nan, np.nan
    marge = stats.t.ppf(1 - alpha / 2, n - 1) * serie.std(ddof=1) / np.sqrt(n)
    return moyenne, moyenne - marge, moyenne + marge


def _figure(titre, dessiner, taille=(8, 4.5)):
    fig, ax = plt.subplots(figsize=taille)
    dessiner(ax)
    ax.set_title(titre)
    return _image(fig)


def _normalite(series, alpha):
    """Shapiro-Wilk sur chaque série de 3 à 5000 valeurs ; renvoie (test, normale ?)."""
    resultats = {
        nom: stats.shapiro(serie).pvalue
        for nom, serie in series.items()
        if 3 <= len(serie) <= 5000 and serie.nunique() > 1
    }
    if not resultats:
        return None, False

    rejetes = [str(nom) for nom, p in resultats.items() if p < alpha]
    p_min = min(resultats.values())
    test = _test(
        "Normalité (Shapiro-Wilk)",
        "les données suivent une loi normale",
        f"p minimal sur {len(resultats)} série(s)",
        p_min,
        alpha,
        "Normalité rejetée pour : " + ", ".join(rejetes) + ". Préférer les tests non paramétriques.",
        "Normalité non rejetée : les tests paramétriques sont utilisables.",
    )
    return test, not rejetes


# ---------------------------------------------------------------- Cas d'analyse

def _une_numerique(tableau, variable, alpha):
    serie = tableau[variable].dropna()
    if len(serie) < 3:
        raise ValueError("Il faut au moins 3 valeurs pour un test statistique.")

    moyenne, bas, haut = _intervalle_moyenne(serie, alpha)
    confiance = _pourcentage(1 - alpha)
    tests = []

    normalite, _ = _normalite({variable: serie}, alpha)
    if normalite:
        tests.append(normalite)

    t, p = stats.ttest_1samp(serie, 0)
    tests.append(_test(
        "t de Student à un échantillon",
        f"la moyenne de « {variable} » vaut 0",
        f"t = {_nombre(t, 2)} ; ddl = {len(serie) - 1}",
        p, alpha,
        "La moyenne est significativement différente de 0.",
        "La moyenne n’est pas significativement différente de 0.",
    ))

    synthese = pd.DataFrame([
        ("Effectif (n)", len(serie)),
        ("Moyenne", _nombre(moyenne)),
        ("Écart-type", _nombre(serie.std(ddof=1))),
        ("Médiane", _nombre(serie.median())),
        (f"IC {confiance} de la moyenne", f"[{_nombre(bas)} ; {_nombre(haut)}]"),
    ], columns=["Indicateur", "Valeur"])

    def dessiner(ax):
        sns.histplot(serie, kde=True, ax=ax, color="#5267e8")
        ax.set_ylabel("Effectif")
        ax.axvline(moyenne, color="#17213a", label="Moyenne")
        ax.axvspan(bas, haut, color="#5267e8", alpha=0.15, label=f"IC {confiance}")
        ax.legend()

    return {
        "conclusion": (
            f"Avec un risque de {_pourcentage(alpha)}, la moyenne de « {variable} » "
            f"se situe entre {_nombre(bas, 2)} et {_nombre(haut, 2)} (estimation : {_nombre(moyenne, 2)})."
        ),
        "tests": tests,
        "synthese": synthese,
        "graphique": _figure(f"Distribution de « {variable} » et intervalle de confiance", dessiner),
    }


def _numerique_par_groupe(tableau, variable, groupe, alpha):
    donnees = tableau[[variable, groupe]].dropna().copy()
    donnees[groupe] = donnees[groupe].astype(str)
    principaux = donnees[groupe].value_counts().head(MAX_GROUPES).index
    donnees = donnees[donnees[groupe].isin(principaux)]
    series = {nom: g[variable] for nom, g in donnees.groupby(groupe) if len(g) >= 2}

    if len(series) < 2:
        raise ValueError(
            f"Il faut au moins deux groupes de 2 valeurs ou plus dans « {groupe} » pour comparer."
        )

    donnees = donnees[donnees[groupe].isin(series)]
    confiance = _pourcentage(1 - alpha)
    lignes = []
    for nom, serie in series.items():
        moyenne, bas, haut = _intervalle_moyenne(serie, alpha)
        lignes.append((nom, len(serie), _nombre(moyenne), _nombre(serie.std(ddof=1)),
                       f"[{_nombre(bas)} ; {_nombre(haut)}]"))
    synthese = pd.DataFrame(lignes, columns=[groupe, "n", "Moyenne", "Écart-type", f"IC {confiance}"])

    valeurs = list(series.values())
    tests = []
    normalite, normale = _normalite(series, alpha)
    if normalite:
        tests.append(normalite)
    # Avec 30 valeurs par groupe ou plus, le théorème central limite autorise les tests paramétriques.
    parametrique = normale or all(len(v) >= 30 for v in valeurs)

    levene = stats.levene(*valeurs)
    tests.append(_test(
        "Égalité des variances (Levene)",
        "les groupes ont la même variance",
        f"W = {_nombre(levene.statistic, 2)}",
        levene.pvalue, alpha,
        "Variances différentes : le test de Welch (qui ne suppose pas l’égalité) est adapté.",
        "Variances comparables.",
    ))

    differe = f"La moyenne de « {variable} » diffère significativement selon « {groupe} »."
    ne_differe_pas = f"Pas de différence significative de « {variable} » selon « {groupe} »."

    if len(valeurs) == 2:
        a, b = valeurs
        welch = stats.ttest_ind(a, b, equal_var=False)
        ecart = np.sqrt(((len(a) - 1) * a.var(ddof=1) + (len(b) - 1) * b.var(ddof=1)) / (len(a) + len(b) - 2))
        d = (a.mean() - b.mean()) / ecart if ecart else np.nan
        mann = stats.mannwhitneyu(a, b)
        principal = _test(
            "t de Welch (comparaison de 2 moyennes)",
            "les deux groupes ont la même moyenne",
            f"t = {_nombre(welch.statistic, 2)} ; d de Cohen = {_nombre(d, 2)} (effet {_intensite(d, (0.2, 0.5, 0.8))})",
            welch.pvalue, alpha, differe, ne_differe_pas,
        )
        non_parametrique = _test(
            "Mann-Whitney (non paramétrique)",
            "les deux groupes ont la même distribution",
            f"U = {_nombre(mann.statistic, 1)}",
            mann.pvalue, alpha, differe, ne_differe_pas,
        )
    else:
        anova = stats.f_oneway(*valeurs)
        tout = pd.concat(valeurs)
        inter = sum(len(v) * (v.mean() - tout.mean()) ** 2 for v in valeurs)
        total = ((tout - tout.mean()) ** 2).sum()
        eta2 = inter / total if total else np.nan
        kruskal = stats.kruskal(*valeurs)
        principal = _test(
            f"ANOVA à un facteur ({len(valeurs)} groupes)",
            "tous les groupes ont la même moyenne",
            f"F = {_nombre(anova.statistic, 2)} ; η² = {_nombre(eta2, 3)} (effet {_intensite(eta2, (0.01, 0.06, 0.14))})",
            anova.pvalue, alpha, differe, ne_differe_pas,
        )
        non_parametrique = _test(
            "Kruskal-Wallis (non paramétrique)",
            "tous les groupes ont la même distribution",
            f"H = {_nombre(kruskal.statistic, 2)}",
            kruskal.pvalue, alpha, differe, ne_differe_pas,
        )

    retenu = principal if parametrique else non_parametrique
    tests += [principal, non_parametrique]

    def dessiner(ax):
        sns.boxplot(data=donnees, x=groupe, y=variable, ax=ax, color="#dfe4ff", showfliers=False)
        sns.stripplot(data=donnees, x=groupe, y=variable, ax=ax, color="#5267e8", alpha=0.6, size=4)
        ax.tick_params(axis="x", rotation=20)

    return {
        "conclusion": (
            f"Au seuil de {_pourcentage(alpha)}, d’après le test retenu ({retenu['nom']}, {retenu['p']}) : "
            + retenu["conclusion"]
        ),
        "tests": tests,
        "synthese": synthese,
        "graphique": _figure(f"« {variable} » selon « {groupe} »", dessiner),
    }


def _deux_numeriques(tableau, x, y, alpha):
    donnees = tableau[[x, y]].dropna()
    if len(donnees) < 3:
        raise ValueError("Il faut au moins 3 lignes complètes pour étudier une corrélation.")
    if donnees[x].nunique() < 2 or donnees[y].nunique() < 2:
        raise ValueError("Une des deux variables est constante : corrélation impossible.")

    pearson = stats.pearsonr(donnees[x], donnees[y])
    spearman = stats.spearmanr(donnees[x], donnees[y])
    regression = stats.linregress(donnees[x], donnees[y])
    ddl = len(donnees) - 2
    marge = stats.t.ppf(1 - alpha / 2, ddl) * regression.stderr if ddl > 0 else np.nan
    lie = f"« {x} » et « {y} » sont significativement liées."
    non_lie = f"Pas de lien significatif entre « {x} » et « {y} »."

    tests = [
        _test("Corrélation de Pearson (linéaire)", "aucune corrélation linéaire (r = 0)",
              f"r = {_nombre(pearson.statistic)} (lien {_intensite(pearson.statistic, (0.1, 0.3, 0.5))})",
              pearson.pvalue, alpha, lie, non_lie),
        _test("Corrélation de Spearman (rangs)", "aucune corrélation monotone (ρ = 0)",
              f"ρ = {_nombre(spearman.statistic)}", spearman.pvalue, alpha, lie, non_lie),
        _test("Régression linéaire : test de la pente", "la pente vaut 0",
              f"pente = {_nombre(regression.slope)} ; R² = {_nombre(regression.rvalue ** 2)}",
              regression.pvalue, alpha,
              f"« {x} » permet de prédire « {y} » (relation linéaire significative).",
              f"« {x} » ne permet pas de prédire « {y} » linéairement."),
    ]

    synthese = pd.DataFrame([
        ("Effectif (n)", len(donnees)),
        ("Équation", f"{y} = {_nombre(regression.slope)} × {x} + {_nombre(regression.intercept)}"),
        (f"IC {_pourcentage(1 - alpha)} de la pente",
         f"[{_nombre(regression.slope - marge)} ; {_nombre(regression.slope + marge)}]"),
        ("R² (part de variance expliquée)", _nombre(regression.rvalue ** 2)),
    ], columns=["Indicateur", "Valeur"])

    def dessiner(ax):
        sns.regplot(data=donnees, x=x, y=y, ax=ax, ci=round((1 - alpha) * 100),
                    color="#5267e8", scatter_kws={"alpha": 0.7})

    return {
        "conclusion": f"Au seuil de {_pourcentage(alpha)} (Pearson, {tests[0]['p']}) : " + tests[0]["conclusion"],
        "tests": tests,
        "synthese": synthese,
        "graphique": _figure(f"Relation entre « {x} » et « {y} »", dessiner),
    }


def _une_categorielle(tableau, variable, alpha):
    effectifs = tableau[variable].dropna().astype(str).value_counts().head(MAX_GROUPES)
    if len(effectifs) < 2:
        raise ValueError(f"« {variable} » n’a qu’une seule modalité : rien à tester.")

    khi2 = stats.chisquare(effectifs)
    test = _test(
        "Khi² d’adéquation (répartition uniforme)",
        "toutes les modalités sont aussi fréquentes",
        f"χ² = {_nombre(khi2.statistic, 2)} ; ddl = {len(effectifs) - 1}",
        khi2.pvalue, alpha,
        "Les modalités ne sont pas réparties de façon égale.",
        "La répartition est compatible avec une répartition égale.",
    )
    synthese = pd.DataFrame({
        variable: effectifs.index,
        "Effectif observé": effectifs.values,
        "Effectif attendu": _nombre(effectifs.sum() / len(effectifs), 1),
        "Proportion": [f"{v / effectifs.sum():.1%}" for v in effectifs.values],
    })

    def dessiner(ax):
        sns.barplot(x=effectifs.values, y=effectifs.index, ax=ax, color="#5267e8")
        ax.axvline(effectifs.sum() / len(effectifs), color="#17213a", linestyle="--", label="Attendu si uniforme")
        ax.legend()

    return {
        "conclusion": f"Au seuil de {_pourcentage(alpha)} ({test['p']}) : " + test["conclusion"],
        "tests": [test],
        "synthese": synthese,
        "graphique": _figure(f"Répartition de « {variable} »", dessiner),
    }


def _deux_categorielles(tableau, a, b, alpha):
    donnees = tableau[[a, b]].dropna().astype(str)
    for colonne in (a, b):
        donnees = donnees[donnees[colonne].isin(donnees[colonne].value_counts().head(MAX_GROUPES).index)]
    croisement = pd.crosstab(donnees[a], donnees[b])
    if croisement.shape[0] < 2 or croisement.shape[1] < 2:
        raise ValueError("Chaque variable doit avoir au moins deux modalités pour un test d’indépendance.")

    khi2 = stats.chi2_contingency(croisement)
    n = croisement.to_numpy().sum()
    v = np.sqrt(khi2.statistic / (n * (min(croisement.shape) - 1)))
    lie = f"« {a} » et « {b} » ne sont pas indépendantes."
    independant = f"Rien ne permet de dire que « {a} » et « {b} » sont liées."
    tests = [_test(
        "Khi² d’indépendance",
        "les deux variables sont indépendantes",
        f"χ² = {_nombre(khi2.statistic, 2)} ; ddl = {khi2.dof} ; V de Cramér = {_nombre(v, 2)} (lien {_intensite(v, (0.1, 0.3, 0.5))})",
        khi2.pvalue, alpha, lie, independant,
    )]

    faibles = (khi2.expected_freq < 5).mean()
    if croisement.shape == (2, 2):
        fisher = stats.fisher_exact(croisement)
        tests.append(_test(
            "Test exact de Fisher (tableau 2×2)", "les deux variables sont indépendantes",
            f"rapport de cotes = {_nombre(fisher.statistic, 2)}", fisher.pvalue, alpha, lie, independant,
        ))
    if faibles > 0.2:
        tests[0]["avertissement"] = (
            f"{faibles:.0%} des effectifs attendus sont inférieurs à 5 : le khi² est peu fiable, "
            "ajoutez des données ou regroupez des modalités."
        )

    retenu = tests[-1] if (faibles > 0.2 and len(tests) == 2) else tests[0]
    return {
        "conclusion": f"Au seuil de {_pourcentage(alpha)} ({retenu['nom']}, {retenu['p']}) : " + retenu["conclusion"],
        "tests": tests,
        "synthese": croisement.reset_index(),
        "graphique": _figure(
            f"Effectifs croisés de « {a} » et « {b} »",
            lambda ax: sns.heatmap(croisement, annot=True, fmt="g", cmap="Blues", ax=ax),
            taille=(8, 5),
        ),
    }


# ---------------------------------------------------------------- Point d'entrée

def _groupe_par_defaut(tableau, variable, numeriques, categories):
    """Choisit une seconde variable pertinente quand l'utilisateur n'en donne pas."""
    if variable in numeriques:
        for colonne in categories:
            if 2 <= tableau[colonne].nunique() <= MAX_GROUPES:
                return colonne
        autres = [c for c in numeriques if c != variable]
        return autres[0] if autres else None
    autres = [c for c in categories if c != variable]
    return autres[0] if autres else None


def statistique_inferentielle(tableau, variable=None, groupe=None, alpha=0.05):
    numeriques = _numeriques(tableau)
    categories = _categories(tableau)
    utilisables = numeriques + categories

    try:
        alpha = float(alpha)
    except (TypeError, ValueError):
        alpha = 0.05
    if alpha not in SEUILS:
        alpha = 0.05

    if variable not in utilisables:
        variable = (numeriques or categories or [None])[0]
    if variable is None:
        raise ValueError("Aucune colonne numérique ou catégorielle à tester.")

    if groupe == "":
        groupe = None  # « aucune » choisie explicitement
    elif groupe not in utilisables or groupe == variable:
        groupe = _groupe_par_defaut(tableau, variable, numeriques, categories)

    # Une variable catégorielle croisée avec une numérique : on compare la numérique par groupe.
    if variable in categories and groupe in numeriques:
        variable, groupe = groupe, variable

    if variable in numeriques:
        if groupe is None:
            resultat = _une_numerique(tableau, variable, alpha)
        elif groupe in numeriques:
            resultat = _deux_numeriques(tableau, variable, groupe, alpha)
        else:
            resultat = _numerique_par_groupe(tableau, variable, groupe, alpha)
    elif groupe is None:
        resultat = _une_categorielle(tableau, variable, alpha)
    else:
        resultat = _deux_categorielles(tableau, variable, groupe, alpha)

    synthese = resultat.pop("synthese").astype(str)
    resultat.update({
        "resultat_titre": "Statistique inférentielle",
        "tableau_colonnes": list(synthese.columns),
        "tableau_lignes": synthese.values.tolist(),
        "choix": {"variable": variable, "groupe": groupe or "", "alpha": alpha},
        "colonnes_testables": utilisables,
        "seuils": SEUILS,
    })
    return resultat
