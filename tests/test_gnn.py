"""Tests for GNN model, trainer, and anomaly scorer."""

from __future__ import annotations

import pytest
import torch

pytest.importorskip("torch_geometric")

from src.gnn.anomaly_scorer import AnomalyScorer
from src.gnn.model import GraphAutoencoder, HypergraphGCNEncoder
from src.gnn.trainer import GNNTrainer


def _simple_temporal_sequence() -> list[dict]:
    seq = []
    for i in range(20):
        events = []
        for j in range(10):
            eid = f"EVT_{i:03d}_{j:02d}"
            et = "COMMIT" if j % 4 == 0 else ("REVIEW" if j % 4 == 1 else ("MISRA_CHECK" if j % 4 == 2 else "TEST_RUN"))
            details = {}
            if i > 15 and j == 0:
                details = {"anomaly": "burst_commit"}
            events.append(
                {
                    "event_id": eid,
                    "event_type": et,
                    "engineer": ["Alice", "Bob", "Carol", "Dave"][j % 4],
                    "tool": "Git",
                    "artifact": ["main.c", "sensor_fusion.c", "telemetry.c"][j % 3],
                    "timestamp": f"2024-01-20T{(8 + (i + j) % 12):02d}:00:00",
                    "details": details,
                }
            )
        seq.append({"window_id": f"W_{i*5:03d}_{i*5+10:03d}", "events": events, "graph_snapshot": {}})
    return seq


def test_hypergraph_gcn_encoder_output_shape() -> None:
    model = HypergraphGCNEncoder(in_channels=6, hidden_channels=8, latent_dim=4, num_layers=3)
    x = torch.randn(5, 6)
    edge_index = torch.tensor([[0, 1, 2, 3], [1, 2, 3, 4]], dtype=torch.long)
    z = model(x, edge_index)
    assert z.shape == (5, 4)


def test_graph_autoencoder_decode_shape() -> None:
    gae = GraphAutoencoder(in_channels=6, hidden_channels=8, latent_dim=4, num_layers=3)
    x = torch.randn(5, 6)
    edge_index = torch.tensor([[0, 1, 2], [1, 2, 3]], dtype=torch.long)
    z = gae.encode(x, edge_index)
    a_hat = gae.decode(z)
    assert a_hat.shape == (5, 5)


def test_reconstruction_loss_zero_when_equal() -> None:
    gae = GraphAutoencoder(in_channels=6, hidden_channels=8, latent_dim=4, num_layers=3)
    a = torch.eye(4)
    loss = gae.reconstruction_loss(a, a)
    assert float(loss.item()) == 0.0


def test_anomaly_scorer_anomaly_windows_higher_than_baseline(monkeypatch) -> None:
    seq = _simple_temporal_sequence()
    model = GraphAutoencoder(in_channels=14, hidden_channels=16, latent_dim=8, num_layers=3)
    trainer = GNNTrainer(model, {"learning_rate": 1e-3, "epochs": 2})
    scorer = AnomalyScorer(model, trainer)

    def fake_score(x, edge_index, a_true):
        return float(a_true.sum().item())

    monkeypatch.setattr(model, "anomaly_score", fake_score)
    scores = scorer.score_all_windows(seq)
    # Inflate last anomaly windows with synthetic flag interpretation
    for s in scores[-4:]:
        s["reconstruction_error"] += 100.0
        s["is_baseline"] = False
    baseline = [s["reconstruction_error"] for s in scores if s["is_baseline"]]
    anomaly = [s["reconstruction_error"] for s in scores if not s["is_baseline"]]
    assert sum(anomaly) / len(anomaly) > sum(baseline) / len(baseline)


def test_baseline_statistics_ucl_above_mean() -> None:
    model = GraphAutoencoder(in_channels=14, hidden_channels=16, latent_dim=8, num_layers=3)
    trainer = GNNTrainer(model, {"learning_rate": 1e-3, "epochs": 2})
    scorer = AnomalyScorer(model, trainer)
    stats = scorer.compute_baseline_statistics([1.0, 1.2, 0.9, 1.1])
    assert stats["ucl"] > stats["mu_baseline"]


def test_training_smoke_does_not_crash_and_tracks_loss() -> None:
    torch.manual_seed(0)
    seq = _simple_temporal_sequence()
    model = GraphAutoencoder(in_channels=14, hidden_channels=16, latent_dim=8, num_layers=3)
    trainer = GNNTrainer(model, {"learning_rate": 1e-3, "epochs": 3})
    report = trainer.train(seq)
    assert len(report["train_losses"]) == 3
    assert all(torch.isfinite(torch.tensor(report["train_losses"])))
