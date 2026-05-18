"""C3 chart generation utilities for compliance monitoring."""

from __future__ import annotations

from collections import Counter

import matplotlib.patches as mpatches
import matplotlib.pyplot as plt
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots


class C3ChartGenerator:
    """
    Compliance Control Charts (C3 Charts) for GNN reconstruction errors.
    """

    def __init__(self, anomaly_scores: list[dict], baseline_stats: dict):
        self.scores = anomaly_scores
        self.stats = baseline_stats

    def plot_c3_chart_plotly(self, output_path: str) -> go.Figure:
        """
        Create interactive C3 chart with event-distribution subplot.
        """
        x = list(range(len(self.scores)))
        y = [s["reconstruction_error"] for s in self.scores]
        mu = self.stats["mu_baseline"]
        ucl = self.stats["ucl"]
        lcl = self.stats["lcl"]
        warn = mu + (2 * self.stats["sigma_baseline"])

        fig = make_subplots(
            rows=2,
            cols=1,
            shared_xaxes=True,
            row_heights=[0.68, 0.32],
            vertical_spacing=0.08,
            subplot_titles=("C3 Reconstruction Error", "Event Type Distribution"),
        )
        fig.add_trace(
            go.Scatter(x=x, y=y, mode="lines+markers", name="Reconstruction Error", line=dict(color="#4DA3FF", width=2)),
            row=1, col=1,
        )
        fig.add_hline(y=mu, line_dash="dash", line_color="green", row=1, col=1, annotation_text="mu")
        fig.add_hline(y=ucl, line_dash="dash", line_color="red", row=1, col=1, annotation_text="UCL")
        fig.add_hline(y=lcl, line_dash="dot", line_color="gray", row=1, col=1, annotation_text="LCL")
        fig.add_hrect(y0=mu, y1=ucl, fillcolor="orange", opacity=0.12, line_width=0, row=1, col=1)
        fig.add_hrect(y0=ucl, y1=max(y) * 1.05 if y else ucl + 1.0, fillcolor="red", opacity=0.08, line_width=0, row=1, col=1)

        anomaly_x = [i for i, s in enumerate(self.scores) if s.get("above_ucl")]
        anomaly_y = [self.scores[i]["reconstruction_error"] for i in anomaly_x]
        warn_x = [i for i, s in enumerate(self.scores) if s.get("warning_zone")]
        warn_y = [self.scores[i]["reconstruction_error"] for i in warn_x]
        fig.add_trace(go.Scatter(x=anomaly_x, y=anomaly_y, mode="markers", name="Anomaly", marker=dict(color="red", size=12, symbol="circle")), row=1, col=1)
        fig.add_trace(go.Scatter(x=warn_x, y=warn_y, mode="markers", name="Warning", marker=dict(color="yellow", size=11, symbol="triangle-up")), row=1, col=1)

        anomaly_labels = ["skip_review_test", "unusual_hour", "burst_commit", "same_reviewer_author"]
        for label in anomaly_labels:
            idx = next((i for i, s in enumerate(self.scores) if label in s.get("anomaly_label", "")), None)
            if idx is not None:
                fig.add_annotation(
                    x=idx, y=self.scores[idx]["reconstruction_error"], xref="x", yref="y",
                    text=label, showarrow=True, arrowhead=2, ax=40, ay=-40
                )

        event_types = ["COMMIT", "REVIEW", "MISRA_CHECK", "TEST_RUN", "RELEASE"]
        for et in event_types:
            counts = [Counter(s.get("events_in_window", [])).get(et, 0) for s in self.scores]
            fig.add_trace(go.Bar(x=x, y=counts, name=et), row=2, col=1)

        fig.update_layout(
            template="plotly_dark",
            barmode="stack",
            title="CaaFM Compliance Control Chart (C3) — NavComputer_v1 Process Layer",
            xaxis2_title="Window ID",
            yaxis_title="Reconstruction Error ||A - A_hat||_F^2",
            yaxis2_title="Event Count",
            legend=dict(orientation="h"),
            height=900,
        )
        fig.write_html(output_path)
        return fig

    def plot_c3_chart_matplotlib(self, output_path: str) -> plt.Figure:
        """
        Create publication-quality static C3 chart.
        """
        x = np.arange(len(self.scores))
        y = np.array([s["reconstruction_error"] for s in self.scores], dtype=float)
        mu = self.stats["mu_baseline"]
        ucl = self.stats["ucl"]

        fig, ax = plt.subplots(figsize=(13, 6), dpi=220)
        ax.plot(x, y, color="#1f77b4", linewidth=2, marker="o", markersize=4, label="Reconstruction Error")
        ax.axhline(mu, color="green", linestyle="--", linewidth=1.6, label="Mean")
        ax.axhline(ucl, color="red", linestyle="--", linewidth=1.6, label="UCL")
        ax.axhline(0.0, color="gray", linestyle=":", linewidth=1.2, label="LCL")
        ax.fill_between(x, mu, ucl, color="orange", alpha=0.12)
        ax.fill_between(x, ucl, max(ucl + 1.0, y.max() * 1.05 if len(y) else 1.0), color="red", alpha=0.08)

        anomalies = np.array([i for i, s in enumerate(self.scores) if s.get("above_ucl")], dtype=int)
        if anomalies.size:
            ax.scatter(anomalies, y[anomalies], color="red", s=45, zorder=5)

        ax.set_title("C3 Compliance Control Chart", fontfamily="serif")
        ax.set_xlabel("Window ID", fontfamily="serif")
        ax.set_ylabel(r"Reconstruction Error $||A - \hat{A}||_F^2$", fontfamily="serif")
        ax.grid(alpha=0.25)
        ax.legend(loc="upper left")
        fig.tight_layout()
        fig.savefig(f"{output_path}.png")
        fig.savefig(f"{output_path}.pdf")
        return fig

    def plot_training_loss_curve(self, train_losses: list, val_losses: list, output_path: str) -> go.Figure:
        fig = go.Figure()
        fig.add_trace(go.Scatter(y=train_losses, mode="lines", name="Train Loss"))
        fig.add_trace(go.Scatter(y=val_losses, mode="lines", name="Val Loss"))
        fig.update_layout(template="plotly_dark", title="GAE Training vs Validation Loss", xaxis_title="Epoch", yaxis_title="Loss")
        fig.write_html(output_path)
        return fig

    def plot_layer_heatmap(self, hypergraph: "ComplianceHypergraph", output_path: str) -> go.Figure:
        layers = ["normative", "specification", "implementation", "vv", "process"]
        matrix = np.zeros((len(layers), len(layers)), dtype=int)
        index = {l: i for i, l in enumerate(layers)}
        for edge in hypergraph.edges.values():
            edge_layers = [hypergraph.vertices[v].layer for v in edge.vertices if v in hypergraph.vertices]
            for src in edge_layers:
                for dst in edge_layers:
                    matrix[index[src], index[dst]] += 1
        fig = px.imshow(matrix, x=layers, y=layers, text_auto=True, color_continuous_scale="viridis", title="Cross-layer Hyperedge Density")
        fig.write_html(output_path)
        return fig

    def plot_misra_violation_sunburst(self, violations: list[dict], output_path: str) -> go.Figure:
        rows = []
        for v in violations:
            rows.append(
                {
                    "file": v["file"],
                    "category": v["severity"],
                    "rule": v["rule_id"],
                    "value": 1,
                }
            )
        fig = px.sunburst(rows, path=["file", "category", "rule"], values="value", color="category",
                          color_discrete_map={"mandatory": "red", "required": "orange", "advisory": "yellow"})
        fig.update_layout(title="MISRA Violation Sunburst")
        fig.write_html(output_path)
        return fig

    def plot_compliance_radar(self, metrics: dict, output_path: str) -> go.Figure:
        labels = [
            "Traceability Coverage",
            "Test Coverage",
            "MISRA Compliance Rate",
            "Review Independence",
            "Process Adherence (LTL)",
            "Temporal Compliance (C3)",
        ]
        values = [
            metrics.get("traceability_coverage", 0),
            metrics.get("test_coverage", 0),
            metrics.get("misra_compliance", 0),
            metrics.get("review_independence", 0),
            metrics.get("ltl_process_adherence", 0),
            metrics.get("temporal_compliance", 0),
        ]
        fig = go.Figure(
            data=[
                go.Scatterpolar(r=values + [values[0]], theta=labels + [labels[0]], fill="toself", name="Compliance")
            ]
        )
        fig.update_layout(polar=dict(radialaxis=dict(visible=True, range=[0, 100])), title="Compliance Radar")
        fig.write_html(output_path)
        return fig

    def plot_rca_subgraph(self, rca_result: dict, output_path: str) -> go.Figure:
        path = rca_result.get("step2_backward_trace", {}).get("traversal_path", [])
        xs = list(range(len(path)))
        ys = [1] * len(path)
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=xs, y=ys, mode="lines+markers+text", text=path, textposition="top center"))
        fig.update_layout(title="RCA Traversal Subgraph", xaxis_title="Step", yaxis=dict(visible=False))
        fig.write_html(output_path)
        return fig
