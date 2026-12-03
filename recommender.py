import argparse
import sys
import torch
import torch.nn as nn
import torch.nn.functional as F


# ==========================================
# 1. DÉFINITION DES TOURS
# ==========================================
class AttentionSeedTower(nn.Module):
    def __init__(
        self,
        num_items: int,
        feat_dim: int,
        embed_dim: int = 128,
        output_dim: int = 128,
        num_heads: int = 4,
        dropout: float = 0.15,
    ):
        super().__init__()
        self.item_embedding = nn.Embedding(num_items, embed_dim, padding_idx=0)
        self.feat_projection = nn.Linear(feat_dim, embed_dim, bias=False)
        self.input_norm = nn.LayerNorm(embed_dim)
        self.emb_dropout = nn.Dropout(dropout)

        self.attention_block = nn.TransformerEncoderLayer(
            d_model=embed_dim,
            nhead=num_heads,
            dim_feedforward=embed_dim * 2,
            dropout=dropout,
            activation="gelu",
            batch_first=True,
            norm_first=True,
        )

        self.mlp = nn.Sequential(
            nn.Linear(embed_dim, embed_dim * 2),
            nn.BatchNorm1d(embed_dim * 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(embed_dim * 2, output_dim),
        )

    def forward(self, item_ids, item_feats, ratings, padding_mask):
        e_id = self.item_embedding(item_ids)
        e_feat = self.feat_projection(item_feats)

        x = (e_id + e_feat) * ratings.unsqueeze(-1)
        x = self.emb_dropout(self.input_norm(x))

        attn_out = self.attention_block(x, src_key_padding_mask=padding_mask)

        valid_mask = (~padding_mask).unsqueeze(-1).float()
        summed = (attn_out * valid_mask).sum(dim=1)
        counts = valid_mask.sum(dim=1).clamp(min=1.0)
        pooled = summed / counts

        z_seed = self.mlp(pooled)
        return F.normalize(z_seed, p=2, dim=-1)


class CandidateTower(nn.Module):
    def __init__(
        self,
        num_items: int,
        feat_dim: int,
        embed_dim: int = 128,
        output_dim: int = 128,
        dropout: float = 0.15,
    ):
        super().__init__()
        self.item_embedding = nn.Embedding(num_items, embed_dim, padding_idx=0)
        self.feat_projection = nn.Linear(feat_dim, embed_dim, bias=False)
        self.input_norm = nn.LayerNorm(embed_dim)
        self.emb_dropout = nn.Dropout(dropout)

        self.mlp = nn.Sequential(
            nn.Linear(embed_dim, embed_dim * 2),
            nn.BatchNorm1d(embed_dim * 2),
            nn.GELU(),
            nn.Dropout(dropout),
            nn.Linear(embed_dim * 2, output_dim),
        )

    def forward(self, item_ids, item_feats):
        e_id = self.item_embedding(item_ids)
        e_feat = self.feat_projection(item_feats)

        x = self.emb_dropout(self.input_norm(e_id + e_feat))
        z_cand = self.mlp(x)
        return F.normalize(z_cand, p=2, dim=-1)


class TwoTowerRecommender(nn.Module):
    def __init__(self, num_items: int, feat_dim: int, embed_dim: int = 128, output_dim: int = 128):
        super().__init__()
        self.seed_tower = AttentionSeedTower(num_items, feat_dim, embed_dim, output_dim)
        self.candidate_tower = CandidateTower(num_items, feat_dim, embed_dim, output_dim)


# ==========================================
# 2. MOTEUR D'INFÉRENCE
# ==========================================
class MovieRecommenderEngine:
    def __init__(self, bundle_path: str = "two_tower_setrank_bundle.pt"):
        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        bundle = torch.load(bundle_path, map_location=self.device, weights_only=False)
        print(f"Chargement du bundle d'inférence sur {self.device}...")

        self.catalog = bundle["movies_catalog"]
        self.item_features = bundle["item_features_tensor"].to(self.device)
        self.num_items = bundle["num_items"]

        self.model = TwoTowerRecommender(
            num_items=self.num_items,
            feat_dim=bundle["feat_dim"],
            embed_dim=bundle["embed_dim"],
            output_dim=bundle["output_dim"],
        ).to(self.device)
        self.model.load_state_dict(bundle["model_state_dict"])
        self.model.eval()

        with torch.no_grad():
            all_ids = torch.arange(1, self.num_items, device=self.device)
            self.catalog_embeds = self.model.candidate_tower(all_ids, self.item_features[1:])
        print(f"Catalogue prêt : {self.num_items - 1} films indexés.\n")

    def search_title(self, query: str, limit: int = 5):
        return self.catalog[
            self.catalog["title"].str.contains(query, case=False, na=False, regex=False)
        ][["item_idx", "title"]].head(limit)

    def recommend(self, seeds: list[tuple[str, float]], top_k: int = 10):
        seed_ids_list, seed_ratings_list = [], []

        for title, rating in seeds:
            exact = self.catalog[self.catalog["title"].str.lower() == title.lower()]
            match = exact if not exact.empty else self.search_title(title, limit=1)
            if match.empty:
                print(f"[Ignoré] Titre introuvable : '{title}'", file=sys.stderr)
                continue

            idx = int(match["item_idx"].iloc[0])
            found_title = match["title"].iloc[0]
            print(f"[Seed] {found_title} ({rating}/5)")
            seed_ids_list.append(idx)
            seed_ratings_list.append((rating - 3.0) / 2.0)

        if not seed_ids_list:
            print("Aucun film valide fourni.")
            return []

        seed_ids = torch.tensor([seed_ids_list], dtype=torch.long, device=self.device)
        seed_feats = self.item_features[seed_ids]
        seed_ratings = torch.tensor([seed_ratings_list], dtype=torch.float32, device=self.device)
        padding_mask = torch.zeros_like(seed_ids, dtype=torch.bool, device=self.device)

        with torch.no_grad():
            z_seed = self.model.seed_tower(seed_ids, seed_feats, seed_ratings, padding_mask)
            scores = torch.matmul(z_seed, self.catalog_embeds.T).squeeze(0)

            # Exclure les films donnés en entrée
            for idx in seed_ids_list:
                scores[idx - 1] = -1e9

            top_scores, top_indices = torch.topk(scores, k=top_k)

        results = []
        for idx, score in zip(top_indices.tolist(), top_scores.tolist()):
            row = self.catalog[self.catalog["item_idx"] == (idx + 1)].iloc[0]
            results.append((row["title"], score))
        return results


def parse_seed_arg(seed_str: str) -> tuple[str, float]:
    if ":" in seed_str:
        title, rating = seed_str.rsplit(":", 1)
        return title.strip(), float(rating.strip())
    return seed_str.strip(), 5.0


# ==========================================
# 3. POINT D'ENTRÉE CLI
# ==========================================
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Moteur de recommandation de films Two-Tower")
    parser.add_argument(
        "--bundle",
        default="two_tower_setrank_bundle.pt",
        help="Chemin vers le bundle du modèle entraîné",
    )
    parser.add_argument(
        "--seeds",
        nargs="+",
        help='Liste de films au format "Titre:Note" (ex: --seeds "Inception:5" "The Matrix:4.5")',
    )
    parser.add_argument("--top-k", type=int, default=10, help="Nombre de recommandations à afficher")
    parser.add_argument("--search", type=str, help="Rechercher un titre exact dans le catalogue")

    args = parser.parse_args()
    engine = MovieRecommenderEngine(args.bundle)

    if args.search:
        matches = engine.search_title(args.search, limit=15)
        print(matches.to_string(index=False) if not matches.empty else "Aucun film trouvé.")
        sys.exit(0)

    if args.seeds:
        parsed_seeds = [parse_seed_arg(s) for s in args.seeds]
        recos = engine.recommend(parsed_seeds, top_k=args.top_k)
        print(f"\nTop-{args.top_k} Recommandations :")
        for rank, (movie, score) in enumerate(recos, 1):
            print(f"  {rank:02d}. {movie:<60} | Score : {score:.2f}")
        sys.exit(0)

    # Exemple : SF & Thrillers
    print("Exemple : Recommandations SF / Thriller\n")
    recos_sf = engine.recommend(
        [("Inception", 5.0), ("The Matrix", 5.0), ("Memento", 4.5)],
        top_k=10,
    )
    print("\nRecommandations SF / Thriller :\n")
    for rank, (movie, score) in enumerate(recos_sf, 1):
        print(f"  {rank:02d}. {movie:<60} | Score : {score:.2f}")    

    # Mode interactif
    print("\nMode interactif (tapez 'q' pour quitter) :")
    while True:
        raw = input("\nEntrez vos films sous la forme 'Titre:Note, Titre:Note' (ex: Pulp Fiction:5, Fight Club:4.5) : ").strip()
        if raw.lower() in {"q", "quit", "exit"}:
            break
        if not raw:
            continue
        parsed_seeds = [parse_seed_arg(p) for p in raw.split(",")]
        recos = engine.recommend(parsed_seeds, top_k=args.top_k)
        print("\nVos recommandations :\n")
        for rank, (movie, score) in enumerate(recos, 1):
            print(f"  {rank:02d}. {movie:<60} | Score : {score:.2f}")