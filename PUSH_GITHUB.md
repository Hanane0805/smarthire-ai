# 🚀 Comment pousser SmartHire AI sur GitHub

Ce guide vous accompagne pour pousser le projet initialisé localement vers GitHub.

## 1. Créer le dépôt sur GitHub

1. Aller sur https://github.com/new
2. **Repository name** : `smarthire-ai`
3. **Description** : Système intelligent de correspondance CV–offre d'emploi
4. Visibilité : **Private** (recommandé pour un projet scolaire)
5. ⚠️ **NE PAS cocher** « Add a README », « .gitignore » ou « license »
   (le projet a déjà son README et son .gitignore)
6. Cliquer sur **Create repository**

## 2. Connecter le dépôt local au dépôt distant

```bash
cd /home/z/my-project/smarthire-ai

# Remplacer VOTRE-USER par votre nom d'utilisateur GitHub
git remote add origin https://github.com/VOTRE-USER/smarthire-ai.git

# Vérifier
git remote -v
```

## 3. Pousser le code

```bash
# Première fois
git branch -M main
git push -u origin main
```

Git vous demandera vos identifiants GitHub. Utilisez un **Personal Access Token** (PAT)
à la place du mot de passe (depuis : GitHub → Settings → Developer settings → Tokens).

## 4. Travailler en équipe (4 membres)

### Configurer les droits

Sur GitHub : Settings → Collaborators → Add people → ajouter les emails des 3 autres membres.

### Workflow Git recommandé

```bash
# Chaque membre crée sa branche
git checkout -b feature/membre1-backend-auth

# Travailler, committer souvent
git add .
git commit -m "feat(auth): inscription + login JWT"

# Pousser sa branche
git push -u origin feature/membre1-backend-auth

# Sur GitHub : ouvrir une Pull Request vers `main`
# Au moins un autre membre doit relire avant de fusionner
```

### Conventions de nommage des branches

| Préfixe   | Usage                                     |
| --------- | ----------------------------------------- |
| `feature/` | Nouvelle fonctionnalité                 |
| `fix/`     | Correction de bug                        |
| `docs/`    | Documentation uniquement                 |
| `refactor/`| Refonte sans changement de comportement  |
| `test/`    | Ajout/modification de tests              |

Exemples :
- `feature/membre2-extraction-cv`
- `feature/membre3-score-embeddings`
- `feature/membre4-streamlit-pages`
- `fix/cv-upload-empty-pdf`

### Conventions de commit (Conventional Commits)

```
<type>(<scope>): <sujet court>

<description optionnelle>
```

Types : `feat`, `fix`, `docs`, `refactor`, `test`, `chore`, `ci`

Exemples :
```
feat(auth): inscription et login avec JWT
fix(cv): gérer les PDF vides
docs(readme): ajouter le schéma d'architecture
test(nlp): ajouter tests du normaliseur
```

## 5. Lancer le projet en local

```bash
# Cloner le dépôt (sur la machine d'un coéquipier)
git clone https://github.com/VOTRE-USER/smarthire-ai.git
cd smarthire-ai

# Copier les variables d'environnement
cp .env.example .env

# Démarrer tous les services
docker compose up --build
```

Accès :
- FastAPI Swagger : http://localhost:8000/docs
- Streamlit : http://localhost:8501
- n8n : http://localhost:5678
- PostgreSQL : localhost:5432

## 6. Tests et CI

La CI GitHub Actions (`.github/workflows/ci.yml`) tourne automatiquement
sur chaque push/PR sur `main` et `develop`. Elle :
- Lance `pytest` avec une base PostgreSQL de test
- Vérifie le formatage avec `ruff` et `black`

En local :
```bash
make test
make lint
```

## 7. Ajouter le cahier des charges original

```bash
# Copier le document Word d'origine dans docs/
cp /chemin/vers/Cahier\ des\ charges\ SmartHire\ AI.docx docs/

git add docs/
git commit -m "docs: ajouter le cahier des charges original"
git push
```

## 8. Aide-mémoire Git

| Action | Commande |
| --- | --- |
| Voir l'état | `git status` |
| Voir l'historique | `git log --oneline --graph` |
| Récupérer les changements | `git pull` |
| Créer une branche | `git checkout -b feature/nom` |
| Tout ajouter | `git add .` |
| Committer | `git commit -m "msg"` |
| Pousser | `git push` |
| Annuler un fichier modifié | `git checkout -- fichier.py` |
| Annuler le dernier commit (local) | `git reset HEAD~1` |

## 9. Que faire en cas de conflit ?

```bash
git pull origin main
# Éditer les fichiers en conflit (rechercher <<<<<<<)
git add .
git commit -m "merge: résolution conflit avec main"
git push
```

---

Bonnes pratiques :
- ✋ Ne jamais committer le fichier `.env`
- 📝 Committer souvent, avec des messages clairs
- 🔀 Une fonctionnalité = une branche = une Pull Request
- 👀 Faire relire son code par un coéquipier
- 🧪 Ajouter des tests pour chaque nouvelle fonctionnalité
