#!/usr/bin/env python3
"""
CaaFM Pipeline Orchestrator.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import time

import yaml
from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn
from rich.table import Table

from src.c3_charts.control_charts import C3ChartGenerator
from src.gnn.anomaly_scorer import AnomalyScorer
from src.gnn.model import GraphAutoencoder
from src.gnn.trainer import GNNTrainer
from src.hypergraph.builder import HypergraphBuilder
from src.layer1_normative.misra_rules import MISRA_RULES_DB
from src.layer3_implementation.c_parser import CParser
from src.layer4_verification.misra_checker import MISRAChecker
from src.layer5_process.process_graph import ProcessLayer
from src.ontology.dl_reasoner import DLReasoner
from src.rca.rca_engine import RCAEngine
from src.temporal.ltl_checker import LTLChecker

console = Console()


class CaaFMPipeline:
    """Orchestrates all 5 layers + GNN + C3 charts in sequence."""

    def __init__(self, module_dir: str, config_path: str = "config/config.yaml"):
        self.module_dir = Path(module_dir)
        with open(config_path, "r", encoding="utf-8") as f:
            self.config = yaml.safe_load(f)
        self.results: dict = {}
        self.paths = {
            "reports": Path("data/reports"),
            "graphs": Path("data/graphs"),
            "artifacts": Path("data/artifacts"),
        }
        for p in self.paths.values():
            p.mkdir(parents=True, exist_ok=True)

    def run(self, skip_training: bool = False) -> dict:
        """Run full end-to-end CaaFM pipeline."""
        started = time.time()
        with Progress(
            SpinnerColumn(),
            TextColumn("{task.description}"),
            BarColumn(),
            TextColumn("[progress.percentage]{task.percentage:>3.0f}%"),
            console=console,
        ) as progress:
            task = progress.add_task("CaaFM Pipeline", total=10)

            parser = CParser(str(self.module_dir / "src"))
            parsed = parser.parse_all()
            file_count = len(parsed)
            fn_count = sum(len(v["functions"]) for v in parsed.values())
            viol_comment_count = sum(len(v["violation_comments"]) for v in parsed.values())
            rprint(f"[cyan]Step 1[/cyan] Parse C Module -> files={file_count}, functions={fn_count}, violation_comments={viol_comment_count}")
            self.results["parser"] = parsed
            progress.advance(task)

            builder = HypergraphBuilder(config_path="config/config.yaml")
            hc = builder.build_full(str(self.module_dir))
            summary = builder.generate_summary_report()
            rprint(f"[cyan]Step 2[/cyan] Hypergraph Build -> nodes/layer={summary.get('nodes_by_layer', {})}")
            self.results["hypergraph_summary"] = summary
            progress.advance(task)

            reasoner = DLReasoner("ontology/misra_c_dcco.owl")
            reasoner_data = self._build_reasoner_payload()
            reasoner.load_project_facts(reasoner_data)
            non_conformances = reasoner.run_consistency_check()
            inferences = reasoner.run_inference()
            rprint(f"[cyan]Step 3[/cyan] DL Reasoner -> non_conformances={len(non_conformances)}, inferences={len(inferences)}")
            self.results["dl_reasoner"] = reasoner.generate_report()
            progress.advance(task)

            checker = MISRAChecker(parser, MISRA_RULES_DB)
            misra_violations = checker.check_all()
            self.print_misra_table(misra_violations)
            compliance_score = checker.compute_compliance_score()
            self.results["misra"] = {"violations": misra_violations, "score": compliance_score}
            progress.advance(task)

            process_events = self._extract_process_events(hc)
            ltl = LTLChecker(process_events, self.config.get("ltl", {}))
            ltl_report = ltl.run_all_checks()
            self._print_ltl_summary(ltl_report)
            self.results["ltl"] = ltl_report
            progress.advance(task)

            temporal_seq = ProcessLayer(hc).to_temporal_graph_sequence()
            if not temporal_seq:
                process_layer = ProcessLayer(hc)
                process_layer.build_from_events(process_events)
                temporal_seq = process_layer.to_temporal_graph_sequence()

            gnn_cfg = self.config["gnn"]
            probe_model = GraphAutoencoder(
                in_channels=1,
                hidden_channels=gnn_cfg["hidden_dim"],
                latent_dim=max(16, gnn_cfg["hidden_dim"] // 2),
                num_layers=gnn_cfg["num_layers"],
                dropout=gnn_cfg["dropout"],
            )
            probe_trainer = GNNTrainer(probe_model, gnn_cfg)
            sample_train_dataset, _ = probe_trainer.prepare_dataset(temporal_seq)
            if not sample_train_dataset:
                raise ValueError("Unable to derive GNN input feature dimension from empty dataset.")
            actual_dim = int(sample_train_dataset[0].x.shape[1])
            model = GraphAutoencoder(
                in_channels=actual_dim,
                hidden_channels=gnn_cfg["hidden_dim"],
                latent_dim=max(16, gnn_cfg["hidden_dim"] // 2),
                num_layers=gnn_cfg["num_layers"],
                dropout=gnn_cfg["dropout"],
            )
            trainer = GNNTrainer(model, gnn_cfg)
            if skip_training:
                train_report = {"train_losses": [], "val_losses": [], "best_epoch": 0, "final_train_loss": 0.0}
            else:
                train_report = trainer.train(temporal_seq)
            rprint(f"[cyan]Step 6[/cyan] GNN -> best_epoch={train_report['best_epoch']}, final_train_loss={train_report['final_train_loss']:.4f}")
            self.results["gnn_training"] = train_report
            progress.advance(task)

            scorer = AnomalyScorer(model, trainer)
            all_scores = scorer.score_all_windows(temporal_seq)
            baseline = [x["reconstruction_error"] for x in all_scores if x["is_baseline"]]
            baseline_stats = scorer.compute_baseline_statistics(baseline)
            anomalies = scorer.detect_anomalies(all_scores, baseline_stats)
            self.print_c3_summary(baseline_stats, anomalies)
            self.results["c3"] = {"scores": anomalies, "baseline_stats": baseline_stats}
            progress.advance(task)

            rca = RCAEngine(hc)
            rca_result = rca.analyze_failure("TC_006")
            rprint(f"[cyan]Step 8[/cyan] RCA -> suspect_engineers={rca_result.get('step5_engineers', {}).get('suspect_engineers', [])}")
            self.results["rca"] = rca_result
            progress.advance(task)

            c3 = C3ChartGenerator(anomalies, baseline_stats)
            c3_path = self.paths["reports"] / "c3_chart.html"
            c3.plot_c3_chart_plotly(str(c3_path))
            c3.plot_training_loss_curve(train_report["train_losses"], train_report["val_losses"], str(self.paths["reports"] / "gnn_training_loss.html"))
            c3.plot_layer_heatmap(hc, str(self.paths["reports"] / "layer_heatmap.html"))
            c3.plot_misra_violation_sunburst(misra_violations, str(self.paths["reports"] / "misra_sunburst.html"))
            rprint(f"[cyan]Step 9[/cyan] Visualizations -> {c3_path}")
            progress.advance(task)

            self.generate_html_report(str(self.paths["reports"] / "compliance_report.html"))
            self._write_json_artifact()
            rprint("[cyan]Step 10[/cyan] Final report generated")
            progress.advance(task)

        self.results["runtime_seconds"] = round(time.time() - started, 2)
        return self.results

    def _extract_process_events(self, hc) -> list[dict]:
        events = []
        for v in hc.get_vertices_by_type("ProcessStep"):
            ev = dict(v.attributes)
            if "event_id" in ev:
                events.append(ev)
        return sorted(events, key=lambda e: e.get("timestamp", ""))

    def _build_reasoner_payload(self) -> dict:
        parsed = self.results.get("parser", {})
        artifacts = []
        for file_name in parsed.keys():
            kind = "HeaderFile" if file_name.endswith(".h") else "SourceFile"
            artifacts.append({"name": file_name, "type": kind, "dal": "DAL_A", "violations": []})
        for v in self.results.get("misra", {}).get("violations", []):
            for art in artifacts:
                if art["name"] == v["file"]:
                    art["violations"].append(v["rule_id"])
        return {
            "artifacts": artifacts,
            "engineers": [
                {"name": "Alice", "authors": ["sensor_fusion.c", "telemetry.c"]},
                {"name": "Bob", "authors": ["trajectory_calc.c", "fault_handler.c", "main.c"]},
            ],
            "reviews": [
                {"id": "001", "artifact": "sensor_fusion.c", "reviewer": "Alice"},
                {"id": "002", "artifact": "telemetry.c", "reviewer": "Bob"},
            ],
        }

    def _print_ltl_summary(self, ltl_report: dict) -> None:
        table = Table(title="LTL Process Compliance", border_style="blue")
        table.add_column("Rule")
        table.add_column("Violations", justify="right")
        table.add_column("Compliant", justify="right")
        for rid in ["LTL_001", "LTL_002", "LTL_003"]:
            row = ltl_report[rid]
            table.add_row(rid, str(row["violation_count"]), str(row["compliant_count"]))
        console.print(table)

    def print_misra_table(self, violations: list[dict]) -> None:
        """Rich table: Rule | Category | File | Line | Description | Severity."""
        table = Table(title="MISRA-C 2012 Violations Found", style="bold", border_style="red")
        table.add_column("Rule", style="cyan")
        table.add_column("Category", style="magenta")
        table.add_column("File", style="yellow")
        table.add_column("Line", justify="right")
        table.add_column("Description")
        for v in violations:
            table.add_row(v["rule_id"], v["severity"], v["file"], str(v["line"]), v["description"])
        console.print(table)

    def print_c3_summary(self, baseline_stats: dict, anomalies: list[dict]) -> None:
        """Rich panel summarizing C3 statistics."""
        above_ucl = sum(1 for a in anomalies if a.get("above_ucl"))
        panel = Panel(
            (
                f"[bold]mu[/bold]={baseline_stats['mu_baseline']:.4f}\n"
                f"[bold]sigma[/bold]={baseline_stats['sigma_baseline']:.4f}\n"
                f"[bold]UCL[/bold]={baseline_stats['ucl']:.4f}\n"
                f"[bold]Anomalies Above UCL[/bold]={above_ucl}"
            ),
            title="C3 Summary",
            border_style="yellow",
        )
        console.print(panel)

    def generate_html_report(self, output_path: str) -> None:
        """Generate a self-contained HTML compliance report."""
        misra = self.results.get("misra", {})
        score = misra.get("score", {})
        violations = misra.get("violations", [])
        ltl = self.results.get("ltl", {})
        c3 = self.results.get("c3", {})
        rca = self.results.get("rca", {})
        summary = self.results.get("hypergraph_summary", {})

        rows = "".join(
            f"<tr><td>{v['rule_id']}</td><td>{v['severity']}</td><td>{v['file']}</td><td>{v['line']}</td><td>{v['description']}</td></tr>"
            for v in violations
        )
        html = f"""
<!doctype html>
<html><head><meta charset="utf-8"/>
<title>CaaFM Compliance Report</title>
<style>
body{{background:#0D1117;color:#E6EDF3;font-family:Arial,sans-serif;margin:24px}}
h1,h2{{color:#00D4FF}} .card{{background:#161B22;padding:16px;border-radius:10px;margin-bottom:16px}}
table{{width:100%;border-collapse:collapse}}td,th{{border:1px solid #30363D;padding:8px}}
</style></head><body>
<h1>CaaFM Compliance Report</h1>
<div class="card"><h2>1. Executive Summary</h2>
<p>Compliance Score: {score.get('compliance_percentage', 0)}%</p>
<p>DAL-A Compliant: {score.get('dal_a_compliant', False)}</p></div>
<div class="card"><h2>2. Layer Summary</h2><pre>{json.dumps(summary.get('nodes_by_layer', {}), indent=2)}</pre></div>
<div class="card"><h2>3. MISRA Violations Table</h2><table>
<tr><th>Rule</th><th>Category</th><th>File</th><th>Line</th><th>Description</th></tr>{rows}</table></div>
<div class="card"><h2>4. Traceability Matrix</h2><p>HLR -> LLR -> Function -> TestCase generated in hypergraph links.</p></div>
<div class="card"><h2>5. DL Reasoner Findings</h2><pre>{json.dumps(self.results.get('dl_reasoner', {}), indent=2)}</pre></div>
<div class="card"><h2>6. LTL Results</h2><pre>{json.dumps(ltl, indent=2)}</pre></div>
<div class="card"><h2>7. C3 Stats</h2><pre>{json.dumps(c3.get('baseline_stats', {}), indent=2)}</pre></div>
<div class="card"><h2>8. RCA</h2><pre>{json.dumps(rca, indent=2)}</pre></div>
<div class="card"><h2>9. Recommendations</h2><ul>
<li>Prioritize mandatory MISRA violations first.</li>
<li>Enforce review independence for DAL_A artifacts.</li>
<li>Investigate C3 windows above UCL before release.</li>
</ul></div>
</body></html>
"""
        Path(output_path).write_text(html, encoding="utf-8")

    def _write_json_artifact(self) -> None:
        output = self.paths["artifacts"] / "pipeline_results.json"
        output.write_text(json.dumps(self.results, indent=2, default=str), encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description="CaaFM Pipeline")
    parser.add_argument("--module-dir", default="data/dummy_module")
    parser.add_argument("--skip-training", action="store_true")
    parser.add_argument("--report-only", action="store_true")
    args = parser.parse_args()

    pipeline = CaaFMPipeline(args.module_dir)
    _ = pipeline.run(skip_training=args.skip_training or args.report_only)

    console.print(
        Panel.fit(
            "[bold green]✓ CaaFM Pipeline Complete[/bold green]\n"
            "Report saved to: data/reports/compliance_report.html",
            title="CaaFM",
            border_style="green",
        )
    )


if __name__ == "__main__":
    main()
