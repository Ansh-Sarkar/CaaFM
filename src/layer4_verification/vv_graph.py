"""Layer 4 Verification and Validation graph model."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

from pyvis.network import Network

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex
from src.layer4_verification.misra_checker import MISRAChecker


class VVLayer:
    """
    Layer 4 (HV): The Verification & Validation Layer.
    """

    def __init__(self, hypergraph: ComplianceHypergraph):
        self.hc = hypergraph
        self.manifest: dict = {}

    def load_from_checker(self, checker: MISRAChecker) -> None:
        """
        Convert MISRA checker results to V&V layer nodes and edges.
        """
        violations = checker.check_all()
        src_root = Path(checker.parser.source_dir).parent
        manifest_path = src_root / "module_manifest.json"
        if manifest_path.exists():
            self.manifest = json.loads(manifest_path.read_text(encoding="utf-8"))

        self.hc.add_vertex(
            HyperVertex(
                "AR_MISRA_STATIC_001",
                "AnalysisReport",
                "vv",
                {"tool": "MISRA_Checker", "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat()},
            )
        )

        for v in violations:
            vid = f"VIO_{v['file'].replace('.', '_')}_{v['line']}_{v['rule_id'].replace('.', '_')}"
            if vid not in self.hc.vertices:
                self.hc.add_vertex(
                    HyperVertex(
                        vid,
                        "MISRAViolation",
                        "vv",
                        {
                            "rule_id": v["rule_id"],
                            "file": v["file"],
                            "line": v["line"],
                            "severity": v["severity"],
                            "description": v["description"],
                        },
                    )
                )
            source_id = f"COMP_{v['file']}"
            rule_node = f"Rule_{v['rule_id'].replace('.', '_')}"
            members = {"AR_MISRA_STATIC_001", vid, source_id}
            if rule_node in self.hc.vertices:
                members.add(rule_node)
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HV_DET_{vid}",
                    etype="Detects",
                    vertices=members,
                )
            )

        for tc in self.manifest.get("test_cases", []):
            tc_id = tc["id"]
            tr_id = f"TR_{tc_id}"
            self.hc.add_vertex(
                HyperVertex(tc_id, "TestCase", "vv", {"name": tc["name"], "covers": tc["covers"]})
            )
            self.hc.add_vertex(
                HyperVertex(
                    tr_id,
                    "TestResult",
                    "vv",
                    {"expected": tc["expected"], "status": tc["expected"], "timestamp": datetime.now(timezone.utc).replace(tzinfo=None).isoformat()},
                )
            )

            llr = tc["covers"]
            func = self._function_for_llr(llr)
            verts = {tc_id, llr, tr_id}
            if func in self.hc.vertices:
                verts.add(func)
            self.hc.add_edge(HyperEdge(eid=f"HV_VER_{tc_id}", etype="Verifies", vertices=verts))

    def _function_for_llr(self, llr_id: str) -> str:
        mapping = {
            "LLR_001": "FUNC_sensor_read",
            "LLR_002": "FUNC_fault_log",
            "LLR_003": "FUNC_trajectory_compute_waypoint",
            "LLR_004": "FUNC_telemetry_build_packet",
            "LLR_005": "FUNC_sensor_self_test",
            "LLR_006": "FUNC_fault_handle_critical",
        }
        return mapping.get(llr_id, "FUNC_main")

    def add_review_records(self) -> None:
        """
        Add synthetic review records and one independence violation.
        """
        reviewers = {
            "Alice": ["sensor_fusion.c", "telemetry.c"],
            "Bob": ["trajectory_calc.c", "fault_handler.c", "main.c"],
        }
        for reviewer, authored in reviewers.items():
            rid = f"RVW_{reviewer}"
            if rid not in self.hc.vertices:
                self.hc.add_vertex(
                    HyperVertex(rid, "Reviewer", "vv", {"name": reviewer, "authored_files": authored})
                )

        review_records = [
            ("RR_001", "Alice", "sensor_fusion.c"),  # deliberate independence violation
            ("RR_002", "Bob", "telemetry.c"),
            ("RR_003", "Alice", "trajectory_calc.c"),
            ("RR_004", "Bob", "main.c"),
        ]
        for rec_id, reviewer, src in review_records:
            ts = datetime.now(timezone.utc).replace(tzinfo=None).isoformat()
            self.hc.add_vertex(HyperVertex(rec_id, "ReviewRecord", "vv", {"timestamp": ts}))
            source = f"COMP_{src}"
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HV_REV_{rec_id}",
                    etype="Reviews",
                    vertices={rec_id, f"RVW_{reviewer}", source},
                    attributes={"timestamp": ts},
                )
            )

    def check_stale_evidence(self) -> list[str]:
        """
        Find Verifies hyperedges where code component timestamp > test result timestamp.
        """
        stale: list[str] = []
        component_update: dict[str, str] = {}
        for edge in self.hc.get_edges_by_type("Modified"):
            ts = edge.attributes.get("timestamp")
            comps = [v for v in edge.vertices if v.startswith("COMP_")]
            if ts and comps:
                component_update[comps[0]] = max(component_update.get(comps[0], ts), ts)

        for edge in self.hc.get_edges_by_type("Verifies"):
            tc = next((v for v in edge.vertices if v.startswith("TC_")), None)
            tr = next((v for v in edge.vertices if v.startswith("TR_")), None)
            comp = next((v for v in edge.vertices if v.startswith("COMP_")), None)
            if tc and tr and comp and tr in self.hc.vertices:
                tr_ts = self.hc.vertices[tr].attributes.get("timestamp", "")
                comp_ts = component_update.get(comp, "")
                if comp_ts and tr_ts and comp_ts > tr_ts:
                    stale.append(tc)
        return sorted(list(set(stale)))

    def compute_test_coverage(self) -> dict:
        """
        Compute test coverage and violation distribution.
        """
        requirements = [v.vid for v in self.hc.get_vertices_by_type("LLR")]
        covered = set()
        pass_count = 0
        total_results = 0
        for edge in self.hc.get_edges_by_type("Verifies"):
            llrs = [v for v in edge.vertices if v.startswith("LLR_")]
            for llr in llrs:
                covered.add(llr)
            tr = next((v for v in edge.vertices if v.startswith("TR_")), None)
            if tr and tr in self.hc.vertices:
                total_results += 1
                if self.hc.vertices[tr].attributes.get("status") == "PASS":
                    pass_count += 1

        by_rule: dict[str, int] = {}
        for vio in self.hc.get_vertices_by_type("MISRAViolation"):
            rid = vio.attributes.get("rule_id", "UNKNOWN")
            by_rule[rid] = by_rule.get(rid, 0) + 1

        total_req = len(requirements)
        covered_req = len(covered)
        return {
            "total_requirements": total_req,
            "covered_requirements": covered_req,
            "coverage_pct": round((covered_req / total_req * 100.0) if total_req else 0.0, 2),
            "uncovered_requirements": sorted(list(set(requirements) - covered)),
            "test_pass_rate": round((pass_count / total_results * 100.0) if total_results else 0.0, 2),
            "violations_by_rule": by_rule,
        }

    def visualize(self, output_path: str) -> None:
        """
        Bipartite style view: test ↔ requirement + violations.
        """
        net = Network(height="900px", width="100%", directed=True, bgcolor="#0E1117", font_color="#FFFFFF")
        for tc in self.hc.get_vertices_by_type("TestCase"):
            net.add_node(tc.vid, label=tc.vid, color="#3498DB", shape="dot")
        for llr in self.hc.get_vertices_by_type("LLR"):
            net.add_node(llr.vid, label=llr.vid, color="#2ECC71", shape="box")
        for tr in self.hc.get_vertices_by_type("TestResult"):
            color = "#2ECC71" if tr.attributes.get("status") == "PASS" else "#E74C3C"
            net.add_node(tr.vid, label=tr.vid, color=color, shape="diamond")
        for vio in self.hc.get_vertices_by_type("MISRAViolation"):
            net.add_node(vio.vid, label=vio.attributes.get("rule_id", "VIO"), color="#FF0000", shape="star")

        for edge in self.hc.edges.values():
            if edge.etype in {"Verifies", "Detects"}:
                members = list(edge.vertices)
                if len(members) == 2:
                    net.add_edge(members[0], members[1], label=edge.etype)
                else:
                    he = f"HE::{edge.eid}"
                    net.add_node(he, label=edge.etype, color="#F39C12", shape="box")
                    for m in members:
                        net.add_edge(he, m)
        net.write_html(output_path)
