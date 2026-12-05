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
