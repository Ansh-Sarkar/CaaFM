"""Reusable Streamlit rendering helpers for C3 and layer stats."""

from __future__ import annotations

import plotly.graph_objects as go
import streamlit as st


def render_c3_chart_live(scores: list[dict], baseline_stats: dict, new_point: dict = None) -> go.Figure:
    """
    Renders the C3 chart with optional new_point for live simulation.
    """
    rows = list(scores)
    if new_point is not None:
        rows.append(new_point)

    x = list(range(len(rows)))
    y = [r["reconstruction_error"] for r in rows]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=x, y=y, mode="lines+markers", name="Reconstruction Error", line=dict(color="#4DA3FF")))
    fig.add_hline(y=baseline_stats["mu_baseline"], line_dash="dash", line_color="green")
    fig.add_hline(y=baseline_stats["ucl"], line_dash="dash", line_color="red")
    fig.add_hline(y=baseline_stats["lcl"], line_dash="dot", line_color="gray")

    anomaly_x = [i for i, r in enumerate(rows) if r.get("above_ucl", False)]
    anomaly_y = [rows[i]["reconstruction_error"] for i in anomaly_x]
    fig.add_trace(go.Scatter(x=anomaly_x, y=anomaly_y, mode="markers", marker=dict(color="red", size=11), name="Anomaly"))
    fig.update_layout(
        template="plotly_dark",
        title="Compliance Control Chart (C3)",
        xaxis_title="Window",
        yaxis_title="Reconstruction Error",
        height=450,
    )
    return fig


def render_layer_stats(layer_name: str, node_count: int, edge_count: int, node_types: dict) -> None:
    """Renders a styled Streamlit panel for one layer's statistics."""
    st.markdown(
        f"""
        <div style="background:#161B22;padding:12px;border-radius:10px;border:1px solid #30363D;">
        <h4 style="margin:0;color:#00D4FF;">{layer_name}</h4>
        <p style="margin:4px 0;">Nodes: <b>{node_count}</b> | Edges: <b>{edge_count}</b></p>
        <p style="margin:4px 0;">Types: {node_types}</p>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_violation_card(violation: dict) -> None:
    """Renders a single MISRA violation as a styled Streamlit card."""
    st.markdown(
        f"""
        <div style="background:#2D1117;border-left:4px solid #F85149;padding:10px;border-radius:8px;margin-bottom:8px;">
          <b>{violation.get("rule_id","?")}</b> | {violation.get("severity","?")}<br/>
          <span style="color:#8B949E;">{violation.get("file","")}:{violation.get("line","")}</span><br/>
          {violation.get("description","")}
        </div>
        """,
        unsafe_allow_html=True,
    )
