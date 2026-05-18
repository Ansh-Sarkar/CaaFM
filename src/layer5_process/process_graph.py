"""Layer 5 process graph and synthetic event timeline."""

from __future__ import annotations

import random
from datetime import datetime, timedelta
from pathlib import Path

import plotly.express as px

from src.hypergraph.core import ComplianceHypergraph, HyperEdge, HyperVertex


class ProcessLayer:
    """
    Layer 5 (HP): The Process Layer — History / Audit Trail.
    """

    def __init__(self, hypergraph: ComplianceHypergraph):
        self.hc = hypergraph
        self.engineers = ["Alice", "Bob", "Carol", "Dave"]
        self.tools = ["GCC", "LDRA", "Polarion", "Git", "Jenkins", "MISRA_Checker"]
        self._events: list[dict] = []

    def generate_synthetic_process_log(
        self,
        num_events: int = 200,
        start_date: str = "2024-01-15",
    ) -> list[dict]:
        """
        Generate a realistic synthetic development process log.
        """
        rnd = random.Random(42)
        artifacts = ["sensor_fusion.c", "trajectory_calc.c", "fault_handler.c", "main.c", "telemetry.c"]
        current = datetime.fromisoformat(start_date + "T09:00:00")
        events: list[dict] = []

        def mk_event(idx: int, etype: str, engineer: str, artifact: str, ts: datetime, tool: str, details: dict):
            return {
                "event_id": f"EVT_{idx:03d}",
                "event_type": etype,
                "engineer": engineer,
                "tool": tool,
                "artifact": artifact,
                "timestamp": ts.isoformat(timespec="seconds"),
                "commit_hash": f"{rnd.getrandbits(28):07x}",
                "details": details,
            }

        idx = 1
        while idx <= num_events:
            artifact = rnd.choice(artifacts)
            engineer = rnd.choice(self.engineers)
            if idx <= min(150, num_events):
                pattern = [
                    ("COMMIT", "Git"),
                    ("MISRA_CHECK", "MISRA_Checker"),
                    ("REVIEW", "Polarion"),
                    ("TEST_RUN", "Jenkins"),
                ]
                ptype, tool = pattern[(idx - 1) % len(pattern)]
                current += timedelta(minutes=rnd.randint(8, 90))
                if ptype == "REVIEW" and current.weekday() < 5:
                    current += timedelta(hours=18)
                events.append(mk_event(idx, ptype, engineer, artifact, current, tool, {"baseline_pattern": True}))
                idx += 1
                continue

            # anomaly region
            if idx == 160:
                current += timedelta(minutes=15)
                events.append(mk_event(idx, "COMMIT", "Carol", "main.c", current, "Git", {"anomaly": "skip_flow_start"}))
                idx += 1
                current += timedelta(minutes=2)
                events.append(mk_event(idx, "RELEASE", "Carol", "main.c", current, "Jenkins", {"anomaly": "skip_review_test"}))
                idx += 1
                continue
            if idx == 175:
                current = current.replace(hour=3, minute=12)
                events.append(mk_event(idx, "COMMIT", "Alice", "sensor_fusion.c", current, "Git", {"anomaly": "unusual_hour"}))
                idx += 1
                continue
            if idx == 185:
                burst_start = current
                for _ in range(min(15, num_events - idx + 1)):
                    burst_start += timedelta(minutes=3)
                    events.append(mk_event(idx, "COMMIT", "Bob", rnd.choice(artifacts), burst_start, "Git", {"anomaly": "burst_commit"}))
                    idx += 1
                current = burst_start
                continue
            if idx == 195:
                artifact = "telemetry.c"
                current += timedelta(minutes=20)
                events.append(mk_event(idx, "COMMIT", "Alice", artifact, current, "Git", {"anomaly": "same_reviewer_author"}))
                idx += 1
                current += timedelta(minutes=30)
                events.append(mk_event(idx, "REVIEW", "Alice", artifact, current, "Polarion", {"anomaly": "same_reviewer_author"}))
                idx += 1
                continue

            etype = rnd.choice(["COMMIT", "REVIEW", "MISRA_CHECK", "TEST_RUN", "RELEASE"])
            tool_map = {
                "COMMIT": "Git",
                "REVIEW": "Polarion",
                "MISRA_CHECK": "MISRA_Checker",
                "TEST_RUN": "Jenkins",
                "RELEASE": "Jenkins",
            }
            current += timedelta(minutes=rnd.randint(4, 80))
            events.append(mk_event(idx, etype, engineer, artifact, current, tool_map[etype], {"baseline_pattern": False}))
            idx += 1

        self._events = events[:num_events]
        return self._events

    def build_from_events(self, events: list[dict]) -> None:
        """
        Convert event log to process layer hypergraph nodes and edges.
        """
        self._events = list(events)
        for eng in sorted({e["engineer"] for e in events}):
            vid = f"ENG_{eng}"
            if vid not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(vid, "Engineer", "process", {"name": eng}))
        for tool in sorted({e["tool"] for e in events}):
            tid = f"TOOL_{tool}"
            if tid not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(tid, "Tool", "process", {"name": tool}))

        for e in events:
            ps = f"PS_{e['event_id']}"
            cm = f"COMMIT_{e['commit_hash']}"
            ts_date = e["timestamp"].split("T")[0]
            ts = f"TS_{ts_date}"
            art = f"COMP_{e['artifact']}"

            if ps not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(ps, "ProcessStep", "process", dict(e)))
            if cm not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(cm, "Commit", "process", {"hash": e["commit_hash"]}))
            if ts not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(ts, "Timestamp", "process", {"date": ts_date}))
            if art not in self.hc.vertices:
                self.hc.add_vertex(HyperVertex(art, "CodeComponent", "implementation", {"file": e["artifact"]}))

            self.hc.add_edge(
                HyperEdge(
                    eid=f"HP_EXEC_{e['event_id']}",
                    etype="Executed",
                    vertices={f"ENG_{e['engineer']}", f"TOOL_{e['tool']}", ps, art, ts},
                    attributes={"timestamp": e["timestamp"], "event_type": e["event_type"]},
                )
            )
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HP_MOD_{e['event_id']}",
                    etype="Modified",
                    vertices={f"ENG_{e['engineer']}", art, cm, ts},
                    attributes={"timestamp": e["timestamp"], "event_type": e["event_type"]},
                )
            )
            self.hc.add_edge(
                HyperEdge(
                    eid=f"HP_CRE_{e['event_id']}",
                    etype="Created",
                    vertices={f"ENG_{e['engineer']}", art, ps, ts},
                    attributes={"timestamp": e["timestamp"], "event_type": e["event_type"]},
                )
            )

    def to_temporal_graph_sequence(self) -> list[dict]:
        """
        Convert process log to a sequence of graph snapshots.
        """
        windows: list[dict] = []
        window_size = 10
        stride = 5
        for start in range(0, max(0, len(self._events) - window_size + 1), stride):
            chunk = self._events[start : start + window_size]
            snap_edges = [
                {"event_id": e["event_id"], "etype": e["event_type"], "artifact": e["artifact"], "engineer": e["engineer"]}
                for e in chunk
            ]
            windows.append(
                {
                    "window_id": f"W_{start:03d}_{start + window_size:03d}",
                    "events": chunk,
                    "graph_snapshot": {"nodes": sorted({e["engineer"] for e in chunk} | {e["artifact"] for e in chunk}), "edges": snap_edges},
                }
            )
        return windows

    def get_audit_trail(self, artifact_id: str) -> list[dict]:
        """Return all process events touching a given artifact."""
        artifact = artifact_id.replace("COMP_", "")
        return [e for e in self._events if e["artifact"] == artifact]

    def visualize(self, output_path: str) -> None:
        """Timeline visualization: x=time, y=engineer, dots=events, colored by type."""
        if not self._events:
            return
        fig = px.scatter(
            self._events,
            x="timestamp",
            y="engineer",
            color="event_type",
            hover_data=["artifact", "tool", "event_id"],
            title="CaaFM Process Timeline",
        )
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        fig.write_html(output_path)
