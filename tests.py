import shutil
import tempfile

from django.contrib.auth import get_user_model
from django.core import mail
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import AnalysisHistory, Dataset


User = get_user_model()

CSV_VENTES = (
    "date,ville,produit,montant\n"
    "01/01/2026,Rabat,A,100\n"
    "02/01/2026,Casablanca,B,150\n"
    "03/01/2026,Rabat,B,120\n"
    "04/01/2026,Fès,A,90\n"
)

MEDIA_TEMP = tempfile.mkdtemp()


def messages_de(reponse):
    return [str(m) for m in reponse.context["messages"]]


@override_settings(MEDIA_ROOT=MEDIA_TEMP)
class AnalyseTests(TestCase):
    @classmethod
    def tearDownClass(cls):
        super().tearDownClass()
        shutil.rmtree(MEDIA_TEMP, ignore_errors=True)

    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "mdp-tres-solide-42")
        self.client.force_login(self.user)

    def analyser(self, type_analyse, **donnees):
        donnees["type_analyse"] = type_analyse
        return self.client.post(reverse("accueil"), donnees, follow=True)

    def url_detail(self, jeu, outil=None):
        url = reverse("detail_jeu", args=[jeu.pk])
        return f"{url}?outil={outil}" if outil else url

    def test_accueil_exige_connexion(self):
        self.client.logout()
        reponse = self.client.get(reverse("accueil"))
        self.assertEqual(reponse.status_code, 302)
        self.assertIn(reverse("login"), reponse.url)

    def test_saisie_manuelle_redirige_vers_le_resultat(self):
        reponse = self.analyser("descriptive", donnees=CSV_VENTES, nom_projet="Ventes")
        jeu = Dataset.objects.get()
        self.assertRedirects(reponse, self.url_detail(jeu, "descriptive"))
        self.assertTrue(reponse.context["graphique"])
        self.assertIn("Analyse terminée : Ventes (4 lignes, 4 colonnes).", messages_de(reponse))

        self.assertEqual((jeu.name, jeu.row_count, jeu.column_count), ("Ventes", 4, 4))
        self.assertEqual(jeu.columns.count(), 4)
        self.assertTrue(jeu.file.name.endswith(".csv"))
        self.assertEqual(AnalysisHistory.objects.get().tool, "descriptive")

    def test_tendances(self):
        reponse = self.analyser("trends", donnees=CSV_VENTES.replace(",", ";"), separateur=";")
        self.assertIn("montant", reponse.context["resultat_titre"])
        self.assertEqual(AnalysisHistory.objects.get().tool, "trends")

    def test_combinaisons(self):
        reponse = self.analyser("combinations", donnees=CSV_VENTES)
        # Les dates ne sont pas croisées : on croise ville et produit.
        self.assertEqual(reponse.context["resultat_titre"], "Croisement de « ville » et « produit »")

    def test_erreur_n_enregistre_rien_et_garde_la_saisie(self):
        reponse = self.analyser("trends", donnees="a,b\n1,2\n3,4\n")
        self.assertEqual(reponse.status_code, 200)
        self.assertIn("colonne de dates", messages_de(reponse)[0])
        self.assertContains(reponse, "1,2")
        self.assertFalse(Dataset.objects.exists())

    def test_import_fichier_csv(self):
        fichier = SimpleUploadedFile("ventes.csv", CSV_VENTES.encode("cp1252"))
        self.analyser("descriptive", fichier=fichier)
        jeu = Dataset.objects.get()
        self.assertEqual(jeu.name, "ventes")
        self.assertTrue(jeu.file.name.endswith(".csv"))

    def test_extension_refusee(self):
        reponse = self.analyser("descriptive", fichier=SimpleUploadedFile("notes.txt", b"a,b\n1,2\n"))
        self.assertIn("CSV ou Excel", messages_de(reponse)[0])

    def test_aucune_donnee(self):
        reponse = self.analyser("descriptive")
        self.assertIn("Saisis des données", messages_de(reponse)[0])

    def test_historique_ne_montre_que_mes_jeux(self):
        autre = User.objects.create_user("bob", "bob@example.com", "mdp-tres-solide-42")
        Dataset.objects.create(owner=autre, name="Jeu de Bob")
        mien = Dataset.objects.create(owner=self.user, name="Jeu d’Alice")

        reponse = self.client.get(reverse("historique"))
        self.assertContains(reponse, "Jeu d’Alice")
        self.assertContains(reponse, self.url_detail(mien))
        self.assertNotContains(reponse, "Jeu de Bob")

    def test_revoir_n_ajoute_pas_d_historique(self):
        self.analyser("descriptive", donnees=CSV_VENTES)
        jeu = Dataset.objects.get()
        reponse = self.client.get(self.url_detail(jeu, "combinations"))
        self.assertTrue(reponse.context["graphique"])
        self.assertEqual(AnalysisHistory.objects.count(), 1)

    def test_relancer_un_autre_outil(self):
        self.analyser("descriptive", donnees=CSV_VENTES)
        jeu = Dataset.objects.get()

        reponse = self.client.post(self.url_detail(jeu), {"outil": "trends"})
        self.assertRedirects(reponse, self.url_detail(jeu, "trends"))
        self.assertEqual(
            list(jeu.analysis_history.values_list("tool", flat=True)),
            ["trends", "descriptive"],
        )

    def test_relance_impossible_affiche_un_message(self):
        self.analyser("descriptive", donnees="a,b\n1,2\n3,4\n")
        jeu = Dataset.objects.get()
        reponse = self.client.post(self.url_detail(jeu), {"outil": "trends"}, follow=True)
        self.assertIn("colonne de dates", messages_de(reponse)[0])
        self.assertEqual(AnalysisHistory.objects.count(), 1)

    def test_ancien_jeu_sans_fichier_reconstruit_depuis_l_apercu(self):
        jeu = Dataset.objects.create(
            owner=self.user, name="Ancien", row_count=2, column_count=2,
            preview=[{"x": "1", "y": "2"}, {"x": "3", "y": "5"}],
        )
        reponse = self.client.get(self.url_detail(jeu, "descriptive"))
        self.assertTrue(reponse.context["graphique"])

    def test_jeu_incomplet_sans_fichier(self):
        jeu = Dataset.objects.create(
            owner=self.user, name="Gros", row_count=50, column_count=1, preview=[{"x": "1"}],
        )
        reponse = self.client.post(self.url_detail(jeu), {"outil": "descriptive"}, follow=True)
        self.assertIn("pas été conservées", messages_de(reponse)[0])
        self.assertFalse(AnalysisHistory.objects.exists())

    def test_detail_d_un_autre_utilisateur_interdit(self):
        autre = User.objects.create_user("bob", "bob@example.com", "mdp-tres-solide-42")
        url = self.url_detail(Dataset.objects.create(owner=autre, name="Jeu de Bob"))
        self.assertEqual(self.client.get(url).status_code, 404)
        self.assertEqual(self.client.post(url, {"outil": "trends"}).status_code, 404)


class NavigationTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "mdp-tres-solide-42")
        self.jeu = Dataset.objects.create(owner=self.user, name="Jeu")
        self.client.force_login(self.user)

    def test_menu_et_deconnexion_sur_toutes_les_pages(self):
        for url in (reverse("accueil"), reverse("historique"), reverse("detail_jeu", args=[self.jeu.pk])):
            with self.subTest(url=url):
                reponse = self.client.get(url)
                self.assertContains(reponse, 'class="sidebar"')
                self.assertContains(reponse, reverse("historique"))
                self.assertContains(reponse, reverse("logout"))
                self.assertContains(reponse, "analysis/app.css")

    def test_lien_actif(self):
        reponse = self.client.get(reverse("detail_jeu", args=[self.jeu.pk]))
        self.assertContains(reponse, f'nav-item active" href="{reverse("historique")}"')

    def test_liens_admin_reserves_au_staff(self):
        self.assertNotContains(self.client.get(reverse("accueil")), reverse("tableau_usage"))
        self.user.is_staff = True
        self.user.save()
        reponse = self.client.get(reverse("accueil"))
        for nom in ("tableau_usage", "gestion_utilisateurs", "gestion_jeux"):
            self.assertContains(reponse, reverse(nom))
        self.assertNotContains(reponse, reverse("admin:index"))

    def test_tableau_usage_reserve_au_staff(self):
        self.assertEqual(self.client.get(reverse("tableau_usage")).status_code, 302)
        self.user.is_staff = True
        self.user.save()
        self.assertContains(self.client.get(reverse("tableau_usage")), 'class="sidebar"')

    def test_deconnexion(self):
        reponse = self.client.post(reverse("logout"))
        self.assertRedirects(reponse, reverse("login"))


@override_settings(MEDIA_ROOT=MEDIA_TEMP)
class GestionTests(TestCase):
    def setUp(self):
        self.admin = User.objects.create_user("chef", "chef@example.com", "mdp-tres-solide-42", is_staff=True)
        self.bob = User.objects.create_user("bob", "bob@example.com", "mdp-tres-solide-42")
        self.jeu = Dataset.objects.create(owner=self.bob, name="Ventes de Bob")
        self.client.force_login(self.admin)

    def test_pages_reservees_aux_admins(self):
        self.client.force_login(self.bob)
        for nom in ("tableau_usage", "gestion_utilisateurs", "gestion_jeux"):
            with self.subTest(page=nom):
                reponse = self.client.get(reverse(nom))
                self.assertRedirects(reponse, f"{reverse('login')}?next={reverse(nom)}")

    def test_liste_et_recherche_des_utilisateurs(self):
        reponse = self.client.get(reverse("gestion_utilisateurs"), {"q": "bo"})
        self.assertContains(reponse, "bob@example.com")
        self.assertNotContains(reponse, "chef@example.com")

    def test_desactiver_et_nommer_admin(self):
        url = reverse("gestion_utilisateurs")
        self.client.post(url, {"utilisateur": self.bob.pk, "action": "actif"})
        self.client.post(url, {"utilisateur": self.bob.pk, "action": "admin"})
        self.bob.refresh_from_db()
        self.assertFalse(self.bob.is_active)
        self.assertTrue(self.bob.is_staff)

    def test_pas_d_action_sur_son_propre_compte(self):
        reponse = self.client.post(
            reverse("gestion_utilisateurs"),
            {"utilisateur": self.admin.pk, "action": "supprimer"},
            follow=True,
        )
        self.assertIn("propre compte", messages_de(reponse)[0])
        self.assertTrue(User.objects.filter(pk=self.admin.pk).exists())

    def test_supprimer_un_utilisateur(self):
        self.client.post(reverse("gestion_utilisateurs"), {"utilisateur": self.bob.pk, "action": "supprimer"})
        self.assertFalse(User.objects.filter(pk=self.bob.pk).exists())
        self.assertFalse(Dataset.objects.exists())

    def test_jeux_liste_suppression_et_export(self):
        url = reverse("gestion_jeux")
        self.assertContains(self.client.get(url), "Ventes de Bob")

        export = self.client.get(url, {"export": "csv"})
        self.assertEqual(export["Content-Type"], "text/csv; charset=utf-8")
        self.assertIn("Ventes de Bob;bob", export.content.decode("utf-8-sig"))

        self.client.post(url, {"jeu": self.jeu.pk})
        self.assertFalse(Dataset.objects.exists())


class ComptesTests(TestCase):
    def test_inscription_connecte_l_utilisateur(self):
        reponse = self.client.post(reverse("inscription"), {
            "username": "claire",
            "email": "Claire@Example.com",
            "password1": "mdp-tres-solide-42",
            "password2": "mdp-tres-solide-42",
        })
        self.assertRedirects(reponse, reverse("accueil"))
        self.assertEqual(User.objects.get().email, "claire@example.com")

    def test_email_deja_utilise(self):
        User.objects.create_user("x", "claire@example.com", "mdp-tres-solide-42")
        reponse = self.client.post(reverse("inscription"), {
            "username": "claire",
            "email": "CLAIRE@example.com",
            "password1": "mdp-tres-solide-42",
            "password2": "mdp-tres-solide-42",
        })
        self.assertContains(reponse, "déjà utilisée")

    def test_pages_de_compte_au_style_du_site(self):
        for nom in ("login", "inscription", "password_reset", "password_reset_done", "password_reset_complete"):
            with self.subTest(page=nom):
                reponse = self.client.get(reverse(nom))
                self.assertContains(reponse, "analysis/app.css")
                self.assertContains(reponse, 'class="auth"')

    def test_connexion_liens(self):
        reponse = self.client.get(reverse("login"))
        self.assertContains(reponse, reverse("password_reset"))
        self.assertContains(reponse, reverse("inscription"))

    def test_mot_de_passe_oublie_envoie_un_mail(self):
        User.objects.create_user("x", "x@example.com", "mdp-tres-solide-42")
        reponse = self.client.post(reverse("password_reset"), {"email": "x@example.com"})
        self.assertRedirects(reponse, reverse("password_reset_done"))
        self.assertEqual(len(mail.outbox), 1)


def donnees_enquete(n=60):
    """Jeu de test : revenu lié à l'âge et à la ville, sexe sans effet."""
    import numpy as np
    import pandas as pd

    rng = np.random.default_rng(1)
    df = pd.DataFrame({
        "ville": rng.choice(["Rabat", "Casa", "Fès"], n),
        "sexe": rng.choice(["F", "H"], n),
        "age": rng.integers(18, 60, n),
    })
    df["revenu"] = (2000 + df.age * 80 + np.where(df.ville == "Casa", 1500, 0) + rng.normal(0, 800, n)).round()
    df["achat"] = np.where(df.revenu > 5000, "oui", "non")
    return df


class InferenceServiceTests(TestCase):
    """Vérifie le choix du test et ses conclusions, sans passer par le site."""

    def analyser(self, **options):
        from .services import analyser_tableau
        return analyser_tableau(donnees_enquete(), "inferential", options)

    def noms(self, resultat):
        return [t["nom"] for t in resultat["tests"]]

    def test_anova_si_3_groupes(self):
        r = self.analyser(variable="revenu", groupe="ville")
        self.assertIn("ANOVA à un facteur (3 groupes)", self.noms(r))
        self.assertIn("Kruskal-Wallis (non paramétrique)", self.noms(r))
        self.assertIn("diffère significativement", r["conclusion"])

    def test_welch_si_2_groupes(self):
        r = self.analyser(variable="revenu", groupe="sexe")
        self.assertIn("t de Welch (comparaison de 2 moyennes)", self.noms(r))
        self.assertIn("Pas de différence significative", r["conclusion"])

    def test_correlation_entre_deux_numeriques(self):
        r = self.analyser(variable="revenu", groupe="age")
        self.assertEqual(self.noms(r)[0], "Corrélation de Pearson (linéaire)")
        self.assertIn("significativement liées", r["conclusion"])

    def test_khi2_entre_deux_categorielles(self):
        r = self.analyser(variable="achat", groupe="ville")
        self.assertEqual(self.noms(r)[0], "Khi² d’indépendance")
        self.assertIn("ne sont pas indépendantes", r["conclusion"])

    def test_fisher_en_2x2(self):
        r = self.analyser(variable="achat", groupe="sexe")
        self.assertIn("Test exact de Fisher (tableau 2×2)", self.noms(r))

    def test_un_echantillon_intervalle_de_confiance(self):
        r = self.analyser(variable="revenu", groupe="")
        self.assertIn("se situe entre", r["conclusion"])
        self.assertTrue(any(ligne[0].startswith("IC 95") for ligne in r["tableau_lignes"]))

    def test_seuil_et_variables_retenus(self):
        r = self.analyser(variable="ville", groupe="revenu", alpha="0.01")
        # Catégorielle × numérique : on compare la numérique par groupe.
        self.assertEqual(r["choix"], {"variable": "revenu", "groupe": "ville", "alpha": 0.01})
        self.assertIn("Au seuil de 1 %", r["conclusion"])

    def test_valeurs_inconnues_remplacees_par_defaut(self):
        r = self.analyser(variable="inexistante", groupe="autre", alpha="0.5")
        self.assertEqual(r["choix"]["alpha"], 0.05)
        self.assertEqual(r["choix"]["variable"], "age")

    def test_p_valeur_conforme_a_scipy(self):
        from scipy import stats
        df = donnees_enquete()
        attendu = stats.f_oneway(*[g["revenu"] for _, g in df.groupby("ville")]).pvalue
        r = self.analyser(variable="revenu", groupe="ville")
        anova = next(t for t in r["tests"] if t["nom"].startswith("ANOVA"))
        self.assertEqual(anova["p"], "p < 0.001" if attendu < 0.001 else f"p = {attendu:.3f}")


@override_settings(MEDIA_ROOT=MEDIA_TEMP)
class InferenceVueTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "mdp-tres-solide-42")
        self.client.force_login(self.user)
        csv = donnees_enquete().to_csv(index=False)
        self.client.post(reverse("accueil"), {"donnees": csv, "type_analyse": "inferential"})
        self.jeu = Dataset.objects.get()
        self.url = reverse("detail_jeu", args=[self.jeu.pk])

    def test_depuis_l_accueil_avec_choix_automatique(self):
        analyse = AnalysisHistory.objects.get()
        self.assertEqual(analyse.tool, "inferential")
        self.assertEqual(analyse.parameters["variable"], "age")
        self.assertIn("Statistique inférentielle (age × ville)", analyse.libelle)

    def test_formulaire_de_parametres_et_cartes_de_tests(self):
        reponse = self.client.get(self.url, {"outil": "inferential", "variable": "revenu", "groupe": "ville"})
        self.assertContains(reponse, "Paramètres du test")
        self.assertContains(reponse, 'value="0.05" selected')
        self.assertContains(reponse, "ANOVA à un facteur")
        self.assertContains(reponse, 'class="test significatif"')

    def test_lancer_un_test_l_enregistre_avec_ses_parametres(self):
        reponse = self.client.post(self.url, {
            "outil": "inferential", "variable": "achat", "groupe": "ville", "alpha": "0.01",
        })
        analyse = AnalysisHistory.objects.first()
        self.assertEqual(analyse.parameters["groupe"], "ville")
        self.assertEqual(analyse.parameters["alpha"], 0.01)
        self.assertRedirects(reponse, f"{self.url}?{analyse.requete}")

        reponse = self.client.get(reverse("historique"))
        self.assertContains(reponse, analyse.requete.replace("&", "&amp;"))


class AlgebreServiceTests(TestCase):
    def setUp(self):
        import numpy as np
        import pandas as pd

        rng = np.random.default_rng(7)
        x1 = rng.normal(0, 1, 80)
        x2 = rng.normal(0, 1, 80)
        self.np, self.pd = np, pd
        self.tableau = pd.DataFrame({
            "x1": x1, "x2": x2,
            "y": 3 + 2 * x1 - 0.5 * x2 + rng.normal(0, 0.1, 80),
            "ville": rng.choice(["Rabat", "Fès"], 80),
        })

    def analyser(self, tableau=None, variable=None):
        from .algebre import algebre_lineaire
        return algebre_lineaire(self.tableau if tableau is None else tableau, variable)

    def test_regression_retrouve_les_coefficients(self):
        resultat = self.analyser(variable="y")
        lignes = {ligne[0]: float(ligne[1]) for ligne in resultat["blocs"][4]["lignes"]}
        self.assertAlmostEqual(lignes["Constante"], 3, delta=0.05)
        self.assertAlmostEqual(lignes["x1"], 2, delta=0.05)
        self.assertAlmostEqual(lignes["x2"], -0.5, delta=0.05)
        self.assertEqual(resultat["choix"], {"variable": "y"})
        self.assertNotIn("ville", resultat["colonnes_numeriques"])

    def test_valeurs_propres_egales_a_celles_de_numpy(self):
        resultat = self.analyser()
        attendues = sorted(self.np.linalg.eigvalsh(self.tableau[["x1", "x2", "y"]].corr().to_numpy()), reverse=True)
        obtenues = [float(ligne[1]) for ligne in resultat["blocs"][2]["lignes"]]
        for a, o in zip(attendues, obtenues):
            self.assertAlmostEqual(a, o, places=3)
        self.assertEqual(resultat["blocs"][2]["lignes"][-1][3], "100.0 %")

    def test_colonne_redondante_detectee(self):
        tableau = self.tableau.assign(x3=self.tableau.x1 + self.tableau.x2)
        resultat = self.analyser(tableau)
        self.assertIn("presque singulière", resultat["blocs"][1]["note"])
        self.assertIn("Rang", resultat["blocs"][1]["lignes"][1][0])
        self.assertEqual(resultat["blocs"][1]["lignes"][1][1], "3 sur 4")

    def test_une_seule_colonne_numerique_refusee(self):
        with self.assertRaisesMessage(ValueError, "au moins deux colonnes numériques"):
            self.analyser(self.tableau[["x1", "ville"]])


@override_settings(MEDIA_ROOT=MEDIA_TEMP)
class AlgebreVueTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("alice", "alice@example.com", "mdp-tres-solide-42")
        self.client.force_login(self.user)
        csv = donnees_enquete().to_csv(index=False)
        self.client.post(reverse("accueil"), {"donnees": csv, "type_analyse": "algebra"})
        self.jeu = Dataset.objects.get()
        self.url = reverse("detail_jeu", args=[self.jeu.pk])

    def test_depuis_l_accueil(self):
        analyse = AnalysisHistory.objects.get()
        self.assertEqual(analyse.tool, "algebra")
        self.assertEqual(analyse.libelle, "Algèbre linéaire (age)")

    def test_page_resultat(self):
        reponse = self.client.get(self.url, {"outil": "algebra", "variable": "revenu"})
        self.assertContains(reponse, "Variable à expliquer")
        self.assertContains(reponse, "Matrice des corrélations R")
        self.assertContains(reponse, "Valeurs propres")
        self.assertContains(reponse, "Régression multiple de « revenu »")
        self.assertContains(reponse, '<option value="revenu" selected>')

    def test_recalcul_enregistre_la_variable(self):
        reponse = self.client.post(self.url, {"outil": "algebra", "variable": "revenu"})
        analyse = AnalysisHistory.objects.first()
        self.assertEqual(analyse.parameters["variable"], "revenu")
        self.assertRedirects(reponse, f"{self.url}?{analyse.requete}")
