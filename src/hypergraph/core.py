"""Mathematical core structures for the CaaFM compliance hypergraph."""

from __future__ import annotations

from dataclasses import dataclass, field
import pickle
from typing import Any

import networkx as nx
import numpy as np


@dataclass
class HyperVertex:
    vid: str
    vtype: str
    layer: str
    attributes: dict = field(default_factory=dict)


@dataclass
class HyperEdge:
    eid: str
    etype: str
    vertices: set[str]
    attributes: dict = field(default_factory=dict)
    weight: float = 1.0


class ComplianceHypergraph:
    """
    HC: The Multi-Layered Compliance Hypergraph.
    """

    def __init__(self):
        self.vertices: dict[str, HyperVertex] = {}
        self.edges: dict[str, HyperEdge] = {}
        self._incidence_matrix: np.ndarray | None = None
        self._adjacency_matrix: np.ndarray | None = None

    def add_vertex(self, v: HyperVertex) -> None:
        self.vertices[v.vid] = v
        self.invalidate_cache()

    def add_edge(self, e: HyperEdge) -> None:
        if len(e.vertices) < 2:
            raise ValueError("HyperEdge must connect at least 2 vertices")
        missing = [vid for vid in e.vertices if vid not in self.vertices]
        if missing:
            raise ValueError(f"Edge {e.eid} references missing vertices: {missing}")
        self.edges[e.eid] = e
        self.invalidate_cache()

    def remove_vertex(self, vid: str) -> None:
        if vid not in self.vertices:
            return
        del self.vertices[vid]
        for eid in list(self.edges.keys()):
            if vid in self.edges[eid].vertices:
                del self.edges[eid]
        self.invalidate_cache()

    def incidence_matrix(self) -> np.ndarray:
        """Compute H ∈ {0,1}^|V|×|E| — cache and return."""
        if self._incidence_matrix is not None:
            return self._incidence_matrix

        v_ids = list(self.vertices.keys())
        e_ids = list(self.edges.keys())
        h = np.zeros((len(v_ids), len(e_ids)), dtype=np.uint8)
        v_index = {vid: idx for idx, vid in enumerate(v_ids)}

        for j, eid in enumerate(e_ids):
            edge = self.edges[eid]
            for vid in edge.vertices:
                h[v_index[vid], j] = 1
        self._incidence_matrix = h
        return h

    def adjacency_matrix(self) -> np.ndarray:
        """Compute clique-expansion A = H·H^T - Dv."""
        if self._adjacency_matrix is not None:
            return self._adjacency_matrix
        h = self.incidence_matrix().astype(np.float32)
        a = h @ h.T
        np.fill_diagonal(a, 0.0)
        self._adjacency_matrix = a
        return a

    def get_vertices_by_type(self, vtype: str) -> list[HyperVertex]:
        return [v for v in self.vertices.values() if v.vtype == vtype]

    def get_vertices_by_layer(self, layer: str) -> list[HyperVertex]:
        return [v for v in self.vertices.values() if v.layer == layer]

    def get_edges_by_type(self, etype: str) -> list[HyperEdge]:
        return [e for e in self.edges.values() if e.etype == etype]

    def get_neighbors(self, vid: str, via_etype: str = None) -> set[str]:
        """Return all vertices connected to vid (optionally filtered by edge type)."""
        neighbors: set[str] = set()
        for edge in self.edges.values():
            if vid not in edge.vertices:
                continue
            if via_etype is not None and edge.etype != via_etype:
                continue
            neighbors.update(edge.vertices)
        neighbors.discard(vid)
        return neighbors

    def _to_nx_graph(self) -> nx.Graph:
        g = nx.Graph()
        for vid, vertex in self.vertices.items():
            g.add_node(vid, vtype=vertex.vtype, layer=vertex.layer, **vertex.attributes)
        for edge in self.edges.values():
            members = sorted(list(edge.vertices))
            for i in range(len(members)):
                for j in range(i + 1, len(members)):
                    u, v = members[i], members[j]
                    weight = edge.weight
                    if g.has_edge(u, v):
                        g[u][v]["weight"] += weight
                    else:
                        g.add_edge(u, v, weight=weight, etypes={edge.etype})
                    g[u][v].setdefault("etypes", set()).add(edge.etype)
        return g

    def betweenness_centrality(self) -> dict[str, float]:
        """Compute betweenness centrality on clique-expansion."""
        g = self._to_nx_graph()
        if g.number_of_nodes() == 0:
            return {}
        return nx.betweenness_centrality(g, weight="weight", normalized=True)

    def pagerank(self, alpha: float = 0.85) -> dict[str, float]:
        """Compute PageRank on clique-expansion."""
        g = self._to_nx_graph()
        if g.number_of_nodes() == 0:
            return {}
        return nx.pagerank(g, alpha=alpha, weight="weight")

    def find_dangling_vertices(self, vtype: str, required_etype: str) -> list[str]:
        """Find vertices of vtype that have no edge of required_etype."""
        dangling: list[str] = []
        for vertex in self.get_vertices_by_type(vtype):
            has_required = any(
                vertex.vid in edge.vertices and edge.etype == required_etype
                for edge in self.edges.values()
            )
            if not has_required:
                dangling.append(vertex.vid)
        return dangling

    def subgraph(self, layer: str) -> "ComplianceHypergraph":
        """Extract a single-layer sub-hypergraph."""
        sub = ComplianceHypergraph()
        for vertex in self.vertices.values():
            if vertex.layer == layer:
                sub.add_vertex(HyperVertex(vertex.vid, vertex.vtype, vertex.layer, dict(vertex.attributes)))
        for edge in self.edges.values():
            if edge.vertices.issubset(set(sub.vertices.keys())):
                sub.add_edge(
                    HyperEdge(edge.eid, edge.etype, set(edge.vertices), dict(edge.attributes), edge.weight)
                )
        return sub

    def to_networkx(self) -> nx.Graph:
        """Convert clique-expansion to NetworkX graph for GNN input."""
        return self._to_nx_graph()

    def to_hypernetx(self):
        """Convert to HyperNetX Scene object."""
        import hypernetx as hnx

        edge_dict = {eid: set(edge.vertices) for eid, edge in self.edges.items()}
        return hnx.Hypergraph(edge_dict)

    def to_pytorch_geometric(self):
        """Convert to PyTorch Geometric Data object for GNN training."""
        import torch
        from torch_geometric.data import Data

        g = self._to_nx_graph()
        v_ids = list(g.nodes())
        v_index = {vid: i for i, vid in enumerate(v_ids)}

        layers = ["normative", "specification", "implementation", "vv", "process"]
        types = sorted({self.vertices[vid].vtype for vid in v_ids})

        x_rows: list[list[float]] = []
        for vid in v_ids:
            vertex = self.vertices[vid]
            layer_onehot = [1.0 if vertex.layer == l else 0.0 for l in layers]
            type_onehot = [1.0 if vertex.vtype == t else 0.0 for t in types]
            degree = float(g.degree(vid))
            x_rows.append(layer_onehot + type_onehot + [degree])

        edge_pairs: list[list[int]] = []
        edge_attr: list[list[float]] = []
        for u, v, attrs in g.edges(data=True):
            w = float(attrs.get("weight", 1.0))
            edge_pairs.append([v_index[u], v_index[v]])
            edge_pairs.append([v_index[v], v_index[u]])
            edge_attr.append([w])
            edge_attr.append([w])

        if edge_pairs:
            edge_index = torch.tensor(edge_pairs, dtype=torch.long).t().contiguous()
            edge_attr_t = torch.tensor(edge_attr, dtype=torch.float32)
        else:
            edge_index = torch.empty((2, 0), dtype=torch.long)
            edge_attr_t = torch.empty((0, 1), dtype=torch.float32)

        x = torch.tensor(x_rows, dtype=torch.float32) if x_rows else torch.empty((0, 1), dtype=torch.float32)
        return Data(x=x, edge_index=edge_index, edge_attr=edge_attr_t)

    def invalidate_cache(self) -> None:
        """Called when vertices/edges are added or removed."""
        self._incidence_matrix = None
        self._adjacency_matrix = None

    def save(self, path: str) -> None:
        """Pickle serialization."""
        with open(path, "wb") as f:
            pickle.dump(self, f)

    @classmethod
    def load(cls, path: str) -> "ComplianceHypergraph":
        """Deserialize from pickle."""
        with open(path, "rb") as f:
            obj: Any = pickle.load(f)
        if not isinstance(obj, cls):
            raise TypeError("Serialized object is not a ComplianceHypergraph")
        return obj
