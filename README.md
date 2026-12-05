# Movie recommender system

Movie recommendation system based on deep learning and trained on the Netflix's catalogue up to 2017.

## Démarrage rapide

L'API backend sert à la fois l'API REST et le frontend (HTML/JS/CSS/images). Il n'est **pas** suffisant d'ouvrir le fichier `index.html` directement : il faut lancer le serveur.

```bash
# 1. Installer les dépendances
pip install -r requirements.txt

# 2. Lancer Ollama (dans un terminal séparé)
ollama serve
ollama pull qwen3.5:4b   # ou le modèle de votre choix (voir ollama list)

# 3. Lancer le backend (depuis FILMLANE/)
cd FILMLANE
export OLLAMA_MODEL=qwen3.5:4b
uvicorn backend.main:app --reload
```

Puis ouvrez votre navigateur sur **http://localhost:8000**.

Documentation interactive des routes : **http://localhost:8000/docs**

---

Dataset : https://www.kaggle.com/datasets/rounakbanik/the-movies-dataset

## Architecture

<img width="1416" height="1087" alt="architecture" src="https://github.com/user-attachments/assets/7b275013-5826-443c-a4ca-ebb7700f8a9b" />

Two-Tower architecture to learn from movies and users and simplify inference by calculating a new vector and checking cosine similarity.
The reranker used is a SetRank system to bypass positional bias from the first selection step.

## Performance

- Performance without reranking items:
<img width="3300" height="900" alt="training_curves" src="https://github.com/user-attachments/assets/e9bb56b7-bca0-4766-b4b5-abea0ca88a44" />

- Performance with reranking:
<img width="2475" height="600" alt="training_curves" src="https://github.com/user-attachments/assets/f2fc3d75-9552-42c3-b1af-33c5bfc8b287" />

- Role of the reranking:
<img width="1650" height="630" alt="reranker_comparison" src="https://github.com/user-attachments/assets/4c221380-9552-42c3-b1af-33c5bfc8b287" />

## Inference (use)

A lite version of the trained model is available to try the system (replace the name in the recommender file to use it). You can also train another model from scratch or fine-tune this one on another dataset.
Recommender.py allows you to interact with the system in your cmd.

---

## Prérequis

### 1. Ollama (agent texte / LLM)

Le serveur Ollama doit être lancé et un modèle doit être téléchargé :

```bash
ollama serve
ollama pull <nom_du_modele>
```

> Remplacez `<nom_du_modele>` par le modèle installé sur votre PC (vérifiez avec `ollama list`).  
> Par défaut, le projet utilise `mistral`, mais vous pouvez le surcharger via la variable d'environnement `OLLAMA_MODEL`.

### 2. Fichiers de données et modèle

Avant de lancer l'API, assurez-vous que les fichiers suivants sont présents :

| Fichier | Chemin | Comment générer |
|---------|--------|-----------------|
| Bundle du modèle | `FILMLANE/backend/model/artifacts/two_tower_setrank_bundle.pt` | Déjà fourni dans le repo |
| Catalogue des films | `FILMLANE/backend/data/movies.csv` | Déjà fourni ; sinon : `cd FILMLANE && python training/prepare_catalog.py` |

### 3. Variables d'environnement

Copiez `.env.example` vers `.env` et adaptez si besoin :

```bash
cp .env.example .env
```

Variables clés :
- `OLLAMA_MODEL` : nom du modèle Ollama (défaut : `mistral`)
- `OLLAMA_BASE_URL` : URL du serveur Ollama (défaut : `http://localhost:11434`)
- `WHISPER_MODEL`, `WHISPER_DEVICE`, `WHISPER_COMPUTE_TYPE` : configuration Whisper

## Installation

```bash
pip install -r requirements.txt
```

## Lancement

Tout se lance depuis le dossier `FILMLANE/` :

```bash
cd FILMLANE
uvicorn backend.main:app --reload
```

L'API est disponible sur `http://localhost:8000` et la documentation interactive sur `http://localhost:8000/docs`.
Le frontend est servi automatiquement à la racine (`/`).

## Routes principales

| Méthode | Route | Description |
|---------|-------|-------------|
| GET | `/api/movies/search?q=...` | Recherche de films |
| GET | `/api/movies/popular` | Films populaires |
| POST | `/api/recommend` | Recommandations à partir de seeds `{tmdb_id, rating}` |
| POST | `/api/agent/text` | Feedback texte via l'agent (Ollama) |
| POST | `/api/confirm` | Confirmation d'un film (flux vocal) |
| WS | `/ws/transcribe` | Transcription audio en streaming |

## Tests

```bash
cd FILMLANE
pytest ../tests/test_e2e.py
```

Les tests e2e nécessitent que l'API soit démarrée (`uvicorn backend.main:app`) et, pour le test agent, qu'Ollama soit accessible.
