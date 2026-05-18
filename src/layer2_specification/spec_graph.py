"""Layer 2 specification graph construction for CaaFM."""

from __future__ import annotations

import json
from pathlib import Path

from pyvis.network import Network

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex


class SpecificationLayer:
    """
    Layer 2 (HS): The System Specification Layer.
    """

    def __init__(self, hypergraph: ComplianceHypergraph):
        self.hc = hypergraph
        self.manifest: dict = {}

    def load_from_manifest(self, manifest_path: str) -> None:
        """
        Parse module_manifest.json and populate the spec layer.
        """
        with open(manifest_path, "r", encoding="utf-8") as f:
            self.manifest = json.load(f)

        self.hc.add_vertex(
            HyperVertex(
                vid="REQ_SYSTEM_NAV",
                vtype="SystemRequirement",
                layer="specification",
                attributes={"text": "Flight computer navigation and compliance objectives"},
            )
        )

        reqs = self.manifest.get("requirements", [])
        hlrs = [r for r in reqs if r["id"].startswith("HLR")]
        llrs = [r for r in reqs if r["id"].startswith("LLR")]

        for hlr in hlrs:
            self.hc.add_vertex(
                HyperVertex(hlr["id"], "HLR", "specification", {"text": hlr["text"]})
            )
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HS_ALLOC_{hlr['id']}",
                    etype="AllocatedTo",
                    vertices={"REQ_SYSTEM_NAV", hlr["id"]},
                )
            )

        for llr in llrs:
            self.hc.add_vertex(
                HyperVertex(
                    llr["id"],
                    "LLR",
                    "specification",
                    {"text": llr["text"], "traces_to": llr.get("traces_to")},
                )
            )
            if llr.get("traces_to"):
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"HS_DECOMP_{llr['id']}_{llr['traces_to']}",
                        etype="DecomposesInto",
                        vertices={llr["id"], llr["traces_to"]},
                    )
                )

        self.add_safety_goals()

        for llr in llrs:
            hlr_id = llr.get("traces_to")
            if hlr_id is None:
                continue
            sg = self._pick_safety_goal_for_requirement(llr["text"])
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HS_TRACE_{llr['id']}",
                    etype="Traces",
                    vertices={llr["id"], hlr_id, sg},
                )
            )

    def _pick_safety_goal_for_requirement(self, req_text: str) -> str:
        text = req_text.lower()
        if "fault" in text:
            return "SG_002"
        if "trajectory" in text or "position" in text:
            return "SG_003"
        return "SG_001"

    def add_safety_goals(self) -> None:
        """
        Add synthetic safety goals for the nav module.
        """
        goals = {
            "SG_001": "No loss of navigation data during flight",
            "SG_002": "All faults must be detected within 100ms",
            "SG_003": "Position error must not exceed 10m",
        }
        hazards = {
            "HZ_001": "Navigation state corruption",
            "HZ_002": "Undetected critical fault",
            "HZ_003": "Trajectory divergence",
        }
        mitigates = {
            "HZ_001": ["HLR_001", "LLR_001", "LLR_005"],
            "HZ_002": ["HLR_002", "LLR_002", "LLR_006"],
            "HZ_003": ["HLR_003", "LLR_003"],
        }

        for gid, text in goals.items():
            if gid not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(gid, "SafetyGoal", "specification", {"text": text}))

        for hid, text in hazards.items():
            if hid not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(hid, "Hazard", "specification", {"text": text}))

        for hid, req_ids in mitigates.items():
            for req in req_ids:
                if req in self.hc.vertices:
                    self.hc.add_edge(
                        HyperEdge(
                            eid=f"HS_MIT_{hid}_{req}",
                            etype="Mitigates",
                            vertices={hid, req},
                        )
                    )

    def check_traceability_completeness(self) -> dict:
        traced: set[str] = set()
        total_llr = 0
        for vertex in self.hc.get_vertices_by_type("LLR"):
            total_llr += 1
            for edge in self.hc.get_edges_by_type("DecomposesInto"):
                if vertex.vid in edge.vertices:
                    traced.add(vertex.vid)
                    break
        dangling = sorted(
            [v.vid for v in self.hc.get_vertices_by_type("LLR") if v.vid not in traced]
        )
        coverage = (len(traced) / total_llr * 100.0) if total_llr else 0.0
        return {
            "total_llr": total_llr,
            "traced_llr": len(traced),
            "dangling_llr": dangling,
            "coverage_pct": round(coverage, 2),
        }

    def visualize(self, output_path: str) -> None:
        """PyVis interactive HTML: requirements hierarchy tree + safety links."""
        net = Network(height="850px", width="100%", directed=True, bgcolor="#101418", font_color="#FFFFFF")
        color_by_type = {
            "SystemRequirement": "#F1C40F",
            "HLR": "#3498DB",
            "LLR": "#2ECC71",
            "SafetyGoal": "#8E44AD",
            "Hazard": "#E74C3C",
        }

        spec_nodes = [v for v in self.hc.vertices.values() if v.layer == "specification"]
        for node in spec_nodes:
            net.add_node(
                node.vid,
                label=node.vid,
                title=node.attributes.get("text", node.vid),
                color=color_by_type.get(node.vtype, "#95A5A6"),
            )

        for edge in self.hc.edges.values():
            if edge.etype not in {"AllocatedTo", "DecomposesInto", "Traces", "Mitigates"}:
                continue
            members = list(edge.vertices)
            if len(members) == 2:
                net.add_edge(members[0], members[1], label=edge.etype)
            else:
                he_node = f"HE::{edge.eid}"
                net.add_node(he_node, label=edge.etype, shape="box", color="#F39C12")
                for m in members:
                    net.add_edge(he_node, m)

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        net.write_html(output_path)
