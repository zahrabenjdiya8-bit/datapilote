"""Administration intégrée au site (remplace l'admin Django pour l'usage courant)."""
import csv

from django.contrib import messages
from django.contrib.auth import get_user_model
from django.contrib.auth.decorators import user_passes_test
from django.db.models import Count, Q
from django.db.models.functions import TruncDate
from django.http import HttpResponse
from django.shortcuts import get_object_or_404, redirect, render

from .models import AnalysisHistory, Dataset

User = get_user_model()

admin_requis = user_passes_test(lambda u: u.is_active and u.is_staff, login_url="login")


@admin_requis
def tableau_usage(request):
    noms_outils = dict(AnalysisHistory.TOOL_CHOICES)
    contexte = {
        "nombre_utilisateurs": User.objects.count(),
        "nombre_jeux": Dataset.objects.count(),
        "nombre_analyses": AnalysisHistory.objects.count(),
        "analyses_par_jour": (
            AnalysisHistory.objects.annotate(jour=TruncDate("created_at"))
            .values("jour").annotate(total=Count("id")).order_by("-jour")[:30]
        ),
        "outils_utilises": [
            {"nom": noms_outils.get(ligne["tool"], ligne["tool"]), "total": ligne["total"]}
            for ligne in AnalysisHistory.objects.values("tool")
            .annotate(total=Count("id")).order_by("-total")
        ],
    }
    return render(request, "gestion/tableau_usage.html", contexte)


@admin_requis
def gestion_utilisateurs(request):
    if request.method == "POST":
        utilisateur = get_object_or_404(User, pk=request.POST.get("utilisateur"))
        action = request.POST.get("action")

        if utilisateur == request.user:
            messages.error(request, "Vous ne pouvez pas modifier votre propre compte ici.")
        elif action == "actif":
            utilisateur.is_active = not utilisateur.is_active
            utilisateur.save(update_fields=["is_active"])
            etat = "réactivé" if utilisateur.is_active else "désactivé"
            messages.success(request, f"Compte « {utilisateur} » {etat}.")
        elif action == "admin":
            utilisateur.is_staff = not utilisateur.is_staff
            utilisateur.is_superuser = utilisateur.is_staff and utilisateur.is_superuser
            utilisateur.save(update_fields=["is_staff", "is_superuser"])
            etat = "est maintenant administrateur" if utilisateur.is_staff else "n’est plus administrateur"
            messages.success(request, f"« {utilisateur} » {etat}.")
        elif action == "supprimer":
            for jeu in utilisateur.datasets.all():
                jeu.file.delete(save=False)
            utilisateur.delete()
            messages.success(request, f"Compte « {utilisateur} » supprimé avec ses données.")

        return redirect("gestion_utilisateurs")

    recherche = request.GET.get("q", "").strip()
    utilisateurs = User.objects.annotate(
        nombre_jeux=Count("datasets", distinct=True),
        nombre_analyses=Count("analysis_history", distinct=True),
    ).order_by("username")
    if recherche:
        utilisateurs = utilisateurs.filter(Q(username__icontains=recherche) | Q(email__icontains=recherche))

    return render(request, "gestion/utilisateurs.html", {"utilisateurs": utilisateurs, "recherche": recherche})


@admin_requis
def gestion_jeux(request):
    if request.method == "POST":
        jeu = get_object_or_404(Dataset, pk=request.POST.get("jeu"))
        jeu.file.delete(save=False)
        jeu.delete()
        messages.success(request, f"Jeu « {jeu.name} » supprimé.")
        return redirect("gestion_jeux")

    recherche = request.GET.get("q", "").strip()
    jeux = Dataset.objects.select_related("owner").annotate(nombre_analyses=Count("analysis_history"))
    if recherche:
        jeux = jeux.filter(Q(name__icontains=recherche) | Q(owner__username__icontains=recherche))

    if request.GET.get("export") == "csv":
        return exporter_csv(jeux)

    return render(request, "gestion/jeux.html", {"jeux": jeux, "recherche": recherche})


def exporter_csv(jeux):
    reponse = HttpResponse(content_type="text/csv; charset=utf-8")
    reponse["Content-Disposition"] = 'attachment; filename="jeux_de_donnees.csv"'
    reponse.write("﻿")  # pour qu'Excel lise bien les accents
    writer = csv.writer(reponse, delimiter=";")
    writer.writerow(["ID", "Nom", "Propriétaire", "Lignes", "Colonnes", "Analyses", "Importé le"])
    for jeu in jeux:
        writer.writerow([
            jeu.id, jeu.name, jeu.owner.username, jeu.row_count, jeu.column_count,
            jeu.nombre_analyses, jeu.created_at.strftime("%d/%m/%Y %H:%M"),
        ])
    return reponse
