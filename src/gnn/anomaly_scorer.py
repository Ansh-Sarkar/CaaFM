"""Anomaly scoring utilities for GNN reconstruction errors."""

from __future__ import annotations

import numpy as np

from src.gnn.model import GraphAutoencoder
from src.gnn.trainer import GNNTrainer


class AnomalyScorer:
    """
    Computes reconstruction errors for all process windows.
    """

    def __init__(self, model: GraphAutoencoder, trainer: GNNTrainer):
        self.model = model
        self.trainer = trainer

    def score_all_windows(self, temporal_graph_sequence: list[dict]) -> list[dict]:
        """
        Score every process window with reconstruction error.
        """
        all_scores: list[dict] = []
        for i, window in enumerate(temporal_graph_sequence):
            data = self.trainer._window_to_data(window)  # intentional internal reuse
            A_true = self.trainer._to_adj_matrix(data.edge_index, data.num_nodes)
            err = self.model.anomaly_score(data.x, data.edge_index, A_true)
            events = window.get("events", [])
            labels = [e.get("details", {}).get("anomaly", "") for e in events]
            label = "normal"
            if any(l for l in labels):
                label = sorted([l for l in labels if l])[0]
            all_scores.append(
                {
                    "window_id": i,
                    "window_name": window.get("window_id", f"W_{i}"),
                    "timestamp_start": events[0]["timestamp"] if events else "",
                    "timestamp_end": events[-1]["timestamp"] if events else "",
                    "reconstruction_error": float(err),
                    "events_in_window": [e["event_type"] for e in events],
                    "is_baseline": int(window.get("window_id", "W_000_000").split("_")[2]) <= 150
                    if window.get("window_id")
                    else i < int(0.75 * len(temporal_graph_sequence)),
                    "anomaly_label": label if label != "normal" else "unknown",
                }
            )
        return all_scores

    def compute_baseline_statistics(self, baseline_scores: list[float]) -> dict:
        """
        Compute baseline stats and control limits for C3.
        """
        arr = np.array(baseline_scores, dtype=float)
        mu = float(arr.mean()) if arr.size else 0.0
        sigma = float(arr.std(ddof=1)) if arr.size > 1 else 0.0
        k = 3.0
        return {
            "mu_baseline": mu,
            "sigma_baseline": sigma,
            "ucl": mu + (k * sigma),
            "lcl": 0.0,
            "n_baseline_samples": int(arr.size),
        }

    def detect_anomalies(self, all_scores: list[dict], baseline_stats: dict) -> list[dict]:
        """
        Flag windows where reconstruction_error > UCL.
        """
        ucl = baseline_stats["ucl"]
        warn = baseline_stats["mu_baseline"] + (2.0 * baseline_stats["sigma_baseline"])
        annotated = []
        for row in all_scores:
            e = float(row["reconstruction_error"])
            row2 = dict(row)
            row2["above_ucl"] = e > ucl
            row2["warning_zone"] = warn <= e <= ucl
            if row2["above_ucl"] and row2.get("anomaly_label") == "unknown":
                row2["anomaly_label"] = "anomaly_type_unknown"
            elif not row2["above_ucl"] and row2.get("anomaly_label") == "unknown":
                row2["anomaly_label"] = "normal"
            annotated.append(row2)
        return annotated
