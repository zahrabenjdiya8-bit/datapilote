from urllib.parse import urlencode

from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.decorators import login_required
from django.core.files.base import ContentFile
from django.db import transaction
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse

from .forms import InscriptionForm
from .models import AnalysisHistory, Dataset, DatasetColumn
from .services import analyser_tableau, charger_jeu, charger_tableau

OUTILS = dict(AnalysisHistory.TOOL_CHOICES)
DESCRIPTIONS = {
    "descriptive": "Résumé, moyennes et valeurs manquantes",
    "trends": "Évolution d’une valeur dans le temps",
    "combinations": "Relations entre variables et catégories",
    "inferential": "Tests d’hypothèse, intervalles de confiance, p-valeurs",
    "algebra": "Matrices, valeurs propres (ACP), régression multiple",
}


def url_resultat(jeu, outil, choix=None):
    return f"{reverse('detail_jeu', args=[jeu.pk])}?{urlencode({'outil': outil, **(choix or {})})}"


def options_inference(donnees):
    """Variables et seuil choisis (inférence, algèbre) ; groupe absent = choix automatique."""
    return {cle: donnees.get(cle) for cle in ("variable", "groupe", "alpha") if cle in donnees}


def enregistrer_jeu(utilisateur, nom, tableau, fichier):
    with transaction.atomic():
        jeu = Dataset.objects.create(
            owner=utilisateur,
            name=nom[:150],
            # La saisie manuelle est aussi conservée en fichier
            # pour pouvoir relancer une analyse plus tard.
            file=fichier or ContentFile(
                tableau.to_csv(index=False).encode("utf-8"),
                name="saisie_manuelle.csv",
            ),
            row_count=len(tableau),
            column_count=len(tableau.columns),
            preview=tableau.head(10).fillna("").astype(str).to_dict(orient="records"),
        )
        DatasetColumn.objects.bulk_create(
            DatasetColumn(
                dataset=jeu,
                position=position,
                name=colonne[:150],
                data_type=str(tableau[colonne].dtype)[:50],
            )
            for position, colonne in enumerate(tableau.columns)
        )
    return jeu


@login_required
def accueil(request):
    saisie = {"type_analyse": "descriptive"}

    if request.method == "POST":
        saisie = request.POST
        outil = saisie.get("type_analyse")
        fichier = request.FILES.get("fichier")

        try:
            if outil not in OUTILS:
                raise ValueError("Choisis un type d’analyse.")

            tableau, nom_par_defaut = charger_tableau(
                fichier,
                saisie.get("donnees", "").strip(),
                saisie.get("separateur", ","),
            )
            # On vérifie que l'analyse fonctionne avant d'enregistrer quoi que ce soit.
            choix = analyser_tableau(tableau, outil).get("choix", {})
        except Exception as exception:
            messages.error(request, f"Analyse impossible : {exception}")
        else:
            nom = saisie.get("nom_projet", "").strip() or nom_par_defaut
            jeu = enregistrer_jeu(request.user, nom, tableau, fichier)
            AnalysisHistory.objects.create(
                owner=request.user,
                dataset=jeu,
                tool=outil,
                parameters={"source": "fichier" if fichier else "saisie manuelle", **choix},
            )
            messages.success(
                request,
                f"Analyse terminée : {jeu.name} "
                f"({jeu.row_count} lignes, {jeu.column_count} colonnes).",
            )
            return redirect(url_resultat(jeu, outil, choix))

    outils = [(cle, libelle, DESCRIPTIONS[cle]) for cle, libelle in OUTILS.items()]
    return render(request, "analysis/index.html", {"saisie": saisie, "outils": outils})


@login_required
def historique(request):
    jeux = Dataset.objects.filter(owner=request.user).prefetch_related("analysis_history")
    return render(request, "analysis/historique.html", {"jeux": jeux})


@login_required
def detail_jeu(request, pk):
    jeu = get_object_or_404(Dataset, pk=pk, owner=request.user)
    contexte = {"jeu": jeu, "analyses": jeu.analysis_history.all(), "outils": OUTILS.items()}

    if request.method == "POST":
        outil = request.POST.get("outil")
        if outil not in OUTILS:
            return redirect("detail_jeu", pk=jeu.pk)
        try:
            resultat = analyser_tableau(charger_jeu(jeu), outil, options_inference(request.POST))
        except Exception as exception:
            messages.error(request, f"Analyse impossible : {exception}")
            return redirect("detail_jeu", pk=jeu.pk)

        choix = resultat.get("choix", {})
        AnalysisHistory.objects.create(
            owner=request.user,
            dataset=jeu,
            tool=outil,
            parameters={"source": "relance depuis l’historique", **choix},
        )
        return redirect(url_resultat(jeu, outil, choix))

    outil = request.GET.get("outil")
    if outil in OUTILS:
        contexte["outil_choisi"] = outil
        try:
            contexte.update(analyser_tableau(charger_jeu(jeu), outil, options_inference(request.GET)))
        except Exception as exception:
            messages.error(request, f"Analyse impossible : {exception}")

    return render(request, "analysis/detail.html", contexte)


def inscription(request):
    if request.user.is_authenticated:
        return redirect("accueil")

    form = InscriptionForm(request.POST or None)
    if form.is_valid():
        login(request, form.save())
        return redirect("accueil")

    return render(request, "registration/inscription.html", {"form": form})
