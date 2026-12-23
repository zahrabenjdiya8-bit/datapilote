import csv
import json

from django.contrib import admin
from django.http import HttpResponse
from django.utils.html import format_html

from .models import AnalysisHistory, Dataset, DatasetColumn


class DatasetColumnInline(admin.TabularInline):
    model = DatasetColumn
    extra = 0
    can_delete = False
    readonly_fields = ("position", "name", "data_type")

    def has_add_permission(self, request, obj=None):
        return False


@admin.action(description="Exporter la sélection en CSV")
def exporter_selection_csv(modeladmin, request, queryset):
    response = HttpResponse(content_type="text/csv; charset=utf-8")
    response["Content-Disposition"] = (
        'attachment; filename="jeux_de_donnees.csv"'
    )
    response.write("\ufeff")

    writer = csv.writer(response)
    writer.writerow([
        "ID",
        "Nom",
        "Propriétaire",
        "Nombre de lignes",
        "Nombre de colonnes",
        "Date de création",
        "Aperçu",
    ])

    for jeu in queryset.select_related("owner"):
        writer.writerow([
            jeu.id,
            jeu.name,
            jeu.owner.username,
            jeu.row_count,
            jeu.column_count,
            jeu.created_at,
            json.dumps(jeu.preview, ensure_ascii=False),
        ])

    return response


@admin.register(Dataset)
class DatasetAdmin(admin.ModelAdmin):
    list_display = (
        "name",
        "owner",
        "row_count",
        "column_count",
        "created_at",
    )
    list_filter = ("created_at",)
    search_fields = ("name", "owner__username", "owner__email")
    readonly_fields = ("created_at", "preview_readonly")
    inlines = (DatasetColumnInline,)
    actions = (exporter_selection_csv,)

    @admin.display(description="Aperçu des premières lignes")
    def preview_readonly(self, obj):
        if not obj or not obj.preview:
            return "Aucun aperçu disponible."

        texte = "\n".join(
            " | ".join(f"{colonne} : {valeur}" for colonne, valeur in ligne.items())
            for ligne in obj.preview
        )
        return format_html(
            '<pre style="white-space:pre-wrap;max-width:900px">{}</pre>',
            texte,
        )


@admin.register(AnalysisHistory)
class AnalysisHistoryAdmin(admin.ModelAdmin):
    list_display = ("dataset", "owner", "tool", "created_at")
    list_filter = ("tool", "created_at")
    search_fields = ("dataset__name", "owner__username", "owner__email")
    readonly_fields = ("owner", "dataset", "tool", "parameters", "created_at")