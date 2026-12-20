"""GenerateurQuiz — génère des QCM ciblés sur un CV et une offre d'emploi."""

from __future__ import annotations

from datetime import datetime
from typing import Dict, List, Tuple
from sqlalchemy.orm import Session

from app.models.analyse import Analyse
from app.models.competence import Competence, OffreCompetence
from app.models.cv import CV
from app.models.offre import OffreEmploi
from app.models.quiz import QuizQuestion, QuizSession
from app.services.analyseur_offre import AnalyseurOffre
from app.services.extracteur_competences import ExtracteurCompetences
from app.services.llm_client import LLMClient


# Banque de questions techniques et transversales alignée sur le référentiel SmartHire AI.
# Format : (difficulte, categorie, enonce, [4 options], bonne_reponse_index, explication)
_QUESTION_BANK: Dict[str, List[Tuple[str, str, str, List[str], int, str]]] = {
    "python": [
        (
            "debutant",
            "technique",
            "En Python, quelle structure de données garantit l'unicité des éléments et une recherche en O(1) en moyenne ?",
            ["list", "tuple", "set", "deque"],
            2,
            "Un ensemble (`set`) utilise une table de hachage, garantit l'unicité des valeurs et offre un test d'appartenance en O(1) en moyenne.",
        ),
        (
            "intermediaire",
            "technique",
            "À quoi sert le mot-clé `yield` dans une fonction Python ?",
            [
                "À forcer l'exécution asynchrone sur un thread séparé",
                "À transformer la fonction en générateur produisant les valeurs à la demande",
                "À libérer immédiatement le Global Interpreter Lock (GIL)",
                "À mettre en cache automatiquement les résultats de la fonction",
            ],
            1,
            "`yield` suspend l'état de la fonction entre chaque itération, ce qui économise la mémoire sur de grands flux de données.",
        ),
        (
            "avance",
            "technique",
            "Dans une application FastAPI ou Python asynchrone, pourquoi faut-il éviter d'appeler `time.sleep()` directement dans une route `async def` ?",
            [
                "Parce que `time.sleep()` lève une RuntimeError en Python 3.11+",
                "Parce qu'il bloque la boucle d'événements (`event loop`) pour toutes les requêtes concurrentes",
                "Parce qu'il consomme 100 % du disque temporaire",
                "Parce qu'il empêche Pydantic de valider les schémas de réponse",
            ],
            1,
            "`time.sleep()` est bloquant ; dans une coroutine `async def`, il faut utiliser `await asyncio.sleep()` pour ne pas figer l'event loop.",
        ),
    ],
    "sql": [
        (
            "debutant",
            "technique",
            "Quelle clause SQL permet de filtrer des groupes après une agrégation (`GROUP BY`) ?",
            ["WHERE", "HAVING", "ORDER BY", "DISTINCT"],
            1,
            "`WHERE` filtre les lignes avant regroupement, tandis que `HAVING` filtre les groupes résultant du `GROUP BY`.",
        ),
        (
            "intermediaire",
            "technique",
            "Quelle différence principale sépare un `INNER JOIN` d'un `LEFT JOIN` ?",
            [
                "`LEFT JOIN` conserve toutes les lignes de la table de gauche même sans correspondance à droite",
                "`INNER JOIN` est réservé uniquement aux clés primaires auto-incrémentées",
                "`LEFT JOIN` trie automatiquement les résultats par clé étrangère",
                "Il n'y a aucune différence si les deux tables ont un index",
            ],
            0,
            "`LEFT JOIN` préserve toutes les lignes de la table de gauche et complète par `NULL` les colonnes de droite sans correspondance.",
        ),
        (
            "avance",
            "technique",
            "À quoi sert un index composite `(utilisateur_id, date_creation)` sur une table volumineuse ?",
            [
                "À chiffrer les colonnes pour la conformité RGPD",
                "À accélérer les requêtes filtrant sur `utilisateur_id` (et triant/filtrant sur `date_creation`)",
                "À empêcher toute suppression en cascade",
                "À convertir automatiquement la table en base NoSQL",
            ],
            1,
            "Un index B-tree composite suit l'ordre gauche-droite des colonnes : il optimise les recherches sur le préfixe `utilisateur_id` combiné à `date_creation`.",
        ),
    ],
    "fastapi": [
        (
            "debutant",
            "technique",
            "Quel composant est utilisé par FastAPI pour valider et sérialiser les données d'entrée et de sortie ?",
            ["Jinja2", "Pydantic", "Marshmallow uniquement", "Werkzeug"],
            1,
            "FastAPI s'appuie sur Pydantic pour la validation de type, la sérialisation JSON et la génération du schéma OpenAPI.",
        ),
        (
            "intermediaire",
            "technique",
            "À quoi sert `Depends(...)` dans un endpoint FastAPI ?",
            [
                "À compiler les templates HTML du frontend",
                "À injecter des dépendances réutilisables (session DB, utilisateur authentifié, permissions)",
                "À redémarrer le serveur Uvicorn après chaque requête",
                "À exécuter des migrations SQL automatiquement",
            ],
            1,
            "L'injection de dépendances via `Depends` permet de factoriser la gestion de session SQLAlchemy (`get_db`) et le contrôle d'accès JWT.",
        ),
    ],
    "machine learning": [
        (
            "debutant",
            "technique",
            "Pourquoi sépare-t-on un jeu de données en ensembles d'entraînement et de test (train/test split) ?",
            [
                "Pour réduire la taille du fichier CSV sur disque",
                "Pour évaluer la capacité de généralisation du modèle sur des données jamais vues",
                "Pour supprimer les valeurs manquantes automatiquement",
                "Pour éviter d'utiliser une fonction de perte",
            ],
            1,
            "L'ensemble de test mesure les performances réelles hors apprentissage afin de détecter le surapprentissage (overfitting).",
        ),
        (
            "intermediaire",
            "technique",
            "Dans un problème de classification fortement déséquilibré (ex. 2 % de positifs), quelle métrique est la plus trompeuse si elle est utilisée seule ?",
            ["F1-score", "Rappel (Recall)", "Exactitude globale (Accuracy)", "PR-AUC"],
            2,
            "Un modèle prédisant toujours la classe majoritaire obtiendrait 98 % d'accuracy tout en ratant 100 % des cas positifs.",
        ),
        (
            "avance",
            "technique",
            "Quelle erreur méthodologique provoque une fuite de données (`data leakage`) ?",
            [
                "Utiliser une validation croisée stratifiée",
                "Calculer la normalisation (`StandardScaler.fit`) sur tout le dataset avant le découpage train/test",
                "Fixer `random_state` pour la reproductibilité",
                "Appliquer une régularisation L2",
            ],
            1,
            "Adapter un préprocesseur sur l'ensemble complet expose des statistiques du jeu de test pendant l'entraînement.",
        ),
    ],
    "deep learning": [
        (
            "intermediaire",
            "technique",
            "Quel est le rôle principal d'une couche `Dropout` pendant l'entraînement d'un réseau de neurones ?",
            [
                "Accélérer le chargement des images depuis le disque",
                "Désactiver aléatoirement des neurones pour réduire le surapprentissage",
                "Remplacer la rétropropagation du gradient",
                "Convertir les poids en nombres entiers 8 bits",
            ],
            1,
            "Le `Dropout` force le réseau à ne pas dépendre d'un sous-ensemble figé de neurones, ce qui améliore la généralisation.",
        ),
        (
            "avance",
            "technique",
            "Quel mécanisme distingue fondamentalement une architecture Transformer d'un RNN classique ?",
            [
                "L'absence de toute multiplication matricielle",
                "L'auto-attention (`self-attention`) permettant de modéliser les dépendances en parallèle",
                "L'obligation d'utiliser un arbre de décision par token",
                "La suppression de l'encodage positionnel",
            ],
            1,
            "L'auto-attention relie directement chaque token à tous les autres sans traitement séquentiel récurrent.",
        ),
    ],
    "data science": [
        (
            "debutant",
            "technique",
            "Dans une analyse exploratoire, quel indicateur est le plus robuste face aux valeurs extrêmes (outliers) ?",
            ["La moyenne arithmétique", "La médiane", "L'étendue (max - min)", "La somme totale"],
            1,
            "La médiane dépend uniquement du rang central des observations, contrairement à la moyenne qui est tirée par les outliers.",
        ),
        (
            "intermediaire",
            "technique",
            "Quel coefficient mesure la monotonie entre deux classements (par exemple scores humains vs scores IA) sans supposer de relation linéaire ?",
            ["Corrélation de Spearman", "Variance intra-classe", "Erreur quadratique moyenne", "Entropie croisée"],
            0,
            "La corrélation de rang de Spearman (ρ) évalue si l'ordre des classements est préservé.",
        ),
    ],
    "docker": [
        (
            "debutant",
            "technique",
            "Quelle instruction d'un `Dockerfile` définit la commande exécutée par défaut au démarrage du conteneur ?",
            ["COPY", "RUN", "CMD", "ENV"],
            2,
            "`RUN` s'exécute pendant le build de l'image, alors que `CMD` définit la commande lancée au démarrage du conteneur.",
        ),
        (
            "intermediaire",
            "technique",
            "Dans Docker Compose, pourquoi utilise-t-on un `volume` nommé pour PostgreSQL ?",
            [
                "Pour exposer automatiquement le port 80 sur Internet",
                "Pour conserver les données de la base même après suppression ou recréation du conteneur",
                "Pour compiler Python plus rapidement",
                "Pour remplacer le fichier `.env`",
            ],
            1,
            "Un volume Docker persiste les fichiers de la base en dehors du cycle de vie éphémère du conteneur.",
        ),
    ],
    "kubernetes": [
        (
            "intermediaire",
            "technique",
            "Quel objet Kubernetes garantit qu'un nombre défini de réplicas d'un Pod reste en fonctionnement ?",
            ["ConfigMap", "Deployment", "Ingress", "Secret"],
            1,
            "Un `Deployment` gère un `ReplicaSet` pour maintenir le nombre souhaité de Pods et orchestrer les mises à jour progressives.",
        ),
    ],
    "git": [
        (
            "debutant",
            "technique",
            "Quelle commande permet de créer une nouvelle branche et de basculer immédiatement dessus ?",
            ["git merge -b feature", "git checkout -b feature", "git init feature", "git pull --branch feature"],
            1,
            "`git checkout -b <nom>` (ou `git switch -c <nom>`) crée la branche et la rend active.",
        ),
        (
            "intermediaire",
            "technique",
            "Quelle est la différence majeure entre `git fetch` et `git pull` ?",
            [
                "`git fetch` télécharge les commits distants sans modifier la branche locale courante, contrairement à `git pull`",
                "`git pull` supprime l'historique local",
                "`git fetch` pousse vos commits sur GitHub",
                "Il n'y a aucune différence",
            ],
            0,
            "`git fetch` met à jour les références distantes en sécurité pour inspection avant fusion, alors que `git pull` enchaîne `fetch` + `merge`/`rebase`.",
        ),
    ],
    "rest api": [
        (
            "debutant",
            "technique",
            "Quel code HTTP est le plus approprié après la création réussie d'une ressource via `POST` ?",
            ["200 OK uniquement", "201 Created", "301 Moved Permanently", "422 Unprocessable Entity"],
            1,
            "Le statut `201 Created` indique explicitement qu'une nouvelle ressource a été créée côté serveur.",
        ),
        (
            "intermediaire",
            "technique",
            "Quelle propriété caractérise une méthode HTTP idempotente comme `PUT` ou `DELETE` ?",
            [
                "Elle ne nécessite jamais d'authentification",
                "Répéter la même requête plusieurs fois produit le même état final côté serveur",
                "Elle s'exécute uniquement en WebSocket",
                "Elle ne peut jamais retourner de corps JSON",
            ],
            1,
            "L'idempotence garantit que des appels répétés à l'identique n'accumulent pas d'effets secondaires supplémentaires.",
        ),
    ],
    "ci/cd": [
        (
            "intermediaire",
            "technique",
            "Quel est l'intérêt principal d'exécuter `pytest` automatiquement dans un pipeline CI à chaque Pull Request ?",
            [
                "Éviter d'écrire des migrations de base de données",
                "Détecter les régressions avant la fusion sur la branche principale",
                "Remplacer la revue de code humaine",
                "Augmenter la taille du dépôt Git",
            ],
            1,
            "L'intégration continue valide chaque modification de manière reproductible avant qu'elle n'atteigne la branche principale.",
        ),
    ],
    "scikit-learn": [
        (
            "intermediaire",
            "technique",
            "Pourquoi encapsuler les transformations et le modèle dans un `Pipeline` scikit-learn ?",
            [
                "Pour éviter les fuites de données lors de la validation croisée et simplifier le déploiement",
                "Pour convertir automatiquement un modèle en serveur REST",
                "Pour entraîner sur GPU sans PyTorch",
                "Pour supprimer le besoin de labels en supervisé",
            ],
            0,
            "Le `Pipeline` applique `.fit_transform()` uniquement sur les plis d'entraînement et `.transform()` sur la validation.",
        ),
    ],
    "spacy": [
        (
            "intermediaire",
            "technique",
            "Dans spaCy, que contient un objet `Doc` produit par `nlp(texte)` ?",
            [
                "Une simple chaîne de caractères brute sans métadonnées",
                "Une séquence de `Token` enrichie d'annotations (lemmes, POS, entités nommées)",
                "Uniquement la liste des mots vides supprimés",
                "Une image PNG du texte",
            ],
            1,
            "Un `Doc` spaCy structure le texte en tokens et spans tout en conservant les annotations linguistiques du pipeline.",
        ),
    ],
    "pytorch": [
        (
            "intermediaire",
            "technique",
            "Avant de calculer de nouveaux gradients dans une boucle d'entraînement PyTorch, que faut-il appeler ?",
            ["model.eval()", "optimizer.zero_grad()", "torch.no_grad()", "loss.item()"],
            1,
            "PyTorch accumule les gradients par défaut ; `optimizer.zero_grad()` les remet à zéro avant chaque `loss.backward()`.",
        ),
    ],
    "tensorflow": [
        (
            "intermediaire",
            "technique",
            "Dans TensorFlow/Keras, quelle méthode configure la fonction de perte, l'optimiseur et les métriques avant `.fit()` ?",
            ["model.summary()", "model.compile()", "model.predict()", "model.save()"],
            1,
            "`model.compile()` associe l'optimiseur, la loss et les métriques au graphe d'entraînement du modèle.",
        ),
    ],
    "react": [
        (
            "intermediaire",
            "technique",
            "À quoi sert le tableau de dépendances passé en second argument de `useEffect(..., [deps])` en React ?",
            [
                "À définir le style CSS du composant",
                "À contrôler quand l'effet doit être ré-exécuté selon l'évolution des valeurs listées",
                "À exporter le composant vers FastAPI",
                "À désactiver le Virtual DOM",
            ],
            1,
            "React ne relance l'effet que si au moins une des dépendances du tableau a changé entre deux rendus.",
        ),
    ],
    "node.js": [
        (
            "intermediaire",
            "technique",
            "Pourquoi Node.js gère-t-il efficacement de nombreuses connexions I/O concurrentes malgré un thread JS principal unique ?",
            [
                "Grâce à une boucle d'événements non bloquante (libuv) qui délègue les opérations d'E/S",
                "Parce qu'il compile tout en C++ synchrone",
                "Parce qu'il lance une machine virtuelle par requête HTTP",
                "Parce qu'il ne supporte pas le réseau TCP",
            ],
            0,
            "L'architecture événementielle asynchrone évite d'immobiliser un thread par socket en attente d'E/S.",
        ),
    ],
    "aws": [
        (
            "intermediaire",
            "technique",
            "Quel service AWS est dédié au stockage d'objets (fichiers PDF, datasets, sauvegardes) ?",
            ["Amazon EC2", "Amazon S3", "Amazon VPC", "AWS IAM"],
            1,
            "Amazon S3 (Simple Storage Service) fournit un stockage objet durable et scalable.",
        ),
    ],
    "azure": [
        (
            "intermediaire",
            "technique",
            "Quel rôle joue Azure Key Vault dans une architecture cloud ?",
            [
                "Gérer de manière sécurisée les secrets, clés et certificats",
                "Exécuter des requêtes SQL analytiques",
                "Servir des pages statiques CDN",
                "Remplacer Docker Hub",
            ],
            0,
            "Azure Key Vault centralise et sécurise les secrets et clés d'API sans les stocker en clair dans le code.",
        ),
    ],
    "gcp": [
        (
            "intermediaire",
            "technique",
            "Quel service Google Cloud permet d'exécuter des conteneurs HTTP sans gérer de serveurs ni de cluster Kubernetes complet ?",
            ["Cloud Run", "Cloud DNS", "BigQuery", "Cloud Armor"],
            0,
            "Cloud Run déploie des conteneurs stateless avec mise à l'échelle automatique (y compris jusqu'à zéro).",
        ),
    ],
    "linux": [
        (
            "debutant",
            "technique",
            "Que signifie la permission `chmod 750 script.sh` sous Linux ?",
            [
                "Lecture seule pour tout le monde",
                "Tout (rwx) pour le propriétaire, lecture+exécution (r-x) pour le groupe, aucun droit pour les autres",
                "Exécution réservée à l'utilisateur `nobody`",
                "Suppression automatique après exécution",
            ],
            1,
            "`7` = rwx (4+2+1), `5` = r-x (4+0+1), `0` = ---.",
        ),
    ],
    "power bi": [
        (
            "intermediaire",
            "technique",
            "Dans Power BI, quel langage sert à définir des mesures dynamiques et indicateurs calculés ?",
            ["DAX", "YAML", "GraphQL", "Bash"],
            0,
            "DAX (Data Analysis Expressions) permet de créer des mesures agrégées sensibles au contexte de filtre.",
        ),
    ],
    "agile": [
        (
            "debutant",
            "transversale",
            "Dans Scrum, quel est l'objectif principal d'une rétrospective de sprint ?",
            [
                "Estimer le budget annuel de l'entreprise",
                "Analyser le fonctionnement de l'équipe et décider d'actions concrètes d'amélioration pour le prochain sprint",
                "Présenter uniquement la démo produit aux clients externes",
                "Remplacer le Product Backlog",
            ],
            1,
            "La rétrospective vise l'amélioration continue des pratiques, outils et interactions de l'équipe.",
        ),
    ],
    "gestion de projet": [
        (
            "intermediaire",
            "transversale",
            "Face à une dérive de délai sur une fonctionnalité critique, quelle est la meilleure première action en gestion de projet ?",
            [
                "Attendre la fin du projet pour prévenir les parties prenantes",
                "Évaluer l'impact sur le chemin critique, proposer des options (re-priorisation/scope) et communiquer tôt",
                "Supprimer tous les tests automatisés",
                "Ajouter des fonctionnalités non demandées",
            ],
            1,
            "Une communication transparente accompagnée de scénarios de mitigation préserve la prévisibilité.",
        ),
    ],
    "communication": [
        (
            "debutant",
            "transversale",
            "Comment présenter efficacement un écart technique face à un interlocuteur métier ?",
            [
                "Utiliser uniquement du jargon bas niveau sans lien avec le besoin",
                "Relier l'impact technique au besoin utilisateur, aux délais et aux options possibles",
                "Éviter d'expliquer les risques",
                "Envoyer des logs bruts de 500 lignes sans synthèse",
            ],
            1,
            "Adapter son discours à l'auditoire facilite la prise de décision commune.",
        ),
    ],
    "résolution de problèmes": [
        (
            "intermediaire",
            "transversale",
            "Devant un bug intermittent en production, quelle démarche est la plus rigoureuse ?",
            [
                "Modifier plusieurs fichiers au hasard en production",
                "Reproduire le contexte (logs/métriques), isoler la cause racine, vérifier par un test puis corriger",
                "Redémarrer la base de données toutes les heures sans investigation",
                "Ignorer l'incident s'il ne touche qu'un utilisateur",
            ],
            1,
            "Isoler la cause racine et verrouiller par un test évite les récidives.",
        ),
    ],
}


class GenerateurQuiz:
    """Génère et évalue un quiz personnalisé à partir d'un CV et d'une offre."""

    def __init__(self):
        self.extracteur_cv = ExtracteurCompetences()
        self.analyseur_offre = AnalyseurOffre()
        self.llm = LLMClient()

    def generer(
        self,
        cv: CV,
        offre: OffreEmploi,
        db: Session,
        *,
        utilisateur_id: int,
        nb_questions: int = 6,
        difficulte: str = "adaptatif",
    ) -> QuizSession:
        """Construit une QuizSession et ses QuizQuestion en base sans commiter."""
        # 1. Récupérer compétences du CV et de l'offre
        comps_cv = list(cv.competences) if cv.competences else []
        if not comps_cv and cv.texte_brut:
            comps_cv = self.extracteur_cv.extraire_depuis_texte(cv.texte_brut, db)
        noms_cv = {c.nom.lower() for c in comps_cv}

        offres_comps = (
            db.query(OffreCompetence)
            .filter(OffreCompetence.offre_id == offre.id)
            .all()
        )
        if not offres_comps and offre.texte_brut:
            extraites = self.analyseur_offre.extraire_competences_avec_statut(
                offre.texte_brut, db
            )
            comps_offre = [(comp, obl) for comp, obl in extraites]
        else:
            comps_offre = []
            for oc in offres_comps:
                comp = db.query(Competence).filter(Competence.id == oc.competence_id).first()
                if comp:
                    comps_offre.append((comp, oc.obligatoire))

        # 2. Utiliser une éventuelle analyse existante pour affiner le statut CV
        statuts_analyse: Dict[str, str] = {}
        derniere_analyse = (
            db.query(Analyse)
            .filter(
                Analyse.cv_id == cv.id,
                Analyse.offre_id == offre.id,
                Analyse.utilisateur_id == utilisateur_id,
            )
            .order_by(Analyse.date_analyse.desc())
            .first()
        )
        if derniere_analyse:
            for d in derniere_analyse.details:
                if d.competence:
                    statut_map = {
                        "non detectee": "manquante",
                        "partielle": "partielle",
                        "presente": "acquise",
                    }
                    statuts_analyse[d.competence.nom.lower()] = statut_map.get(
                        d.statut, "offre"
                    )

        # 3. Prioriser les compétences : manquantes obligatoires > partielles > manquantes souhaitées > acquises
        cibles: List[Tuple[Competence, str, bool]] = []
        vus_noms = set()
        for comp, obligatoire in comps_offre:
            key = comp.nom.lower()
            if key in vus_noms:
                continue
            vus_noms.add(key)
            if key in statuts_analyse:
                statut_cv = statuts_analyse[key]
            elif key in noms_cv:
                statut_cv = "acquise"
            else:
                statut_cv = "manquante"
            cibles.append((comp, statut_cv, obligatoire))

        priorite_ordre = {"manquante": 0, "partielle": 1, "acquise": 2, "offre": 3}
        cibles.sort(
            key=lambda item: (
                priorite_ordre.get(item[1], 4),
                0 if item[2] else 1,
                item[0].nom.lower(),
            )
        )

        # Compléter avec les compétences du CV si l'offre en a peu
        for comp in comps_cv:
            if comp.nom.lower() not in vus_noms:
                vus_noms.add(comp.nom.lower())
                cibles.append((comp, "acquise", False))

        # 4. Sélectionner les questions (LLM génératif si configuré, sinon banque + dynamique)
        questions_generees: List[QuizQuestion] = []
        enonces_vus = set()

        if self.llm.est_configure():
            cibles_llm = [
                {
                    "nom": comp.nom,
                    "statut_cv": statut_cv,
                    "obligatoire": obligatoire,
                }
                for comp, statut_cv, obligatoire in cibles
            ]
            items_llm = self.llm.generer_quiz(
                cv_texte=cv.texte_brut or "",
                offre_titre=offre.titre,
                offre_texte=offre.texte_brut or "",
                cibles=cibles_llm,
                nb_questions=nb_questions,
                difficulte=difficulte,
            )
            if items_llm:
                for item in items_llm:
                    if item["enonce"] in enonces_vus:
                        continue
                    enonces_vus.add(item["enonce"])
                    questions_generees.append(
                        QuizQuestion(
                            ordre=len(questions_generees) + 1,
                            competence_nom=item["competence_nom"],
                            statut_cv=item["statut_cv"],
                            categorie=item["categorie"],
                            difficulte=item["difficulte"],
                            enonce=item["enonce"],
                            options=item["options"],
                            bonne_reponse_index=item["bonne_reponse_index"],
                            explication=item["explication"],
                        )
                    )

        def _ajouter_depuis_banque(comp: Competence, statut_cv: str, obligatoire: bool) -> bool:
            key = comp.nom.lower()
            candidats = _QUESTION_BANK.get(key, [])
            if not candidats:
                return False

            # Filtrer par difficulté demandée si non adaptatif
            if difficulte != "adaptatif":
                filtres = [q for q in candidats if q[0] == difficulte]
                if filtres:
                    candidats = filtres
            else:
                # Adaptatif : compétences manquantes -> niveau débutant/intermédiaire, acquises -> intermédiaire/avancé
                cible_diff = "debutant" if statut_cv == "manquante" else "avance"
                filtres = [q for q in candidats if q[0] == cible_diff]
                if filtres:
                    candidats = filtres + [q for q in candidats if q[0] != cible_diff]

            for diff_q, cat_q, enonce_q, opts_q, idx_ok, expl_q in candidats:
                if enonce_q in enonces_vus:
                    continue
                enonces_vus.add(enonce_q)
                contexte = (
                    f"[Cible offre : {offre.titre}] "
                    if statut_cv == "manquante"
                    else f"[Validation CV × Offre] "
                )
                questions_generees.append(
                    QuizQuestion(
                        ordre=len(questions_generees) + 1,
                        competence_nom=comp.nom,
                        statut_cv=statut_cv,
                        categorie=cat_q,
                        difficulte=diff_q,
                        enonce=f"{contexte}{enonce_q}",
                        options=list(opts_q),
                        bonne_reponse_index=idx_ok,
                        explication=expl_q,
                    )
                )
                return True
            return False

        # Premier passage : une question par compétence ciblée
        for comp, statut_cv, obligatoire in cibles:
            if len(questions_generees) >= nb_questions:
                break
            _ajouter_depuis_banque(comp, statut_cv, obligatoire)

        # Deuxième passage : questions supplémentaires dans la banque pour ces compétences
        if len(questions_generees) < nb_questions:
            for comp, statut_cv, obligatoire in cibles:
                while len(questions_generees) < nb_questions:
                    ajoute = _ajouter_depuis_banque(comp, statut_cv, obligatoire)
                    if not ajoute:
                        break

        # Troisième passage : questions contextuelles dynamiques pour compétences hors-banque ou exigences de l'offre
        exigences = self.analyseur_offre.extraire_exigences(offre.texte_brut or "")
        for comp, statut_cv, obligatoire in cibles:
            if len(questions_generees) >= nb_questions:
                break
            q_dyn = self._construire_question_dynamique(
                comp=comp,
                statut_cv=statut_cv,
                obligatoire=obligatoire,
                offre=offre,
                difficulte=difficulte,
                enonces_vus=enonces_vus,
                ordre=len(questions_generees) + 1,
            )
            if q_dyn is not None:
                questions_generees.append(q_dyn)

        # Quatrième passage : fallback sur les exigences de l'offre / préparation entretien
        idx_exigence = 0
        while len(questions_generees) < nb_questions:
            exigence = (
                exigences[idx_exigence]
                if idx_exigence < len(exigences)
                else f"Maîtriser les missions principales du poste « {offre.titre} »"
            )
            idx_exigence += 1
            enonce = (
                f"[Mise en situation — {offre.titre}] Face à l'exigence suivante de l'offre : "
                f"« {exigence} », quelle démarche met le mieux en valeur votre CV ({cv.nom_fichier}) ?"
            )
            if enonce in enonces_vus:
                enonce = f"{enonce} (Scénario #{len(questions_generees) + 1})"
            enonces_vus.add(enonce)
            questions_generees.append(
                QuizQuestion(
                    ordre=len(questions_generees) + 1,
                    competence_nom="Adéquation Poste",
                    statut_cv="offre",
                    categorie="mise_en_situation",
                    difficulte="intermediaire" if difficulte == "adaptatif" else difficulte,
                    enonce=enonce,
                    options=[
                        "Relier un projet concret du CV avec des résultats chiffrés et les outils attendus",
                        "Répéter mot pour mot l'intitulé de l'offre sans exemple vérifiable",
                        "Éviter d'aborder le sujet si tous les outils ne figurent pas dans le CV",
                        "Présenter uniquement des objectifs théoriques sans contexte d'exécution",
                    ],
                    bonne_reponse_index=0,
                    explication=(
                        "Les recruteurs attendent une preuve concrète issue de votre parcours "
                        "(contexte, action, résultat) reliée directement au besoin du poste."
                    ),
                )
            )

        quiz = QuizSession(
            utilisateur_id=utilisateur_id,
            cv_id=cv.id,
            offre_id=offre.id,
            titre=f"Quiz {offre.titre} — {cv.nom_fichier}",
            difficulte=difficulte,
            nb_questions=len(questions_generees),
            nb_bonnes_reponses=0,
            statut="en_cours",
        )
        db.add(quiz)
        db.flush()

        for q in questions_generees:
            q.quiz_id = quiz.id
            db.add(q)

        return quiz

    def _construire_question_dynamique(
        self,
        *,
        comp: Competence,
        statut_cv: str,
        obligatoire: bool,
        offre: OffreEmploi,
        difficulte: str,
        enonces_vus: set,
        ordre: int,
    ) -> QuizQuestion | None:
        niveau = "intermediaire" if difficulte == "adaptatif" else difficulte
        synonymes = ", ".join((comp.synonymes or [])[:3])
        mention_syn = f" (également liée à {synonymes})" if synonymes else ""

        if statut_cv == "manquante":
            enonce = (
                f"[Écart détecté — {comp.nom}] L'offre « {offre.titre} » demande « {comp.nom} »{mention_syn}, "
                f"compétence non détectée dans votre CV. Quelle approche est la plus pertinente pour préparer le poste ?"
            )
            options = [
                f"Préparer une démonstration pratique rapide et identifier les compétences transférables vers {comp.nom}",
                f"Affirmer maîtriser {comp.nom} en production depuis 5 ans sans exemple concret",
                f"Ignorer {comp.nom} car seule la présentation générale du CV compte",
                f"Remplacer {comp.nom} par une compétence sans rapport lors de l'entretien",
            ]
            bonne = 0
            explication = (
                f"« {comp.nom} » est attendue pour ce poste ({'critère obligatoire' if obligatoire else 'atout apprécié'}). "
                f"Montrer une montée en compétence ciblée et vos acquis transférables rassure le recruteur."
            )
        else:
            enonce = (
                f"[Validation CV — {comp.nom}] Votre CV mentionne « {comp.nom} »{mention_syn} pour le poste "
                f"« {offre.titre} ». Comment prouver au mieux ce niveau en test technique ou entretien ?"
            )
            options = [
                f"Citer uniquement le nom « {comp.nom} » sans préciser le contexte ni les résultats",
                f"Décrire un cas réel où vous avez appliqué {comp.nom}, les choix effectués et l'impact mesuré",
                f"Lire la définition théorique de {comp.nom} sans lien avec vos expériences",
                f"Déléguer la question aux ressources humaines",
            ]
            bonne = 1
            explication = (
                f"Une compétence présente sur le CV doit être étayée par un exemple précis d'utilisation de « {comp.nom} »."
            )

        if enonce in enonces_vus:
            return None
        enonces_vus.add(enonce)
        return QuizQuestion(
            ordre=ordre,
            competence_nom=comp.nom,
            statut_cv=statut_cv,
            categorie=comp.categorie or "technique",
            difficulte=niveau,
            enonce=enonce,
            options=options,
            bonne_reponse_index=bonne,
            explication=explication,
        )

    def evaluer(self, quiz: QuizSession, reponses_map: Dict[int, int]) -> QuizSession:
        """Corrige les réponses soumises et génère le bilan du quiz."""
        nb_bonnes = 0
        lacunes: List[str] = []
        points_forts: List[str] = []

        for question in quiz.questions:
            if question.id in reponses_map:
                choix = reponses_map[question.id]
                question.reponse_utilisateur_index = choix
                question.est_correcte = choix == question.bonne_reponse_index
            elif question.reponse_utilisateur_index is None:
                question.est_correcte = False

            if question.est_correcte:
                nb_bonnes += 1
                if question.competence_nom and question.competence_nom not in points_forts:
                    points_forts.append(question.competence_nom)
            else:
                if question.competence_nom and question.competence_nom not in lacunes:
                    lacunes.append(question.competence_nom)

        total = len(quiz.questions)
        score = round((100.0 * nb_bonnes / total), 1) if total else 0.0
        quiz.nb_bonnes_reponses = nb_bonnes
        quiz.score = score
        quiz.statut = "termine"
        quiz.date_completion = datetime.utcnow()

        if score >= 80:
            verdict = "Très bonne maîtrise des compétences attendues par l'offre."
        elif score >= 50:
            verdict = "Base solide, mais certains points clés de l'offre méritent une révision."
        else:
            verdict = "Préparation ciblée recommandée avant l'entretien sur ce poste."

        resume_parts = [verdict]
        if points_forts:
            resume_parts.append(f"Points validés : {', '.join(points_forts[:5])}.")
        if lacunes:
            resume_parts.append(f"À renforcer en priorité : {', '.join(lacunes[:5])}.")
        quiz.resume_feedback = " ".join(resume_parts)
        return quiz
