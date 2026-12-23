from urllib.parse import urlencode

from django.conf import settings
from django.db import models


class Dataset(models.Model):
    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="datasets",
    )
    name = models.CharField(max_length=150)
    file = models.FileField(
        upload_to="datasets/%Y/%m/%d/",
        blank=True,
    )
    row_count = models.PositiveIntegerField(default=0)
    column_count = models.PositiveIntegerField(default=0)
    preview = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return self.name


class DatasetColumn(models.Model):
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.CASCADE,
        related_name="columns",
    )
    position = models.PositiveIntegerField()
    name = models.CharField(max_length=150)
    data_type = models.CharField(max_length=50, blank=True)

    class Meta:
        ordering = ["position"]

    def __str__(self):
        return f"{self.name} - {self.dataset.name}"


class AnalysisHistory(models.Model):
    TOOL_CHOICES = [
        ("descriptive", "Statistiques descriptives"),
        ("trends", "Tendances"),
        ("combinations", "Analyse combinatoire"),
        ("inferential", "Statistique inférentielle"),
        ("algebra", "Algèbre linéaire"),
    ]

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="analysis_history",
    )
    dataset = models.ForeignKey(
        Dataset,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="analysis_history",
    )
    tool = models.CharField(max_length=30, choices=TOOL_CHOICES)
    parameters = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.get_tool_display()} — {self.owner}"

    @property
    def requete(self):
        """Paramètres d'URL pour revoir exactement cette analyse."""
        params = {"outil": self.tool}
        for cle in ("variable", "groupe", "alpha"):
            if cle in self.parameters:
                params[cle] = self.parameters[cle]
        return urlencode(params)

    @property
    def libelle(self):
        variables = [v for v in (self.parameters.get("variable"), self.parameters.get("groupe")) if v]
        if not variables:
            return self.get_tool_display()
        return f"{self.get_tool_display()} ({' × '.join(variables)})"