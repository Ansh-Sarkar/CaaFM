"""Training utilities for CaaFM GNN-based process anomaly detection."""

from __future__ import annotations

from datetime import datetime

import torch
from torch_geometric.data import Data

from src.gnn.model import GraphAutoencoder


class GNNTrainer:
    """
    Trains the GraphAutoencoder on baseline process subgraphs.
    """

    def __init__(self, model: GraphAutoencoder, config: dict):
        self.model = model
        self.config = config
        self.optimizer = torch.optim.Adam(
            model.parameters(), lr=config["learning_rate"]
        )
        self.scheduler = torch.optim.lr_scheduler.CosineAnnealingLR(
            self.optimizer, T_max=config["epochs"]
        )
        self.train_losses: list[float] = []
        self.val_losses: list[float] = []

    def prepare_dataset(self, temporal_graph_sequence: list[dict]) -> tuple:
        """
        Split temporal sequence into baseline train/val and convert to Data objects.
        """
        baseline = [w for w in temporal_graph_sequence if int(w["window_id"].split("_")[2]) <= 150]
        if not baseline:
            baseline = temporal_graph_sequence
        split = max(1, int(0.8 * len(baseline)))
        train_raw = baseline[:split]
        val_raw = baseline[split:] or baseline[-1:]
        return [self._window_to_data(w) for w in train_raw], [self._window_to_data(w) for w in val_raw]

    def _window_to_data(self, window: dict) -> Data:
        events = window.get("events", [])
        event_types = ["COMMIT", "REVIEW", "MISRA_CHECK", "TEST_RUN", "RELEASE"]
        engineers = ["Alice", "Bob", "Carol", "Dave"]

        nodes: list[tuple[str, str]] = []
        for e in events:
            nodes.append((f"ENG::{e['engineer']}", "engineer"))
            nodes.append((f"ART::{e['artifact']}", "artifact"))
            nodes.append((f"EVT::{e['event_id']}", "event"))
        uniq = list(dict.fromkeys(nodes))
        idx = {n[0]: i for i, n in enumerate(uniq)}

        edge_pairs: list[list[int]] = []
        feat_rows: list[list[float]] = []
        last_commit_ts = None

        for node_id, ntype in uniq:
            if ntype == "engineer":
                name = node_id.split("::", 1)[1]
                e_onehot = [1.0 if name == eng else 0.0 for eng in engineers]
                feat_rows.append([0, 0, 0, 0, 0] + e_onehot + [0, 0, 0, 0])
            elif ntype == "artifact":
                feat_rows.append([0, 0, 0, 0, 0] + [0] * len(engineers) + [0, 0, 0, 0])
            else:
                ev = next((e for e in events if f"EVT::{e['event_id']}" == node_id), None)
                if ev is None:
                    feat_rows.append([0.0] * (5 + len(engineers) + 4))
                    continue
                et_onehot = [1.0 if ev["event_type"] == et else 0.0 for et in event_types]
                eng_onehot = [1.0 if ev["engineer"] == eng else 0.0 for eng in engineers]
                ts = datetime.fromisoformat(ev["timestamp"])
                hour = ts.hour / 23.0
                dow = ts.weekday() / 6.0
                is_weekend = 1.0 if ts.weekday() >= 5 else 0.0
                since_last = 0.0
                if ev["event_type"] == "COMMIT":
                    if last_commit_ts is not None:
                        since_last = min(1.0, (ts - last_commit_ts).total_seconds() / 3600.0 / 24.0)
                    last_commit_ts = ts
                feat_rows.append(et_onehot + eng_onehot + [hour, dow, is_weekend, since_last])

        for e in events:
            ev = idx[f"EVT::{e['event_id']}"]
            en = idx[f"ENG::{e['engineer']}"]
            ar = idx[f"ART::{e['artifact']}"]
            edge_pairs.extend([[ev, en], [en, ev], [ev, ar], [ar, ev], [en, ar], [ar, en]])

        if edge_pairs:
            edge_index = torch.tensor(edge_pairs, dtype=torch.long).t().contiguous()
        else:
            edge_index = torch.empty((2, 0), dtype=torch.long)
        x = torch.tensor(feat_rows, dtype=torch.float32)
        return Data(x=x, edge_index=edge_index, num_nodes=x.shape[0], window_meta=window)

    def train_epoch(self, train_dataset) -> float:
        """Single training epoch. Returns mean loss."""
        self.model.train()
        total_loss = 0.0
        for batch in train_dataset:
            self.optimizer.zero_grad()
            x, edge_index = batch.x, batch.edge_index
            A_true = self._to_adj_matrix(edge_index, batch.num_nodes)
            _, _, loss = self.model(x, edge_index, A_true)
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            self.optimizer.step()
            total_loss += float(loss.item())
        return total_loss / max(1, len(train_dataset))

    def _eval_epoch(self, val_dataset) -> float:
        self.model.eval()
        total = 0.0
        with torch.no_grad():
            for batch in val_dataset:
                A_true = self._to_adj_matrix(batch.edge_index, batch.num_nodes)
                _, _, loss = self.model(batch.x, batch.edge_index, A_true)
                total += float(loss.item())
        return total / max(1, len(val_dataset))

    def train(self, temporal_graph_sequence: list[dict]) -> dict:
        """
        Full training loop.
        """
        train_dataset, val_dataset = self.prepare_dataset(temporal_graph_sequence)
        if not train_dataset:
            raise ValueError("Training dataset is empty; cannot train GNN model.")
        expected_in = self.model.encoder.convs[0].in_channels
        actual_in = int(train_dataset[0].x.shape[1])
        assert actual_in == expected_in, (
            f"Feature dim mismatch: data has {actual_in} dims, "
            f"model expects {expected_in}"
        )
        best_epoch = 0
        best_val = float("inf")
        epochs = int(self.config["epochs"])
        for epoch in range(epochs):
            train_loss = self.train_epoch(train_dataset)
            val_loss = self._eval_epoch(val_dataset)
            self.scheduler.step()
            self.train_losses.append(train_loss)
            self.val_losses.append(val_loss)
            if val_loss < best_val:
                best_val = val_loss
                best_epoch = epoch + 1
        return {
            "train_losses": self.train_losses,
            "val_losses": self.val_losses,
            "best_epoch": best_epoch,
            "final_train_loss": self.train_losses[-1] if self.train_losses else 0.0,
        }

    def save_model(self, path: str) -> None:
        torch.save(self.model.state_dict(), path)

    def load_model(self, path: str) -> None:
        state = torch.load(path, map_location="cpu")
        self.model.load_state_dict(state)

    def _to_adj_matrix(self, edge_index, num_nodes) -> torch.Tensor:
        """Convert PyG edge_index to dense adjacency matrix."""
        adj = torch.zeros((num_nodes, num_nodes), dtype=torch.float32)
        if edge_index.numel() > 0:
            adj[edge_index[0], edge_index[1]] = 1.0
        adj.fill_diagonal_(1.0)
        return adj
