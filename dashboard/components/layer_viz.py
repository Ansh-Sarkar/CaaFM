"""Publication-quality visualizations for CaaFM layer architecture."""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, Rectangle
import numpy as np
import seaborn as sns


def plot_layer_architecture_diagram(output_path: str) -> None:
    """
    Creates a conceptual architecture diagram of the 5 layers.
    """
    colors = {
        "Layer 5 (Process)": "#9B59B6",
        "Layer 4 (V&V)": "#F39C12",
        "Layer 3 (Implementation)": "#2ECC71",
        "Layer 2 (Specification)": "#3498DB",
        "Layer 1 (Normative)": "#E74C3C",
    }
    labels = {
        "Layer 5 (Process)": "Nodes: Engineer, Tool, Commit, ProcessStep\nEdges: Executed, Modified, Transitioned",
        "Layer 4 (V&V)": "Nodes: TestCase, TestResult, MISRAViolation\nEdges: Verifies, Covers, Detects",
        "Layer 3 (Implementation)": "Nodes: CodeComponent, Function, Variable\nEdges: Calls, DependsOn, Implements",
        "Layer 2 (Specification)": "Nodes: HLR, LLR, Hazard, SafetyGoal\nEdges: Traces, DecomposesInto, Mitigates",
        "Layer 1 (Normative)": "Nodes: Standard, Rule, Category, DAL\nEdges: Governs, Requires, AppliesTo",
    }

    fig, ax = plt.subplots(figsize=(14, 10), dpi=300)
    fig.patch.set_facecolor("#0D1117")
    ax.set_facecolor("#0D1117")
    ax.set_xlim(0, 10)
    ax.set_ylim(0, 10)
    ax.axis("off")

    y = 8.2
    band_h = 1.5
    centers = []
    for lname in ["Layer 5 (Process)", "Layer 4 (V&V)", "Layer 3 (Implementation)", "Layer 2 (Specification)", "Layer 1 (Normative)"]:
        rect = Rectangle((0.8, y), 8.4, band_h, color=colors[lname], alpha=0.28, ec=colors[lname], lw=2.0)
        ax.add_patch(rect)
        ax.text(1.1, y + band_h - 0.35, lname, color="white", fontsize=12, fontweight="bold")
        ax.text(1.1, y + 0.25, labels[lname], color="white", fontsize=10, va="bottom")
        # representative icons
        for x in [6.5, 7.2, 7.9, 8.6]:
            ax.scatter(x, y + 0.75, s=180, c=colors[lname], edgecolors="white", linewidths=0.8)
        centers.append((5.0, y + 0.75))
        y -= 1.8

    inter_labels = ["Provenance", "Verifies", "Implements", "Traces"]
    for i in range(len(centers) - 1):
        c1 = centers[i]
        c2 = centers[i + 1]
        arr = FancyArrowPatch((c1[0], c1[1] - 0.7), (c2[0], c2[1] + 0.7), arrowstyle="-|>", mutation_scale=18, lw=2, color="#FFFFFF")
        ax.add_patch(arr)
        ax.text(c1[0] + 0.2, (c1[1] + c2[1]) / 2.0, inter_labels[i], color="#00D4FF", fontsize=10, rotation=90, va="center")

    ax.set_title("CaaFM 5-Layer Compliance Hypergraph Architecture", color="white", fontsize=16, pad=12, fontweight="bold")
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out.with_suffix(".png"), dpi=300, bbox_inches="tight")
    fig.savefig(out.with_suffix(".pdf"), dpi=300, bbox_inches="tight")
    plt.close(fig)


def plot_incidence_matrix_heatmap(hc: "ComplianceHypergraph", layer: str, output_path: str) -> None:
    """
    Visualize incidence matrix H for a given layer.
    """
    sub = hc.subgraph(layer)
    h = sub.incidence_matrix()
    v_ids = list(sub.vertices.keys())
    e_ids = list(sub.edges.keys())
    if h.size == 0:
        h = np.zeros((1, 1), dtype=int)
        v_ids = ["none"]
        e_ids = ["none"]

    plt.figure(figsize=(14, 8), dpi=220)
    ax = sns.heatmap(h, cmap="mako", cbar=True)
    ax.set_xticks(np.arange(len(e_ids)) + 0.5)
    ax.set_xticklabels(e_ids, rotation=90, fontsize=7)
    ax.set_yticks(np.arange(len(v_ids)) + 0.5)
    ax.set_yticklabels(v_ids, fontsize=7)
    ax.set_title(f"Incidence Matrix — Layer {layer} | {len(v_ids)} vertices x {len(e_ids)} hyperedges")
    ax.set_xlabel("Hyperedges")
    ax.set_ylabel("Vertices")
    plt.tight_layout()
    Path(output_path).parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(output_path, dpi=220)
    plt.close()


def plot_centrality_analysis(impl_layer: "ImplementationLayer", output_path: str) -> None:
    """
    Plot betweenness and PageRank bars for implementation functions.
    """
    metrics = impl_layer.compute_structural_metrics()
    bc = metrics.get("betweenness_centrality", {})
    pr = metrics.get("pagerank", {})
    if not bc:
        bc = {"none": 0.0}
    if not pr:
        pr = {"none": 0.0}

    bc_items = sorted(bc.items(), key=lambda x: x[1], reverse=True)
    pr_items = sorted(pr.items(), key=lambda x: x[1], reverse=True)
    bc_vals = np.array([v for _, v in bc_items], dtype=float)
    pr_vals = np.array([v for _, v in pr_items], dtype=float)
    bc_thr = float(bc_vals.mean() + 2 * bc_vals.std()) if len(bc_vals) else 0.0
    pr_thr = float(pr_vals.mean() + 2 * pr_vals.std()) if len(pr_vals) else 0.0

    fig, axes = plt.subplots(1, 2, figsize=(18, 6), dpi=220)
    # Betweenness
    names = [k.replace("FUNC_", "") for k, _ in bc_items]
    vals = [v for _, v in bc_items]
    colors = ["#E74C3C" if v >= np.quantile(bc_vals, 0.8) else "#3498DB" for v in vals]
    axes[0].bar(range(len(vals)), vals, color=colors)
    axes[0].axhline(bc_thr, color="red", linestyle="--", linewidth=1.2, label="mean + 2*std")
    axes[0].set_title("Betweenness Centrality (Functions)")
    axes[0].set_xticks(range(len(names)))
    axes[0].set_xticklabels(names, rotation=70, ha="right", fontsize=8)
    axes[0].legend()

    # PageRank
    names2 = [k.replace("FUNC_", "") for k, _ in pr_items]
    vals2 = [v for _, v in pr_items]
    colors2 = ["#F39C12" if v >= np.quantile(pr_vals, 0.8) else "#2ECC71" for v in vals2]
    axes[1].bar(range(len(vals2)), vals2, color=colors2)
    axes[1].axhline(pr_thr, color="darkorange", linestyle="--", linewidth=1.2, label="mean + 2*std")
    axes[1].set_title("PageRank (Functions)")
    axes[1].set_xticks(range(len(names2)))
    axes[1].set_xticklabels(names2, rotation=70, ha="right", fontsize=8)
    axes[1].legend()

    plt.tight_layout()
    out = Path(output_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    plt.savefig(out, dpi=220)
    plt.close(fig)
