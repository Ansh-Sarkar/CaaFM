"""LTL-inspired process compliance checker for CaaFM process traces."""

from __future__ import annotations

from datetime import datetime, timedelta


class LTLChecker:
    """
    Linear Temporal Logic process compliance verification.
    """

    def __init__(self, process_events: list[dict], config: dict):
        self.events = sorted(process_events, key=lambda e: e["timestamp"])
        self.config = config
        self.traces_by_artifact: dict[str, list[dict]] = {}

    def build_traces(self) -> None:
        """Group events by artifact to form per-artifact temporal traces."""
        traces: dict[str, list[dict]] = {}
        for e in self.events:
            traces.setdefault(e["artifact"], []).append(e)
        self.traces_by_artifact = traces

    def check_rule_LTL001_review_before_merge(self) -> list[dict]:
        """
        Find COMMIT events not preceded by REVIEW in trace.
        """
        if not self.traces_by_artifact:
            self.build_traces()
        violations = []
        for artifact, trace in self.traces_by_artifact.items():
            seen_review = False
            for e in trace:
                if e["event_type"] == "REVIEW":
                    seen_review = True
                if e["event_type"] in {"COMMIT", "MERGE"} and not seen_review:
                    violations.append(
                        {
                            "artifact": artifact,
                            "event_id": e["event_id"],
                            "timestamp": e["timestamp"],
                            "description": "Commit/Merge occurred before any review in artifact trace",
                        }
                    )
        return violations

    def check_rule_LTL002_test_after_commit(self) -> list[dict]:
        """
        For each COMMIT, check TEST_RUN follows within 72h.
        """
        if not self.traces_by_artifact:
            self.build_traces()
        violations = []
        horizon = timedelta(hours=72)
        for artifact, trace in self.traces_by_artifact.items():
            for i, e in enumerate(trace):
                if e["event_type"] != "COMMIT":
                    continue
                t_commit = datetime.fromisoformat(e["timestamp"])
                found = False
                for f in trace[i + 1 :]:
                    t_next = datetime.fromisoformat(f["timestamp"])
                    if t_next - t_commit > horizon:
                        break
                    if f["event_type"] == "TEST_RUN":
                        found = True
                        break
                if not found:
                    violations.append(
                        {
                            "artifact": artifact,
                            "event_id": e["event_id"],
                            "timestamp": e["timestamp"],
                            "description": "No TEST_RUN observed within 72h after COMMIT",
                        }
                    )
        return violations

    def check_rule_LTL003_misra_before_release(self) -> list[dict]:
        """
        For each RELEASE, check prior MISRA_CHECK passed.
        """
        if not self.traces_by_artifact:
            self.build_traces()
        violations = []
        for artifact, trace in self.traces_by_artifact.items():
            for i, e in enumerate(trace):
                if e["event_type"] != "RELEASE":
                    continue
                prior = trace[:i]
                ok = any(
                    p["event_type"] == "MISRA_CHECK" and p.get("details", {}).get("status", "passed") == "passed"
                    for p in prior
                )
                if not ok:
                    violations.append(
                        {
                            "artifact": artifact,
                            "event_id": e["event_id"],
                            "timestamp": e["timestamp"],
                            "description": "RELEASE observed without prior passing MISRA_CHECK",
                        }
                    )
        return violations

    def run_all_checks(self) -> dict:
        """
        Run all 3 LTL rules.
        """
        self.build_traces()
        v1 = self.check_rule_LTL001_review_before_merge()
        v2 = self.check_rule_LTL002_test_after_commit()
        v3 = self.check_rule_LTL003_misra_before_release()

        total_events = len(self.events)
        return {
            "LTL_001": {
                "violations": v1,
                "compliant_count": max(0, total_events - len(v1)),
                "violation_count": len(v1),
            },
            "LTL_002": {
                "violations": v2,
                "compliant_count": max(0, total_events - len(v2)),
                "violation_count": len(v2),
            },
            "LTL_003": {
                "violations": v3,
                "compliant_count": max(0, total_events - len(v3)),
                "violation_count": len(v3),
            },
            "overall_process_compliant": (len(v1) + len(v2) + len(v3)) == 0,
        }
