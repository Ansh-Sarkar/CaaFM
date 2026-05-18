"""Root cause analysis engine using compliance hypergraph traversal."""

from __future__ import annotations

from datetime import datetime, timedelta
from time import perf_counter


class RCAEngine:
    """
    Root Cause Analysis via hypergraph traversal.
    """

    def __init__(self, hypergraph: "ComplianceHypergraph"):
        self.hc = hypergraph

    def analyze_failure(self, test_case_id: str) -> dict:
        """
        Full RCA for a failed test case.
        """
        t0 = perf_counter()
        tr_node = f"TR_{test_case_id}"
        if tr_node not in self.hc.vertices:
            return {
                "failed_test": test_case_id,
                "error": f"Test result node {tr_node} not found",
                "mttd_seconds": round(perf_counter() - t0, 3),
            }

        # step 2 traverse via verifies
        req = None
        comp = None
        path = [test_case_id, tr_node]
        for edge in self.hc.get_edges_by_type("Verifies"):
            if tr_node in edge.vertices or test_case_id in edge.vertices:
                for v in edge.vertices:
                    if v.startswith("LLR_"):
                        req = v
                    if v.startswith("COMP_") or v.startswith("FUNC_"):
                        comp = v
                break
        if req:
            path.append(req)
        if comp:
            path.append(comp)

        # step 3 effect radius
        directly_affected = set()
        transitively_affected = set()
        if comp:
            directly_affected = self.hc.get_neighbors(comp, via_etype="Calls") | self.hc.get_neighbors(comp, via_etype="DependsOn")
            frontier = set(directly_affected)
            seen = set(frontier)
            for _ in range(2):
                nxt = set()
                for n in frontier:
                    ns = self.hc.get_neighbors(n, via_etype="Calls") | self.hc.get_neighbors(n, via_etype="DependsOn")
                    for x in ns:
                        if x not in seen:
                            nxt.add(x)
                seen.update(nxt)
                frontier = nxt
            transitively_affected = seen - directly_affected

        # step 4 temporal context
        recent_commits = []
        now = datetime.utcnow()
        window = timedelta(hours=72)
        suspect_set = set([comp] if comp else []) | directly_affected | transitively_affected
        suspect_components = {s for s in suspect_set if s.startswith("COMP_")}
        for edge in self.hc.get_edges_by_type("Modified"):
            comps = [v for v in edge.vertices if v.startswith("COMP_")]
            if not comps:
                continue
            if suspect_components and comps[0] not in suspect_components:
                continue
            ts = edge.attributes.get("timestamp")
            if not ts:
                continue
            ts_dt = datetime.fromisoformat(ts)
            if now - ts_dt <= window:
                recent_commits.append(
                    {
                        "edge_id": edge.eid,
                        "component": comps[0],
                        "timestamp": ts,
                        "event_type": edge.attributes.get("event_type", ""),
                    }
                )

        # step 5 engineers
        suspect_engineer_set = set()
        for edge in self.hc.get_edges_by_type("Modified"):
            if suspect_components:
                if not any(c in edge.vertices for c in suspect_components):
                    continue
            for v in edge.vertices:
                if v.startswith("ENG_"):
                    suspect_engineer_set.add(v.replace("ENG_", ""))
        suspect_engineers = sorted(list(suspect_engineer_set))
        timeline = sorted(recent_commits, key=lambda x: x["timestamp"])

        root_cause = (
            "Likely regression in critical fault handling and its dependent call path, introduced by recent modifications."
            if comp
            else "Insufficient linkage between failed test and implementation nodes."
        )
        rec_actions = [
            "Re-run MISRA and unit tests on suspect components only to shorten feedback loop.",
            "Perform focused peer review on functions in direct effect radius.",
            "Add targeted regression test for failing requirement before merge.",
        ]
        if any("same_reviewer_author" in str(x) for x in timeline):
            rec_actions.append("Enforce reviewer-author independence gate for DAL_A artifacts.")

        return {
            "failed_test": test_case_id,
            "step1_localization": {"test_result_node": tr_node, "status": self.hc.vertices[tr_node].attributes.get("status", "Unknown")},
            "step2_backward_trace": {
                "requirement": req or "UNKNOWN",
                "code_component": comp or "UNKNOWN",
                "traversal_path": path,
            },
            "step3_effect_radius": {
                "directly_affected": sorted(list(directly_affected)),
                "transitively_affected": sorted(list(transitively_affected)),
                "total_components_at_risk": len(directly_affected | transitively_affected),
            },
            "step4_temporal_context": {
                "recent_commits": recent_commits,
                "time_window_hours": 72,
            },
            "step5_engineers": {
                "suspect_engineers": suspect_engineers,
                "modification_timeline": timeline,
            },
            "root_cause_hypothesis": root_cause,
            "recommended_actions": rec_actions,
            "mttd_seconds": round(perf_counter() - t0, 3),
        }

    def query_knowledge_base(self, nl_query: str) -> str:
        """
        Rule-based knowledge query over hypergraph entities.
        """
        q = nl_query.lower().strip()
        if "functions have no test coverage" in q:
            covered = set()
            for e in self.hc.get_edges_by_type("Verifies"):
                covered.update(v for v in e.vertices if v.startswith("FUNC_"))
            all_funcs = {v.vid for v in self.hc.get_vertices_by_type("Function")}
            missing = sorted(list(all_funcs - covered))
            return f"Functions with no test coverage: {', '.join(missing) if missing else 'None'}"

        if q.startswith("who last modified"):
            parts = q.split()
            filename = parts[-1]
            comp = f"COMP_{filename}"
            candidates = []
            for e in self.hc.get_edges_by_type("Modified"):
                if comp in e.vertices:
                    eng = next((v.replace("ENG_", "") for v in e.vertices if v.startswith("ENG_")), "Unknown")
                    candidates.append((e.attributes.get("timestamp", ""), eng))
            if not candidates:
                return f"No modification history found for {filename}"
            ts, eng = sorted(candidates)[-1]
            return f"Last modified {filename}: {eng} at {ts}"

        if q.startswith("what requirements does"):
            parts = nl_query.split()
            fn_name = parts[3] if len(parts) > 3 else ""
            fn_id = fn_name if fn_name.startswith("FUNC_") else f"FUNC_{fn_name}"
            reqs = set()
            for e in self.hc.get_edges_by_type("Implements"):
                if fn_id in e.vertices:
                    reqs.update(v for v in e.vertices if v.startswith("LLR_"))
            return f"Requirements implemented by {fn_name}: {', '.join(sorted(reqs)) if reqs else 'None found'}"

        if q.startswith("which misra rules are violated in"):
            filename = nl_query.split()[-1]
            comp = f"COMP_{filename}"
            rules = set()
            for e in self.hc.get_edges_by_type("Detects"):
                if comp in e.vertices:
                    for v in e.vertices:
                        if v.startswith("Rule_"):
                            rules.add(v.replace("Rule_", "").replace("_", "."))
            return f"MISRA rules violated in {filename}: {', '.join(sorted(rules)) if rules else 'None'}"

        return "Query not recognized. Supported: uncovered functions, last modifier, function requirements, file MISRA violations."
