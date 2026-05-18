"""Layer 3 implementation graph builder."""

from __future__ import annotations

import numpy as np
from pyvis.network import Network

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex
from src.layer3_implementation.c_parser import CParser


class ImplementationLayer:
    """
    Layer 3 (HI): The Implementation Layer.
    """

    def __init__(self, hypergraph: ComplianceHypergraph):
        self.hc = hypergraph
        self._function_metrics: dict[str, dict] = {}

    def build_from_parser(self, parser: CParser) -> None:
        """
        Convert parser output into hypergraph nodes and edges.
        """
        parsed = parser.parse_all()
        metrics = parser.compute_metrics()
        self._function_metrics = metrics["per_function"]

        for file_name, pdata in parsed.items():
            comp_id = f"COMP_{file_name}"
            self.hc.add_vertex(
                HyperVertex(
                    comp_id,
                    "CodeComponent",
                    "implementation",
                    {
                        "file": file_name,
                        "LinesOfCode": metrics["per_file"][file_name]["LinesOfCode"],
                        "CyclomaticComplexity": metrics["per_file"][file_name]["AvgCyclomaticComplexity"],
                        "DAL_Level": "DAL_A",
                    },
                )
            )

            for fn in pdata["functions"]:
                fn_id = f"FUNC_{fn['name']}"
                fn_metrics = self._function_metrics.get(fn["name"], {})
                self.hc.add_vertex(
                    HyperVertex(
                        fn_id,
                        "Function",
                        "implementation",
                        {
                            "file": file_name,
                            "start_line": fn["start_line"],
                            "end_line": fn["end_line"],
                            "LinesOfCode": fn["lines_of_code"],
                            "CyclomaticComplexity": fn["cyclomatic_complexity"],
                            "Coupling": fn_metrics.get("Coupling", 0),
                        },
                    )
                )
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"HI_IMPL_{comp_id}_{fn_id}",
                        etype="Implements",
                        vertices={comp_id, fn_id},
                    )
                )

            for gvar in pdata["global_variables"]:
                var_id = f"VAR_{file_name}_{gvar['name']}"
                self.hc.add_vertex(
                    HyperVertex(
                        var_id,
                        "Variable",
                        "implementation",
                        {
                            "type": gvar["type"],
                            "is_static": gvar["is_static"],
                            "line": gvar["line"],
                        },
                    )
                )
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"HI_VAR_{comp_id}_{var_id}",
                        etype="Defines",
                        vertices={comp_id, var_id},
                    )
                )

            for fn in pdata["functions"]:
                caller = f"FUNC_{fn['name']}"
                for callee_name in fn["calls"]:
                    callee = f"FUNC_{callee_name}"
                    if callee not in self.hc.vertices:
                        continue
                    self.hc.add_edge(
                        HyperEdge(
                            eid=f"HI_CALL_{caller}_{callee}",
                            etype="Calls",
                            vertices={caller, callee},
                            attributes={"call_site_line": fn["start_line"]},
                        )
                    )

            for include in pdata["includes"]:
                include_comp = f"COMP_{include.replace('/', '_')}"
                if include_comp not in self.hc.vertices:
                    self.hc.add_vertex(
                        HyperVertex(include_comp, "Interface", "implementation", {"include": include})
                    )
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"HI_DEP_{comp_id}_{include_comp}",
                        etype="DependsOn",
                        vertices={comp_id, include_comp},
                    )
                )

            self._add_requirement_implementation_links(file_name, pdata)

    def _add_requirement_implementation_links(self, file_name: str, pdata: dict) -> None:
        mapping = {
            "sensor_fusion.c": ["LLR_001", "LLR_005"],
            "fault_handler.c": ["LLR_002", "LLR_006"],
            "trajectory_calc.c": ["LLR_003"],
            "telemetry.c": ["LLR_004"],
            "main.c": ["LLR_001", "LLR_002", "LLR_003", "LLR_004"],
        }
        comp_id = f"COMP_{file_name}"
        for llr in mapping.get(file_name, []):
            if llr in self.hc.vertices and comp_id in self.hc.vertices:
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"X_IMPL_{llr}_{comp_id}",
                        etype="Implements",
                        vertices={llr, comp_id},
                    )
                )
        for fn in pdata["functions"]:
            fn_id = f"FUNC_{fn['name']}"
            for rid in fn.get("violations_annotated", []):
                llr = "LLR_001"
                if rid in {"R2.1", "R2.2", "R11.3"}:
                    llr = "LLR_002"
                elif rid in {"R1.3", "R10.3", "R15.5"}:
                    llr = "LLR_003"
                elif rid in {"R8.4", "R17.3"}:
                    llr = "LLR_004"
                if llr in self.hc.vertices:
                    self.hc.add_edge(
                        HyperEdge(
                            eid=f"X_IMPL_FN_{llr}_{fn_id}_{rid}",
                            etype="Implements",
                            vertices={llr, fn_id},
                            attributes={"rule_hint": rid},
                        )
                    )

    def compute_structural_metrics(self) -> dict:
        """
        Compute centrality and hotspot information.
        """
        bc = self.hc.betweenness_centrality()
        pr = self.hc.pagerank()
        function_ids = [v.vid for v in self.hc.get_vertices_by_type("Function")]

        fn_cent = np.array([bc.get(fid, 0.0) for fid in function_ids], dtype=float)
        mean = float(fn_cent.mean()) if len(fn_cent) else 0.0
        std = float(fn_cent.std()) if len(fn_cent) else 0.0
        threshold = mean + (2.0 * std)
        hotspots = [fid for fid in function_ids if bc.get(fid, 0.0) > threshold]

        component_scores = {}
        for comp in self.hc.get_vertices_by_type("CodeComponent"):
            coupling = 0
            for edge in self.hc.edges.values():
                if comp.vid in edge.vertices and edge.etype in {"Calls", "DependsOn"}:
                    coupling += 1
            component_scores[comp.vid] = coupling

        return {
            "betweenness_centrality": {fid: bc.get(fid, 0.0) for fid in function_ids},
            "pagerank": {fid: pr.get(fid, 0.0) for fid in function_ids},
            "coupling_score": component_scores,
            "hotspots": hotspots,
        }

    def find_unimplemented_requirements(self) -> list[str]:
        """
        Return LLR IDs that have no Implements edge in the hypergraph.
        """
        dangling = self.hc.find_dangling_vertices("LLR", "Implements")
        return sorted(dangling)

    def visualize(self, output_path: str) -> None:
        """
        PyVis interactive HTML for code structure.
        """
        net = Network(height="900px", width="100%", directed=True, bgcolor="#101114", font_color="#FFFFFF")
        metrics = self.compute_structural_metrics()
        hotspots = set(metrics["hotspots"])

        fn_nodes = {v.vid: v for v in self.hc.get_vertices_by_type("Function")}
        for vid, v in fn_nodes.items():
            cc = float(v.attributes.get("CyclomaticComplexity", 1))
            loc = int(v.attributes.get("LinesOfCode", 5))
            intensity = min(255, int(40 + cc * 25))
            color = f"rgb({intensity}, {255 - min(200, intensity)}, 80)"
            if vid in hotspots:
                color = "#FF0000"
            net.add_node(vid, label=vid.replace("FUNC_", ""), color=color, size=max(10, min(40, loc)))

        for comp in self.hc.get_vertices_by_type("CodeComponent"):
            net.add_node(comp.vid, label=comp.vid.replace("COMP_", ""), color="#3498DB", shape="box")

        for edge in self.hc.edges.values():
            if edge.etype in {"Calls", "DependsOn", "Implements"}:
                members = list(edge.vertices)
                if len(members) == 2:
                    net.add_edge(members[0], members[1], width=max(1, int(edge.weight)))

        net.write_html(output_path)
