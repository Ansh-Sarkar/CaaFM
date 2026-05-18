"""GNN models for process-layer anomaly detection in CaaFM."""

from __future__ import annotations

import warnings

warnings.filterwarnings(
    "ignore",
    message="Failing to pass a value to the 'type_params' parameter",
    category=DeprecationWarning,
)

import torch
import torch.nn as nn
import torch.nn.functional as F
from torch_geometric.nn import GATConv, GCNConv


class HypergraphGCNEncoder(nn.Module):
    """
    Graph Convolutional Network Encoder for process hypergraph projections.
    """

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        latent_dim: int,
        num_layers: int = 3,
        dropout: float = 0.3,
    ):
        super().__init__()
        if num_layers < 2:
            raise ValueError("num_layers must be >= 2")
        self.convs = nn.ModuleList()
        self.norms = nn.ModuleList()

        self.convs.append(GCNConv(in_channels, hidden_channels))
        self.norms.append(nn.LayerNorm(hidden_channels))

        for _ in range(num_layers - 2):
            self.convs.append(GCNConv(hidden_channels, hidden_channels))
            self.norms.append(nn.LayerNorm(hidden_channels))

        self.convs.append(GCNConv(hidden_channels, latent_dim))
        self.norms.append(nn.LayerNorm(latent_dim))
        self.dropout = nn.Dropout(dropout)

    def forward(self, x, edge_index):
        """Return latent embedding matrix Z (|V| x latent_dim)."""
        for i, (conv, norm) in enumerate(zip(self.convs, self.norms)):
            x_new = conv(x, edge_index)
            x_new = norm(x_new)
            x_new = F.relu(x_new)
            x_new = self.dropout(x_new)
            if i > 0 and x.shape == x_new.shape:
                x_new = x_new + x
            x = x_new
        return x


class GraphAutoencoder(nn.Module):
    """
    GAE with inner-product decoder for unsupervised process anomalies.
    """

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int = 64,
        latent_dim: int = 32,
        num_layers: int = 3,
        dropout: float = 0.3,
    ):
        super().__init__()
        self.encoder = HypergraphGCNEncoder(
            in_channels=in_channels,
            hidden_channels=hidden_channels,
            latent_dim=latent_dim,
            num_layers=num_layers,
            dropout=dropout,
        )
        self.latent_dim = latent_dim

    def encode(self, x, edge_index) -> torch.Tensor:
        return self.encoder(x, edge_index)

    def decode(self, z: torch.Tensor) -> torch.Tensor:
        return torch.sigmoid(z @ z.T)

    def reconstruction_loss(self, A_true: torch.Tensor, A_pred: torch.Tensor) -> torch.Tensor:
        return torch.norm(A_true - A_pred, p="fro") ** 2

    def forward(self, x, edge_index, A_true):
        z = self.encode(x, edge_index)
        A_pred = self.decode(z)
        loss = self.reconstruction_loss(A_true, A_pred)
        return z, A_pred, loss

    def anomaly_score(self, x, edge_index, A_true) -> float:
        self.eval()
        with torch.no_grad():
            z = self.encode(x, edge_index)
            A_pred = self.decode(z)
            return float(self.reconstruction_loss(A_true, A_pred).item())


class HypergraphAttentionEncoder(nn.Module):
    """
    GAT-based alternative encoder for heterogeneous graph contexts.
    """

    def __init__(
        self,
        in_channels: int,
        hidden_channels: int,
        latent_dim: int,
        heads: int = 4,
        dropout: float = 0.3,
    ):
        super().__init__()
        self.gat1 = GATConv(
            in_channels, hidden_channels, heads=heads, dropout=dropout, concat=True
        )
        self.gat2 = GATConv(
            hidden_channels * heads, latent_dim, heads=1, dropout=dropout, concat=False
        )
        self.norm1 = nn.LayerNorm(hidden_channels * heads)
        self.norm2 = nn.LayerNorm(latent_dim)
        self.dropout = nn.Dropout(dropout)

    def forward(self, x, edge_index):
        x = F.relu(self.norm1(self.gat1(x, edge_index)))
        x = self.dropout(x)
        x = F.relu(self.norm2(self.gat2(x, edge_index)))
        return x
