"""Streamlit dashboard for CaaFM end-to-end demo."""

from __future__ import annotations

import json
from pathlib import Path
import subprocess
import time

import pandas as pd
import plotly.express as px
import streamlit as st

from dashboard.components.c3_viz import render_c3_chart_live, render_layer_stats, render_violation_card

st.set_page_config(page_title="CaaFM Dashboard", page_icon=":satellite:", layout="wide")

st.markdown(
    """
<style>
.stApp { background-color: #0D1117; color: #E6EDF3; }
.accent { color: #00D4FF; }
[data-testid="stSidebar"] { background-color: #161B22; }
</style>
""",
    unsafe_allow_html=True,
)


def _load_results() -> dict:
    path = Path("data/artifacts/pipeline_results.json")
    if not path.exists():
        return {}
    return json.loads(path.read_text(encoding="utf-8"))


results = _load_results()
misra = results.get("misra", {})
violations = misra.get("violations", [])
c3 = results.get("c3", {})
scores = c3.get("scores", [])
baseline_stats = c3.get("baseline_stats", {"mu_baseline": 0.0, "sigma_baseline": 0.0, "ucl": 0.0, "lcl": 0.0})

st.sidebar.markdown("## CaaFM v1.0")
page = st.sidebar.radio(
    "Navigation",
    [
        "Overview",
        "Hypergraph Explorer",
        "MISRA Checker",
        "C3 Live Chart",
        "LTL Process Compliance",
        "RCA",
        "Reports",
    ],
)
if st.sidebar.button("Run Pipeline"):
    with st.spinner("Running pipeline..."):
        proc = subprocess.run(
            ["python", "-m", "src.pipeline.run_pipeline", "--module-dir", "data/dummy_module"],
            capture_output=True,
            text=True,
            check=False,
        )
    if proc.returncode == 0:
        st.sidebar.success("Pipeline complete.")
        st.rerun()
    else:
        st.sidebar.error(f"Pipeline failed:\n{proc.stderr}")


if page == "Overview":
    st.title("NavComputer_v1 | DAL-A | MISRA-C 2012 Compliance Status")
    score = misra.get("score", {})
    compliance = float(score.get("compliance_percentage", 0.0))
    vcount = len(violations)
    coverage = float(results.get("coverage", {}).get("coverage_pct", 0.0))
    anomalies = sum(1 for s in scores if s.get("above_ucl"))
    c1, c2, c3c, c4 = st.columns(4)
    c1.metric("Compliance Score", f"{compliance:.1f}%")
    c2.metric("MISRA Violations", str(vcount))
    c3c.metric("Test Coverage", f"{coverage:.1f}%")
    c4.metric("Process Anomalies", str(anomalies))

    left, right = st.columns(2)
    with left:
        radar_metrics = {
            "traceability_coverage": results.get("traceability", {}).get("coverage_pct", 0.0),
            "test_coverage": coverage,
            "misra_compliance": compliance,
            "review_independence": 70.0,
            "ltl_process_adherence": 100.0 if results.get("ltl", {}).get("overall_process_compliant") else 55.0,
            "temporal_compliance": 100.0 if anomalies == 0 else 50.0,
        }
        labels = list(radar_metrics.keys())
        vals = list(radar_metrics.values())
        radar_df = pd.DataFrame({"dimension": labels, "value": vals})
        fig = px.line_polar(radar_df, r="value", theta="dimension", line_close=True, template="plotly_dark")
        fig.update_traces(fill="toself")
        st.plotly_chart(fig, use_container_width=True)
    with right:
        if violations:
            sdf = pd.DataFrame(violations)
            sun = px.sunburst(sdf, path=["file", "severity", "rule_id"], values=[1] * len(sdf), template="plotly_dark")
            st.plotly_chart(sun, use_container_width=True)
        else:
            st.info("No violations found.")

    st.subheader("Quick Findings")
    if violations:
        st.dataframe(pd.DataFrame(violations).head(5), use_container_width=True)
    else:
        st.write("No critical issues yet.")

elif page == "Hypergraph Explorer":
    st.title("Hypergraph Explorer")
    layers = ["normative", "specification", "implementation", "vv", "process"]
    layer = st.sidebar.radio("Layer Selector", layers, index=0)
    summary = results.get("hypergraph_summary", {})
    node_count = summary.get("nodes_by_layer", {}).get(layer, 0)
    edge_count = summary.get("edge_count", 0)
    render_layer_stats(layer.title(), node_count, edge_count, summary.get("edges_by_type", {}))
    node_search = st.text_input("Node search")
    if node_search:
        st.info(f"Search highlight for '{node_search}' is available in generated PyVis files.")
    viz_file = Path(f"data/reports/{layer}_layer.html")
    if viz_file.exists():
        st.components.v1.html(viz_file.read_text(encoding="utf-8"), height=700, scrolling=True)
    else:
        st.warning(f"No pre-rendered view for {layer}.")
    heatmap = Path("data/reports/layer_heatmap.html")
    if heatmap.exists():
        st.subheader("Cross-layer Density")
        st.components.v1.html(heatmap.read_text(encoding="utf-8"), height=550, scrolling=True)

elif page == "MISRA Checker":
    st.title("MISRA Checker")
    df = pd.DataFrame(violations)
    if df.empty:
        st.info("No violations available. Run pipeline first.")
    else:
        f_file = st.selectbox("Filter by file", ["ALL"] + sorted(df["file"].unique().tolist()))
        f_cat = st.selectbox("Filter by category", ["ALL"] + sorted(df["severity"].unique().tolist()))
        f_rule = st.selectbox("Filter by rule", ["ALL"] + sorted(df["rule_id"].unique().tolist()))
        dff = df.copy()
        if f_file != "ALL":
            dff = dff[dff["file"] == f_file]
        if f_cat != "ALL":
            dff = dff[dff["severity"] == f_cat]
        if f_rule != "ALL":
            dff = dff[dff["rule_id"] == f_rule]
        st.dataframe(dff, use_container_width=True)
        st.subheader("Violation Cards")
        for _, row in dff.head(6).iterrows():
            render_violation_card(row.to_dict())
        sel = st.selectbox("Code snippet viewer", dff.index.tolist())
        item = dff.loc[sel]
        fpath = Path("data/dummy_module/src") / item["file"]
        if fpath.exists():
            lines = fpath.read_text(encoding="utf-8").splitlines()
            lo = max(1, int(item["line"]) - 3)
            hi = min(len(lines), int(item["line"]) + 3)
            snippet = "\n".join(f"{i+1:4d}: {lines[i]}" for i in range(lo - 1, hi))
            st.code(snippet, language="c")
        st.checkbox("Suppression toggle (simulated)")

elif page == "C3 Live Chart":
    st.title("Compliance Control Chart (C3) — Process Layer Anomaly Monitor")
    if not scores:
        st.warning("No C3 scores found. Run pipeline first.")
    else:
        fig = render_c3_chart_live(scores, baseline_stats)
        ph = st.empty()
        ph.plotly_chart(fig, use_container_width=True)

        st.subheader("Simulated Live Feed")
        if st.button("Start Live Simulation"):
            current = []
            for point in scores:
                current.append(point)
                ph.plotly_chart(render_c3_chart_live(current, baseline_stats), use_container_width=True)
                time.sleep(0.5)

        b1, b2, b3 = st.columns(3)
        b1.metric("mu", f"{baseline_stats['mu_baseline']:.4f}")
        b2.metric("sigma", f"{baseline_stats['sigma_baseline']:.4f}")
        b3.metric("UCL", f"{baseline_stats['ucl']:.4f}")
        st.subheader("Anomaly Log")
        st.dataframe(pd.DataFrame([s for s in scores if s.get("above_ucl")]), use_container_width=True)

elif page == "LTL Process Compliance":
    st.title("LTL Process Compliance")
    ltl = results.get("ltl", {})
    for rule_id in ["LTL_001", "LTL_002", "LTL_003"]:
        card = ltl.get(rule_id, {"violation_count": 0, "compliant_count": 0, "violations": []})
        color = "#2EA043" if card["violation_count"] == 0 else "#F85149"
        st.markdown(
            f"<div style='background:#161B22;padding:10px;border-left:4px solid {color};'>"
            f"<b>{rule_id}</b> | violations={card['violation_count']} | compliant={card['compliant_count']}</div>",
            unsafe_allow_html=True,
        )
    events = results.get("c3", {}).get("scores", [])
    if events:
        timeline_df = pd.DataFrame(events)
        timeline_df["artifact"] = timeline_df["window_name"]
        tfig = px.scatter(
            timeline_df,
            x="timestamp_start",
            y="artifact",
            color=timeline_df["above_ucl"].map({True: "violation", False: "normal"}),
            template="plotly_dark",
            title="Timeline of Process Windows",
        )
        st.plotly_chart(tfig, use_container_width=True)
    st.image("https://dummyimage.com/1200x200/1f2937/00d4ff&text=Expected+Flow:+COMMIT%E2%86%92MISRA%E2%86%92REVIEW%E2%86%92TEST", caption="Expected vs actual process flow")

elif page == "RCA":
    st.title("Root Cause Analysis")
    test_case = st.selectbox("Failure selector", ["TC_006"])
    if st.button("Run RCA"):
        rca = results.get("rca", {})
        steps = [
            ("Step 1", rca.get("step1_localization", {})),
            ("Step 2", rca.get("step2_backward_trace", {})),
            ("Step 3", rca.get("step3_effect_radius", {})),
            ("Step 4", rca.get("step4_temporal_context", {})),
            ("Step 5", rca.get("step5_engineers", {})),
        ]
        for title, payload in steps:
            with st.expander(title, expanded=True):
                st.json(payload)
                time.sleep(0.2)
        st.success(rca.get("root_cause_hypothesis", "No hypothesis generated"))
        st.write("Recommended actions:")
        for action in rca.get("recommended_actions", []):
            st.write(f"- {action}")
        st.info("MTTD Comparison: Traditional ~3 days | CaaFM 0.3 seconds")

elif page == "Reports":
    st.title("Reports")
    html_path = Path("data/reports/compliance_report.html")
    json_path = Path("data/artifacts/pipeline_results.json")
    owl_path = Path("ontology/misra_c_dcco.owl")
    if html_path.exists():
        st.download_button("Download HTML report", data=html_path.read_bytes(), file_name="compliance_report.html")
    if json_path.exists():
        st.download_button("Download JSON data", data=json_path.read_bytes(), file_name="pipeline_results.json")
    if owl_path.exists():
        st.download_button("Download OWL ontology", data=owl_path.read_bytes(), file_name="misra_c_dcco.owl")
    st.subheader("Generated Artifacts")
    st.write(sorted(str(p) for p in Path("data/reports").glob("*")))
