"""Algèbre linéaire appliquée aux données : le tableau vu comme une matrice.

Les colonnes numériques forment une matrice X (n lignes × p colonnes). On calcule :

1. La matrice des corrélations R (p × p) : rang, déterminant, conditionnement.
   Un déterminant proche de 0 signale des colonnes presque redondantes.
2. Sa décomposition en valeurs et vecteurs propres, R = V Λ Vᵀ : c'est
   l'analyse en composantes principales (ACP). Chaque valeur propre mesure
   la part de l'information portée par une composante.
3. Une régression linéaire multiple par moindres carrés : β = (XᵀX)⁻¹ Xᵀy,
   calculée avec numpy.linalg.lstsq, avec R² et erreurs standard.
"""
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy import stats

from .graphiques import _image, _numeriques

MAX_COLONNES = 12


def _n(valeur, decimales=3):
    if valeur is None or not np.isfinite(valeur):
        return "—"
    return f"{valeur:.{decimales}f}"


def _g(valeur):
    """4 chiffres significatifs : lisible quelle que soit l'unité de la colonne."""
    return "—" if not np.isfinite(valeur) else f"{valeur:.4g}"


def _bloc(titre, tableau, note=""):
    tableau = tableau.astype(str)
    return {
        "titre": titre,
        "note": note,
        "colonnes": list(tableau.columns),
        "lignes": tableau.values.tolist(),
    }


def _matrice(tableau):
    colonnes = _numeriques(tableau)
    # Une colonne constante n'apporte rien et rendrait R singulière.
    colonnes = [c for c in colonnes if tableau[c].nunique(dropna=True) > 1][:MAX_COLONNES]
    if len(colonnes) < 2:
        raise ValueError("L’algèbre linéaire demande au moins deux colonnes numériques non constantes.")
    donnees = tableau[colonnes].dropna()
    if len(donnees) < len(colonnes) + 2:
        raise ValueError("Pas assez de lignes complètes pour calculer la matrice des corrélations.")
    return colonnes, donnees.to_numpy(dtype=float)


def _correlations(colonnes, X):
    Z = (X - X.mean(axis=0)) / X.std(axis=0, ddof=1)
    R = Z.T @ Z / (len(X) - 1)
    rang = int(np.linalg.matrix_rank(R))
    determinant = float(np.linalg.det(R))
    conditionnement = float(np.linalg.cond(R))
    matrice = pd.DataFrame([[_n(v) for v in ligne] for ligne in R], columns=colonnes)
    matrice.insert(0, "", colonnes)
    proprietes = pd.DataFrame(
        [
            ["Dimension", f"{len(colonnes)} × {len(colonnes)}"],
            ["Rang", f"{rang} sur {len(colonnes)}"],
            ["Déterminant", _n(determinant, 4)],
            ["Conditionnement", _n(conditionnement, 1)],
        ],
        columns=["Propriété", "Valeur"],
    )
    if rang < len(colonnes) or conditionnement > 1000:
        note = "Matrice presque singulière : certaines colonnes sont (quasi) des combinaisons linéaires des autres."
    else:
        note = "Matrice inversible et bien conditionnée : aucune colonne n’est redondante."
    return Z, R, matrice, proprietes, note


def _acp(colonnes, Z, R):
    valeurs, vecteurs = np.linalg.eigh(R)
    ordre = np.argsort(valeurs)[::-1]
    valeurs, vecteurs = valeurs[ordre], vecteurs[:, ordre]
    # Signe conventionnel : la plus grande coordonnée de chaque vecteur est positive.
    signes = np.sign(vecteurs[np.abs(vecteurs).argmax(axis=0), range(len(valeurs))])
    vecteurs = vecteurs * np.where(signes == 0, 1, signes)

    part = valeurs / valeurs.sum() * 100
    noms = [f"CP{i + 1}" for i in range(len(valeurs))]
    tableau_valeurs = pd.DataFrame({
        "Composante": noms,
        "Valeur propre λ": [_n(v) for v in valeurs],
        "Variance expliquée": [f"{p:.1f} %" for p in part],
        "Cumul": [f"{c:.1f} %" for c in np.cumsum(part)],
    })
    k = min(3, len(valeurs))
    tableau_vecteurs = pd.DataFrame([[_n(v) for v in ligne] for ligne in vecteurs[:, :k]], columns=noms[:k])
    tableau_vecteurs.insert(0, "Variable", colonnes)
    scores = Z @ vecteurs[:, :2]
    return valeurs, vecteurs, part, scores, tableau_valeurs, tableau_vecteurs


def _regression(colonnes, X, cible):
    j = colonnes.index(cible)
    y = X[:, j]
    explicatives = [c for c in colonnes if c != cible]
    A = np.column_stack([np.ones(len(X)), np.delete(X, j, axis=1)])
    n, p = A.shape
    if n <= p:
        raise ValueError("Pas assez de lignes pour la régression multiple.")

    beta, _, rang, _ = np.linalg.lstsq(A, y, rcond=None)
    residus = y - A @ beta
    sce = float(residus @ residus)
    sct = float(((y - y.mean()) ** 2).sum())
    r2 = 1 - sce / sct if sct else float("nan")
    r2_ajuste = 1 - (1 - r2) * (n - 1) / (n - p)
    sigma2 = sce / (n - p)

    if rang == p:
        erreurs = np.sqrt(np.diag(sigma2 * np.linalg.inv(A.T @ A)))
        t = beta / erreurs
        pvaleurs = 2 * stats.t.sf(np.abs(t), n - p)
    else:
        erreurs = t = pvaleurs = np.full(p, np.nan)

    coefficients = pd.DataFrame({
        "Terme": ["Constante"] + explicatives,
        "Coefficient β": [_g(b) for b in beta],
        "Erreur standard": [_g(e) for e in erreurs],
        "t": [_n(v, 2) for v in t],
        "p-valeur": ["—" if not np.isfinite(v) else ("< 0.001" if v < 0.001 else f"{v:.3f}") for v in pvaleurs],
    })
    equation = f"{cible} ≈ {beta[0]:.4g}" + "".join(
        f" {'+' if b >= 0 else '−'} {abs(b):.4g} × {nom}" for b, nom in zip(beta[1:], explicatives)
    )
    note = (
        f"{equation}. R² = {r2:.3f} (R² ajusté = {r2_ajuste:.3f}) : le modèle explique "
        f"{r2 * 100:.1f} % de la variance de « {cible} ». Erreur résiduelle σ = {np.sqrt(sigma2):.3f}, n = {n}."
    )
    return coefficients, note, r2


def _graphique(colonnes, valeurs, vecteurs, part, scores):
    fig, (gauche, droite) = plt.subplots(1, 2, figsize=(11, 4.5))
    noms = [f"CP{i + 1}" for i in range(len(valeurs))]
    gauche.bar(noms, valeurs, color="#4c72b0")
    gauche.plot(noms, valeurs, color="#dd8452", marker="o")
    gauche.axhline(1, color="#999999", linestyle="--", linewidth=1)
    gauche.set_title("Valeurs propres (éboulis)")
    gauche.set_ylabel("Valeur propre λ")

    droite.scatter(scores[:, 0], scores[:, 1], s=14, alpha=0.5, color="#4c72b0")
    echelle = np.abs(scores).max() * 0.9
    for i, nom in enumerate(colonnes):
        x, y = vecteurs[i, 0] * echelle, vecteurs[i, 1] * echelle
        droite.arrow(0, 0, x, y, color="#c44e52", width=0.01 * echelle, length_includes_head=True)
        droite.annotate(nom, (x, y), color="#c44e52", fontsize=9, ha="center", va="bottom")
    droite.axhline(0, color="#cccccc", linewidth=1)
    droite.axvline(0, color="#cccccc", linewidth=1)
    droite.set_xlabel(f"CP1 ({part[0]:.1f} %)")
    droite.set_ylabel(f"CP2 ({part[1]:.1f} %)")
    droite.set_title("Plan factoriel : lignes et variables")
    fig.tight_layout()
    return _image(fig)


def algebre_lineaire(tableau, variable=None):
    colonnes, X = _matrice(tableau)
    cible = variable if variable in colonnes else colonnes[0]

    Z, R, matrice, proprietes, note_r = _correlations(colonnes, X)
    valeurs, vecteurs, part, scores, tableau_valeurs, tableau_vecteurs = _acp(colonnes, Z, R)
    coefficients, note_reg, r2 = _regression(colonnes, X, cible)

    k = int(np.searchsorted(np.cumsum(part), 80) + 1)
    conclusion = (
        f"Matrice de {len(X)} lignes × {len(colonnes)} colonnes numériques. "
        f"La première composante principale porte {part[0]:.1f} % de l’information ; "
        f"{min(k, len(part))} composante(s) suffisent pour en garder 80 %. "
        f"La régression de « {cible} » sur les autres colonnes atteint R² = {r2:.3f}."
    )
    return {
        "resultat_titre": "Algèbre linéaire",
        "conclusion": conclusion,
        "graphique": _graphique(colonnes, valeurs, vecteurs, part, scores),
        "blocs": [
            _bloc("Matrice des corrélations R", matrice, "R = ZᵀZ / (n − 1), où Z est la matrice centrée réduite."),
            _bloc("Propriétés de la matrice", proprietes, note_r),
            _bloc("Valeurs propres (R = V Λ Vᵀ)", tableau_valeurs,
                  "Règle de Kaiser : on retient les composantes dont λ > 1."),
            _bloc("Vecteurs propres (coefficients des composantes)", tableau_vecteurs,
                  "Chaque composante est une combinaison linéaire des variables centrées réduites."),
            _bloc(f"Régression multiple de « {cible} » (moindres carrés)", coefficients, note_reg),
        ],
        "choix": {"variable": cible},
        "colonnes_numeriques": colonnes,
    }
