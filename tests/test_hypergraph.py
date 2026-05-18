"""Unit tests for ComplianceHypergraph core behavior."""

from __future__ import annotations

from pathlib import Path

import numpy as np

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex


def _sample_hg() -> ComplianceHypergraph:
    hg = ComplianceHypergraph()
    hg.add_vertex(HyperVertex("V1", "Requirement", "specification"))
    hg.add_vertex(HyperVertex("V2", "Function", "implementation"))
    hg.add_vertex(HyperVertex("V3", "TestCase", "vv"))
    hg.add_vertex(HyperVertex("V4", "Function", "implementation"))
    hg.add_edge(HyperEdge("E1", "Implements", {"V1", "V2"}))
    hg.add_edge(HyperEdge("E2", "Verifies", {"V1", "V2", "V3"}))
    return hg


def test_add_vertex_add_edge_incidence_shape() -> None:
    hg = _sample_hg()
    h = hg.incidence_matrix()
    assert h.shape == (4, 2)


def test_get_vertices_by_type_filters_correctly() -> None:
    hg = _sample_hg()
    funcs = hg.get_vertices_by_type("Function")
    assert sorted([v.vid for v in funcs]) == ["V2", "V4"]


def test_incidence_matrix_membership_semantics() -> None:
    hg = _sample_hg()
    vids = list(hg.vertices.keys())
    eids = list(hg.edges.keys())
    h = hg.incidence_matrix()
    for i, vid in enumerate(vids):
        for j, eid in enumerate(eids):
            expected = 1 if vid in hg.edges[eid].vertices else 0
            assert int(h[i, j]) == expected


def test_adjacency_matrix_is_symmetric() -> None:
    hg = _sample_hg()
    a = hg.adjacency_matrix()
    assert np.allclose(a, a.T)


def test_find_dangling_vertices_identifies_missing_edge_type() -> None:
    hg = _sample_hg()
    dangling = hg.find_dangling_vertices("Function", "Verifies")
    assert "V4" in dangling
    assert "V2" not in dangling


def test_subgraph_contains_only_layer_vertices() -> None:
    hg = _sample_hg()
    sub = hg.subgraph("implementation")
    assert sorted(sub.vertices.keys()) == ["V2", "V4"]
    assert len(sub.edges) == 0


def test_betweenness_keys_match_vertices() -> None:
    hg = _sample_hg()
    bc = hg.betweenness_centrality()
    for vid in hg.vertices.keys():
        assert vid in bc


def test_serialization_roundtrip_equivalent(tmp_path: Path) -> None:
    hg = _sample_hg()
    out = tmp_path / "hg.pkl"
    hg.save(str(out))
    loaded = ComplianceHypergraph.load(str(out))
    assert set(loaded.vertices.keys()) == set(hg.vertices.keys())
    assert set(loaded.edges.keys()) == set(hg.edges.keys())
