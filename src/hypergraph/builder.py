"""End-to-end builder for the 5-layer CaaFM ComplianceHypergraph."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import yaml

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex
from src.layer1_normative.misra_ontology import NormativeLayer
from src.layer1_normative.misra_rules import MISRA_RULES_DB
from src.layer2_specification.spec_graph import SpecificationLayer
from src.layer3_implementation.c_parser import CParser
from src.layer3_implementation.impl_graph import ImplementationLayer
from src.layer4_verification.misra_checker import MISRAChecker
from src.layer4_verification.vv_graph import VVLayer
from src.layer5_process.process_graph import ProcessLayer


class HypergraphBuilder:
    """
    Orchestrates construction of the full 5-layer ComplianceHypergraph (HC).
    """

    def __init__(self, config_path: str = "config/config.yaml"):
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)
        self.hc = ComplianceHypergraph()
        self._summary_cache: dict[str, Any] = {}

    def _ingest_normative_layer(self) -> None:
        nl = NormativeLayer()
        nl.build()
        exported = nl.export_to_dict()

        for node_id, attrs in exported["nodes"].items():
            ntype = attrs.get("node_type", "NormativeNode")
            self.hc.add_vertex(HyperVertex(node_id, ntype, "normative", attrs))

        for i, edge in enumerate(exported["binary_edges"]):
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HN_BIN_{i:05d}",
                    etype=edge.get("edge_type", "Contains"),
                    vertices={edge["src"], edge["dst"]},
                )
            )

        for he_id, he in exported["hyperedges"].items():
            members = set(he["members"])
            if len(members) >= 2:
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"HN_{he_id}",
                        etype=he["meta"].get("type", "Governs"),
                        vertices=members,
                        attributes=he["meta"],
                    )
                )

    def build_full(self, module_dir: str) -> ComplianceHypergraph:
        """
        Orchestrate the full build sequence.
        """
        module_path = Path(module_dir)
        manifest_path = module_path / "module_manifest.json"
        source_dir = module_path / "src"

        self._ingest_normative_layer()

        parser = CParser(str(source_dir))
        parser.parse_all()

        spec = SpecificationLayer(self.hc)
        spec.load_from_manifest(str(manifest_path))

        impl = ImplementationLayer(self.hc)
        impl.build_from_parser(parser)

        checker = MISRAChecker(parser, MISRA_RULES_DB)
        violations = checker.check_all()

        vv = VVLayer(self.hc)
        vv.load_from_checker(checker)
        vv.add_review_records()

        process = ProcessLayer(self.hc)
        events = process.generate_synthetic_process_log(num_events=200)
        process.build_from_events(events)

        self._add_cross_layer_edges(violations, events)

        graph_out = Path("data/graphs/compliance_hypergraph.pkl")
        graph_out.parent.mkdir(parents=True, exist_ok=True)
        self.hc.save(str(graph_out))

        self._summary_cache = {
            "traceability": spec.check_traceability_completeness(),
            "structural": impl.compute_structural_metrics(),
            "unimplemented_requirements": impl.find_unimplemented_requirements(),
            "compliance": checker.compute_compliance_score(),
            "coverage": vv.compute_test_coverage(),
            "stale_evidence": vv.check_stale_evidence(),
            "event_count": len(events),
        }
        return self.hc

    def _add_cross_layer_edges(self, violations: list[dict], events: list[dict]) -> None:
        # Implements edges are already created in implementation layer; reinforce fn-level edges.
        for v in violations:
            rule_node = f"Rule_{v['rule_id'].replace('.', '_')}"
            report = "AR_MISRA_STATIC_001"
            if rule_node in self.hc.vertices and report in self.hc.vertices:
                self.hc.add_edge(
                    HyperEdge(
                        eid=f"X_SAT_{v['file']}_{v['line']}_{v['rule_id'].replace('.', '_')}",
                        etype="SatisfiedBy",
                        vertices={rule_node, report},
                        attributes={"violation_detected": True},
                    )
                )

        latest_ps = sorted([v.vid for v in self.hc.get_vertices_by_type("ProcessStep")])[-1]
        for node_id in list(self.hc.vertices.keys()):
            if node_id == latest_ps:
                continue
            self.hc.add_edge(
                HyperEdge(
                    eid=f"X_PROV_{node_id}",
                    etype="Provenance",
                    vertices={node_id, latest_ps},
                    attributes={"source_events": len(events)},
                )
            )

    def generate_summary_report(self) -> dict:
        """
        Return counts of all nodes and edges per layer and compliance overview.
        """
        nodes_by_layer: dict[str, int] = {}
        for v in self.hc.vertices.values():
            nodes_by_layer[v.layer] = nodes_by_layer.get(v.layer, 0) + 1

        edges_by_type: dict[str, int] = {}
        for e in self.hc.edges.values():
            edges_by_type[e.etype] = edges_by_type.get(e.etype, 0) + 1

        report = {
            "node_count": len(self.hc.vertices),
            "edge_count": len(self.hc.edges),
            "nodes_by_layer": nodes_by_layer,
            "edges_by_type": edges_by_type,
            "hypergraph_density": round(
                len(self.hc.edges) / max(1, len(self.hc.vertices)), 4
            ),
        }
        report.update(self._summary_cache)
        return report
