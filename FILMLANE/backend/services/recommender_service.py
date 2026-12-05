import logging

from backend.config import MIN_SEED_RATING
from backend.database.database import get_user_feedback
from backend.model.engine import get_engine
from backend.tools.tools import load_movie_catalog
import pandas as pd

logger = logging.getLogger(__name__)


def recommend_from_seeds(seeds, top_k=10, rerank=True):
    """Recommande à partir d'une liste de seeds {tmdb_id, rating}."""
    engine = get_engine()
    return engine.recommend(seeds, top_k=top_k, rerank=rerank)


def recommend_for_user(user_id="default", top_k=10):
    """Construit les seeds depuis les évaluations utilisateur et recommande."""
    engine = get_engine()
    feedbacks = get_user_feedback(user_id)
    seeds = []
    rated_tmdb_ids = set()
    for fb in feedbacks:
        tmdb_id = fb.get("tmdb_id")
        rating = fb.get("rating")
        if tmdb_id is None or rating is None:
            continue
        rated_tmdb_ids.add(int(tmdb_id))
        if float(rating) >= MIN_SEED_RATING:
            seeds.append({"tmdb_id": int(tmdb_id), "rating": float(rating)})

    logger.info("recommend_for_user debut: user=%s nb_seeds=%d top_k=%d", user_id, len(seeds), top_k)

    if not seeds:
        logger.info("recommend_for_user fin: aucun seed valide")
        return {"recommendations": [], "ignored": []}

    result = engine.recommend(
        seeds, top_k=top_k, rerank=True, exclude_tmdb_ids=tuple(rated_tmdb_ids)
    )
    logger.info("recommend_for_user fin: %d recommandations", len(result.get("recommendations", [])))
    return result


def with_poster(items):
    """Joint poster_path depuis le catalogue et ajoute poster_url + in_model."""
    catalog = load_movie_catalog()
    engine = get_engine()
    poster_base = "https://image.tmdb.org/t/p/w342"
    out = []
    for item in items:
        tmdb_id = int(item["tmdb_id"])
        row = catalog[catalog["tmdb_id"] == tmdb_id]
        poster_path = None
        if not row.empty:
            raw = row.iloc[0].get("poster_path")
            if raw is not None and not pd.isna(raw):
                poster_path = str(raw)
        poster_url = f"{poster_base}{poster_path}" if poster_path else None
        out.append({
            **item,
            "poster_path": poster_path,
            "poster_url": poster_url,
            "in_model": engine.has(tmdb_id),
        })
    return out