"""Normative Layer graph/hypergraph builder for MISRA-C:2012."""

from __future__ import annotations

from dataclasses import asdict
from pathlib import Path
from typing import Any

import hypernetx as hnx
import networkx as nx
import numpy as np
from pyvis.network import Network

from .misra_rules import MISRARule, MISRA_RULES_DB, MISRACategory


class NormativeLayer:
    """
    Layer 1 (HN): The Normative/Compliance Layer.
    Encodes MISRA-C 2012 as a computable heterogeneous hypergraph.

    Node types: Standard, Directive, Rule, RuleCategory, Objective,
                ArtifactType, DALLevel, CheckActivity
    Edge types: Contains, Requires, Governs, SatisfiedBy, AppliesTo
    """

    def __init__(self) -> None:
        self.G = nx.MultiDiGraph()
        self.H: hnx.Hypergraph | None = None
        self.nodes: dict[str, dict[str, Any]] = {}
        self.hyperedges: dict[str, set[str]] = {}

    def _add_node(self, node_id: str, **attrs: Any) -> None:
        self.nodes[node_id] = attrs
        self.G.add_node(node_id, **attrs)

    def _add_edge(self, src: str, dst: str, edge_type: str, **attrs: Any) -> None:
        self.G.add_edge(src, dst, key=edge_type, edge_type=edge_type, **attrs)

    def _add_hyperedge(self, edge_id: str, members: set[str], edge_type: str, **attrs: Any) -> None:
        self.hyperedges[edge_id] = set(members)
        self.G.graph.setdefault("hyperedge_meta", {})[edge_id] = {"type": edge_type, **attrs}

    def build(self) -> None:
        """Populate the graph from MISRA_RULES_DB."""

        self.G.clear()
        self.nodes.clear()
        self.hyperedges.clear()

        self._add_node(
            "MISRA_C_2012",
            node_type="Standard",
            label="MISRA-C:2012",
            version="2012",
        )

        for category in MISRACategory:
            node_id = f"Category_{category.name}"
            self._add_node(node_id, node_type="RuleCategory", label=category.value.title(), category=category.value)
            self._add_edge("MISRA_C_2012", node_id, "Contains")

        for dal in ["DAL_A", "DAL_B", "DAL_C", "DAL_D"]:
            self._add_node(dal, node_type="DALLevel", label=dal)
            self._add_edge("MISRA_C_2012", dal, "AppliesTo")

        artifact_types = [
            "SourceFile",
            "HeaderFile",
            "TestCase",
            "ReviewRecord",
            "BuildScript",
            "RequirementSpec",
            "StaticAnalysisReport",
        ]
        for artifact in artifact_types:
            self._add_node(artifact, node_type="ArtifactType", label=artifact)

        check_activities = [
            "CheckActivity_TypeCheck",
            "CheckActivity_DataFlow",
            "CheckActivity_CallGraph",
            "CheckActivity_ControlFlow",
            "CheckActivity_StdLibAudit",
            "CheckActivity_PreprocessorAudit",
            "CheckActivity_TraceabilityReview",
        ]
        for act in check_activities:
            self._add_node(act, node_type="CheckActivity", label=act.replace("CheckActivity_", ""))

        for rule in MISRA_RULES_DB.values():
            rule_node = f"Rule_{rule.rule_id.replace('.', '_')}"
            category_node = f"Category_{rule.category.name}"

            self._add_node(
                rule_node,
                node_type="Rule",
                rule_id=rule.rule_id,
                category=rule.category.value,
                title=rule.title,
                description=rule.description,
                rationale=rule.rationale,
                applicable_dal=rule.applicable_dal,
                cwe_mapping=rule.cwe_mapping,
                detectable=rule.detectable,
                checker_pattern=rule.checker_pattern,
            )
            self._add_edge("MISRA_C_2012", rule_node, "Contains")
            self._add_edge(category_node, rule_node, "Contains")

            for dal in rule.applicable_dal:
                self._add_edge(rule_node, dal, "AppliesTo")

            target_artifacts = {"SourceFile"}
            if rule.rule_id.startswith("R8.") or rule.rule_id.startswith("R20."):
                target_artifacts.add("HeaderFile")
            if rule.rule_id.startswith("R21.") or rule.rule_id.startswith("R22."):
                target_artifacts.add("StaticAnalysisReport")
            if rule.rule_id.startswith("R2.") or rule.rule_id.startswith("R15."):
                target_artifacts.add("TestCase")

            check_activity = "CheckActivity_ControlFlow"
            if rule.rule_id.startswith(("R10.", "R11.", "R18.")):
                check_activity = "CheckActivity_TypeCheck"
            elif rule.rule_id.startswith("R17."):
                check_activity = "CheckActivity_CallGraph"
            elif rule.rule_id.startswith("R20."):
                check_activity = "CheckActivity_PreprocessorAudit"
            elif rule.rule_id.startswith("R21."):
                check_activity = "CheckActivity_StdLibAudit"

            for dal in rule.applicable_dal:
                for artifact in target_artifacts:
                    edge_id = f"Governs_{rule.rule_id}_{dal}_{artifact}".replace(".", "_")
                    self._add_hyperedge(
                        edge_id,
                        {"MISRA_C_2012", dal, artifact, rule_node},
                        "Governs",
                        standard="MISRA_C_2012",
                        dal=dal,
                        artifact_type=artifact,
                        rule_id=rule.rule_id,
                    )

            req_edge_id = f"Requires_{rule.rule_id}_{check_activity}".replace(".", "_")
            self._add_hyperedge(
                req_edge_id,
                {rule_node, check_activity, "SourceFile"},
                "Requires",
                rule_id=rule.rule_id,
                activity=check_activity,
            )
            self._add_edge(rule_node, check_activity, "Requires")

        self.H = hnx.Hypergraph(self.hyperedges)

    def to_incidence_matrix(self) -> np.ndarray:
        """Return the incidence matrix H ∈ {0,1}^|V|×|E|."""

        if self.H is None:
            raise RuntimeError("Normative layer not built. Call build() first.")

        nodes = list(self.nodes.keys())
        edges = list(self.hyperedges.keys())
        matrix = np.zeros((len(nodes), len(edges)), dtype=np.uint8)
        node_index = {n: i for i, n in enumerate(nodes)}

        for j, edge_id in enumerate(edges):
            for n in self.hyperedges[edge_id]:
                if n in node_index:
                    matrix[node_index[n], j] = 1
        return matrix

    def get_applicable_rules(self, dal_level: str, artifact_type: str) -> list[MISRARule]:
        """Graph query: given a DAL and artifact type, return applicable rules."""

        dal_norm = dal_level.strip().upper()
        if self.H is None:
            raise RuntimeError("Normative layer not built. Call build() first.")

        matched_rule_ids: set[str] = set()
        for edge_id, members in self.hyperedges.items():
            meta = self.G.graph.get("hyperedge_meta", {}).get(edge_id, {})
            if meta.get("type") != "Governs":
                continue
            if dal_norm in members and artifact_type in members:
                for member in members:
                    if member.startswith("Rule_"):
                        rid = member.replace("Rule_", "").replace("_", ".")
                        matched_rule_ids.add(rid)
        return sorted(
            [MISRA_RULES_DB[rid] for rid in matched_rule_ids if rid in MISRA_RULES_DB],
            key=lambda r: (int(r.rule_id[1:].split(".")[0]), int(r.rule_id.split(".")[1])),
        )

    def visualize(self, output_path: str) -> None:
        """
        Generate a rich interactive visualization of the normative layer.
        Use PyVis for interactive HTML output.
        Color nodes by type. Show rule category with node shape.
        Save to output_path.
        """

        if self.H is None:
            raise RuntimeError("Normative layer not built. Call build() first.")

        color_map = {
            "Standard": "#E74C3C",
            "RuleCategory": "#8E44AD",
            "Rule": "#3498DB",
            "DALLevel": "#F39C12",
            "ArtifactType": "#2ECC71",
            "CheckActivity": "#1ABC9C",
        }
        shape_map = {
            "mandatory": "diamond",
            "required": "dot",
            "advisory": "triangle",
        }

        net = Network(height="900px", width="100%", directed=True, bgcolor="#111111", font_color="#FFFFFF")
        for node_id, attrs in self.nodes.items():
            ntype = attrs.get("node_type", "Unknown")
            title = f"{node_id}<br>{attrs}"
            shape = "ellipse"
            if ntype == "Rule":
                shape = shape_map.get(attrs.get("category", "required"), "dot")
            net.add_node(
                node_id,
                label=attrs.get("label", node_id),
                color=color_map.get(ntype, "#95A5A6"),
                shape=shape,
                title=title,
            )

        for src, dst, key, attrs in self.G.edges(keys=True, data=True):
            net.add_edge(src, dst, label=attrs.get("edge_type", key))

        for edge_id, members in self.hyperedges.items():
            h_node = f"HE::{edge_id}"
            net.add_node(h_node, label=edge_id, color="#F1C40F", shape="box", title="Hyperedge")
            for member in members:
                if member in self.nodes:
                    net.add_edge(h_node, member, color="#F1C40F")

        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        net.write_html(output_path)

    def export_to_dict(self) -> dict[str, Any]:
        """Serialize to JSON-serializable dict for pipeline use."""

        if self.H is None:
            raise RuntimeError("Normative layer not built. Call build() first.")

        rules = []
        for node_id, attrs in self.nodes.items():
            if attrs.get("node_type") == "Rule":
                rule_id = attrs["rule_id"]
                rule = MISRA_RULES_DB.get(rule_id)
                if rule is not None:
                    rules.append(asdict(rule))

        return {
            "metadata": {
                "standard": "MISRA_C_2012",
                "layer": "Normative",
                "node_count": len(self.nodes),
                "binary_edge_count": self.G.number_of_edges(),
                "hyperedge_count": len(self.hyperedges),
            },
            "nodes": self.nodes,
            "binary_edges": [
                {"src": s, "dst": d, "edge_type": attrs.get("edge_type", k)}
                for s, d, k, attrs in self.G.edges(keys=True, data=True)
            ],
            "hyperedges": {
                edge_id: {
                    "members": sorted(list(members)),
                    "meta": self.G.graph.get("hyperedge_meta", {}).get(edge_id, {}),
                }
                for edge_id, members in self.hyperedges.items()
            },
            "rules": rules,
        }
