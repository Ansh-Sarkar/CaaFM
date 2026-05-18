# CaaFM Implementation Report

## 1) Executive Summary

This report documents the complete implementation of **CaaFM (Compliance-as-a-Formal-Model)** for an MTech thesis workflow focused on **MISRA-C 2012 compliance verification** of a dummy embedded avionics software module.

The delivered system includes:

- A full **5-layer compliance hypergraph architecture** (Normative, Specification, Implementation, V&V, Process)
- A **dummy DAL-A avionics C module** with intentionally mixed clean code and annotated MISRA violations
- A **MISRA rule database** and normative graph/ontology modeling
- **OWL 2 DL ontology** + reasoning support with Owlready2
- **Temporal compliance checking** (LTL-inspired process rules)
- **GNN-based anomaly detection** using a Graph Autoencoder
- **C3 Charts** (Compliance Control Charts) with baseline/UCL anomaly detection
- **Root Cause Analysis (RCA)** via hypergraph traversal
- End-to-end **pipeline runner** and **Streamlit dashboard**
- A full set of **tests** for hypergraph, checker, and GNN components

---

## 2) System Vision and Problem Framing

### 2.1 Goal

CaaFM models software compliance as a formal, machine-queryable, and analyzable hypergraph that unifies:

- Normative constraints (MISRA rules)
- Requirement intent (HLR/LLR)
- Actual implementation (C code and structure)
- Verification evidence (tests, static analysis, reviews)
- Development process history (commits/reviews/checks/releases)

### 2.2 Why this matters

Conventional compliance checking is often fragmented:

- Rules in documents
- Requirements in ALM tools
- Code in repositories
- Process traces in CI/CD logs

CaaFM integrates them into one formal graph to support:

- Traceability
- Automated rule and process checks
- Temporal anomaly detection
- Explainable RCA

---

## 3) Overall Architecture

The architecture uses 5 explicit layers:

1. **Layer 1 — Normative (HN)**  
   MISRA-C 2012 rules, categories, DAL applicability, checker hints.

2. **Layer 2 — Specification (HS)**  
   HLR/LLR hierarchy, decomposition links, safety goals and hazards.

3. **Layer 3 — Implementation (HI)**  
   C files/functions/variables/includes/call relations and structural metrics.

4. **Layer 4 — Verification & Validation (HV)**  
   MISRA violations, tests/results, detect/verifies/reviews evidence.

5. **Layer 5 — Process (HP)**  
   Temporal event history (commit/review/check/test/release) and provenance.

All layers are integrated into **HC (ComplianceHypergraph)** with typed vertices and n-ary hyperedges.

---

## 4) Repository Deliverables Implemented

Major implemented modules:

- `src/layer1_normative/misra_rules.py`
- `src/layer1_normative/misra_ontology.py`
- `ontology/misra_c_dcco.owl`
- `src/ontology/dl_reasoner.py`
- `src/hypergraph/core.py`
- `src/hypergraph/builder.py`
- `src/layer2_specification/spec_graph.py`
- `src/layer3_implementation/c_parser.py`
- `src/layer3_implementation/impl_graph.py`
- `src/layer4_verification/misra_checker.py`
- `src/layer4_verification/vv_graph.py`
- `src/layer5_process/process_graph.py`
- `src/gnn/model.py`
- `src/gnn/trainer.py`
- `src/gnn/anomaly_scorer.py`
- `src/c3_charts/control_charts.py`
- `src/temporal/ltl_checker.py`
- `src/rca/rca_engine.py`
- `src/pipeline/run_pipeline.py`
- `dashboard/app.py`
- `dashboard/components/layer_viz.py`
- `dashboard/components/c3_viz.py`
- `tests/test_hypergraph.py`
- `tests/test_misra_checker.py`
- `tests/test_gnn.py`
- `notebooks/demo_walkthrough.ipynb`

---

## 5) Dummy Avionics Module (Target Under Verification)

Implemented in `data/dummy_module/`:

- Headers: `nav_types.h`, `nav_constants.h`, `sensor_interface.h`, `trajectory.h`, `fault_handler.h`
- Sources: `main.c`, `sensor_fusion.c`, `trajectory_calc.c`, `fault_handler.c`, `telemetry.c`
- Tests: `test_sensor_fusion.c`, `test_trajectory.c`, `test_fault_handler.c`
- Manifest: `module_manifest.json`

### 5.1 Functional profile

Simulates a simplified **Flight Computer Navigation Module** with:

- Sensor read/calibrate/self-test flow
- Trajectory updates and waypoint computation
- Fault logging and critical handling
- Telemetry packet build and transmission

### 5.2 Deliberate MISRA violation injection

Injected and annotated with exact inline labels:

- `R1.3`, `R2.1`, `R2.2`, `R8.4`, `R10.1`, `R10.3`, `R11.3`, `R12.1`, `R14.4`, `R15.5`, `R17.3`, `R18.1`, `R21.6`

These are distributed across module files to support checker benchmarking and explainable demonstrations.

---

## 6) Layer 1 — Normative Layer

## 6.1 MISRA rules model

`misra_rules.py` includes:

- `MISRACategory` enum (`mandatory`, `required`, `advisory`)
- `MISRARule` dataclass fields:
  - `rule_id`, `category`, `title`, `description`, `rationale`
  - `applicable_dal`, `cwe_mapping`, `detectable`, `checker_pattern`
- Full coverage of requested MISRA rule IDs
- `MISRA_RULES_DB` keyed by `rule_id`
- Utility APIs:
  - `get_rules_by_category()`
  - `get_rules_by_dal()`

## 6.2 Normative graph/hypergraph

`misra_ontology.py` (`NormativeLayer`) builds:

- NetworkX `MultiDiGraph` for typed binary edges
- HyperNetX hyperedges for n-ary compliance semantics

Includes:

- Standard node: `MISRA_C_2012`
- Rule categories and rule nodes with full metadata
- DAL nodes (`DAL_A`..`DAL_D`)
- ArtifactType and CheckActivity nodes
- Hyperedges for `Governs` and `Requires`

Additional capabilities:

- Incidence matrix generation
- DAL/artifact rule query (`get_applicable_rules`)
- Interactive visualization (`PyVis`)
- JSON-serializable export

---

## 7) OWL Ontology + DL Reasoning

## 7.1 OWL model

`ontology/misra_c_dcco.owl` implemented in RDF/XML with:

- Core classes (MISRA standard/rule/category/directive, artifacts, activities, DAL classes, violations/status)
- Required object properties (`hasDAL`, `violates`, `isVerifiedBy`, `isReviewedBy`, `isAuthorOf`, `governs`, `hasCategory`)
- Additional properties for requested axiom modeling (`reviews`, `performedBy`, `tracesTo`)
- DAL inheritance chain and named individuals

## 7.2 DL reasoner

`src/ontology/dl_reasoner.py` (`DLReasoner`) provides:

- Ontology load
- Project fact ingestion (ABox population)
- Consistency checks via Pellet/fallback reasoner
- Inference extraction (including DAL_A criticality propagation semantics)
- Axiom-style checks:
  - Traceability
  - DAL_A verification coverage
  - Reviewer-author independence
- Structured report output

---

## 8) Hypergraph Core and Algebra

`src/hypergraph/core.py` includes:

- `HyperVertex`
- `HyperEdge`
- `ComplianceHypergraph`

Implemented core operations:

- Vertex/edge add/remove
- Cached incidence matrix `H`
- Clique-expanded adjacency matrix
- Filtering by type/layer/edge type
- Neighbor query with optional edge-type filter
- Betweenness/PageRank centralities
- Dangling vertex detection
- Layer subgraph extraction
- Conversion to:
  - NetworkX graph
  - HyperNetX hypergraph
  - PyTorch Geometric `Data`
- Pickle serialization/deserialization

---

## 9) Layer 2 — Specification Layer

`src/layer2_specification/spec_graph.py` (`SpecificationLayer`):

- Parses `module_manifest.json`
- Creates:
  - `SystemRequirement`, `HLR`, `LLR`, `SafetyGoal`, `Hazard` vertices
- Builds hyperedges:
  - `AllocatedTo`
  - `DecomposesInto`
  - `Traces` (n-ary LLR->HLR->SafetyGoal)
  - `Mitigates`
- Adds synthetic safety goals:
  - SG_001 data continuity
  - SG_002 fault detection latency
  - SG_003 positional accuracy
- Computes traceability completeness metrics
- Supports interactive visualization

---

## 10) Layer 3 — Implementation Layer

## 10.1 Parser

`src/layer3_implementation/c_parser.py` (`CParser`) extracts:

- Includes
- Global variables
- Function signatures and ranges
- Calls
- Cyclomatic complexity (heuristic McCabe style)
- Multiple-return flags
- Violation comment metadata
- Per-file/per-function metrics (LOC, fan-in/out, coupling)

## 10.2 Implementation graph

`src/layer3_implementation/impl_graph.py` (`ImplementationLayer`) creates:

- `CodeComponent`, `Function`, `Variable`, `Interface` vertices
- Hyperedges:
  - `Implements`
  - `Calls`
  - `DependsOn`
  - variable ownership links
- Cross-layer spec->impl links based on filename/rule mapping
- Structural metric outputs:
  - centrality
  - PageRank
  - coupling
  - hotspots
- Unimplemented LLR detection
- Visualization with complexity-oriented styling

---

## 11) Layer 4 — Verification & Validation Layer

## 11.1 MISRA checker

`src/layer4_verification/misra_checker.py` (`MISRAChecker`) implements rule checkers for all 13 injected violations.

Outputs standardized violation records with:

- Rule/file/line/function
- Severity category
- Description/snippet
- Detector type

Includes overall compliance scoring:

- Violations by category and file
- Compliance percentage
- DAL_A compliance boolean

## 11.2 V&V graph

`src/layer4_verification/vv_graph.py` (`VVLayer`) builds:

- `MISRAViolation`, `TestCase`, `TestResult`, `AnalysisReport`, `ReviewRecord`, `Reviewer`
- Hyperedges:
  - `Verifies`
  - `Detects`
  - `Reviews`

Includes:

- Synthetic test result loading from manifest
- Synthetic reviewer records with deliberate independence violation
- Stale evidence detection
- Test coverage computations
- Bipartite-style evidence visualization

---

## 12) Layer 5 — Process Layer

`src/layer5_process/process_graph.py` (`ProcessLayer`) supports:

- Realistic synthetic event stream generation:
  - baseline compliant workflow pattern
  - injected anomalies (skipped gates, odd-hour commit, burst commits, independence issue)
- Conversion to process-layer vertices and hyperedges:
  - `Engineer`, `Tool`, `ProcessStep`, `Timestamp`, `Commit`, `CodeComponent`
  - `Executed`, `Created`, `Modified`
- Sliding-window temporal sequence generation for GNN
- Artifact-specific audit trail query
- Timeline visualization (Plotly)

---

## 13) GNN-Based Anomaly Detection + C3 Charts

## 13.1 Models

`src/gnn/model.py`:

- `HypergraphGCNEncoder`
- `GraphAutoencoder`
- `HypergraphAttentionEncoder`

Core mechanics:

- Encode window graph -> latent `Z`
- Decode adjacency `A_hat = sigmoid(ZZ^T)`
- Reconstruction loss `||A - A_hat||_F^2`

## 13.2 Training

`src/gnn/trainer.py` (`GNNTrainer`):

- Baseline split on temporal windows
- Feature encoding for event, engineer, time context
- Epoch train/validation loops
- Gradient clipping + cosine annealing scheduler
- Model save/load

## 13.3 Scoring

`src/gnn/anomaly_scorer.py`:

- Reconstruction scoring for all windows
- Baseline statistics (`mu`, `sigma`, `ucl`, `lcl`)
- Above-UCL anomaly flags and warning zone annotations

## 13.4 C3 charts

`src/c3_charts/control_charts.py`:

- Main interactive C3 chart (Plotly)
- Publication static C3 figure (Matplotlib)
- Training-loss chart
- Cross-layer density heatmap
- MISRA sunburst
- Compliance radar
- RCA path plot

---

## 14) Temporal Logic Compliance

`src/temporal/ltl_checker.py` (`LTLChecker`) implements LTL-style checks:

- Review before merge/commit style
- Test after commit within bounded horizon
- MISRA check before release

Outputs:

- Per-rule violation/compliance counts
- Overall process compliance flag

---

## 15) Root Cause Analysis (RCA)

`src/rca/rca_engine.py` (`RCAEngine`):

- Localizes failed test result nodes
- Backtracks through `Verifies` links to requirement/component
- Expands effect radius over `Calls` and `DependsOn`
- Correlates recent process modifications and engineers
- Generates root-cause hypothesis and recommended actions
- Provides deterministic query interface for common compliance queries

---

## 16) Full Hypergraph Builder and Pipeline

## 16.1 Builder

`src/hypergraph/builder.py` orchestrates:

1. Normative ingestion
2. C parsing
3. Specification layer build
4. Implementation layer build
5. MISRA check
6. V&V load + reviews
7. Process event generation + graph build
8. Cross-layer links (`SatisfiedBy`, `Provenance`, etc.)
9. Serialized graph output

## 16.2 Pipeline runner

`src/pipeline/run_pipeline.py`:

- Rich progress and tabular summaries
- End-to-end execution across all major modules
- C3 and analytics output generation
- HTML and JSON report artifact generation

---

## 17) Dashboard and Visual Analytics

`dashboard/app.py` provides a multi-page Streamlit UI:

- Overview KPI and compliance visuals
- Hypergraph explorer
- MISRA checker filters/snippets
- Live C3 simulation
- LTL compliance page
- RCA page
- Reports download page

Support components:

- `dashboard/components/c3_viz.py`
- `dashboard/components/layer_viz.py` (publication-quality architecture/heatmap/centrality visuals)

---

## 18) Demo Notebook

`notebooks/demo_walkthrough.ipynb` includes full thesis demo flow:

- Setup
- Each layer walkthrough
- Full hypergraph build
- DL reasoning
- LTL checks
- GNN/C3 anomaly analysis
- RCA demonstration
- Conclusion metrics

---

## 19) Testing and Validation Status

Implemented tests:

- `tests/test_hypergraph.py`
- `tests/test_misra_checker.py`
- `tests/test_gnn.py`

Observed targeted test execution outcome:

- `12 passed`
- `1 skipped` (GNN tests guarded when `torch_geometric` unavailable)

Additional checks performed during development:

- Python compile checks (`compileall`) on edited modules
- Linter scans on modified paths

---

## 20) Bugs Fixed During Implementation

### Bug 1 (Critical): GNN feature dimension mismatch

Issue:

- Runtime mismatch between model `in_channels` and prepared dataset feature dimension.

Fix:

- Removed hardcoded in-channel assumptions in pipeline model construction.
- Added dynamic feature dimension probing from actual dataset windows.
- Added assert guard in trainer:
  - data feature dims must match model encoder first layer input dims.

### Bug 2 (Minor): `datetime.utcnow()` deprecation usage

Fix in `vv_graph.py`:

- Replaced all `datetime.utcnow()` with:
  - `datetime.now(timezone.utc).replace(tzinfo=None)`
- Updated imports to include `timezone`.

### Bug 3 (Minor): torch_geometric Python 3.13 deprecation noise

Fix in `gnn/model.py`:

- Added warning suppression filter for the known `type_params` deprecation message.

---

## 21) Current Results Interpretation

Based on design and generated artifact logic:

- MISRA checker is expected to detect the deliberately injected rule classes.
- Compliance score remains below 100% by construction (known violations retained intentionally).
- Process anomalies are intentionally injected late in synthetic timeline, driving elevated reconstruction errors and above-UCL flags in C3.
- RCA path should identify suspect nodes and process contributors around failing test contexts (e.g., `TC_006` scenario).

This makes the framework suitable for thesis demonstration of:

- Detect -> Explain -> Trace -> Diagnose flow

---

## 22) Limitations

- Rule checker is pattern/heuristic based (research prototype), not a certified production MISRA checker.
- Some ontology axioms are approximated pragmatically for demonstrability within Owlready2 constraints.
- GNN behavior depends on local availability of ML dependencies and baseline/event generation assumptions.
- Some visualizations are generated as HTML and expected to be loaded from output directories.

---

## 23) Recommended Next Enhancements

- Add stronger AST-backed rule checkers for broader MISRA coverage.
- Expand ontology with richer TBox/ABox alignment and formal requirement classes.
- Add model checkpointing, reproducibility seeds, and calibration tests for C3 thresholds.
- Integrate real git/CI telemetry instead of synthetic process logs.
- Add benchmark datasets and ablation studies for thesis chapter rigor.

---

## 24) Artifact Outputs (Expected)

Primary output directories:

- `data/graphs/`
  - serialized compliance hypergraph
- `data/artifacts/`
  - pipeline results JSON and auxiliary summaries
- `data/reports/`
  - C3 chart
  - training curves
  - heatmaps
  - MISRA sunburst
  - HTML compliance report

---

## 25) Conclusion

The CaaFM codebase now represents a full-stack research implementation spanning:

- formal compliance modeling,
- code/spec/process evidence integration,
- automated static and temporal checks,
- GNN-based anomaly monitoring (C3),
- explainable root-cause analysis,
- interactive and publication-quality visualization outputs.

This implementation is aligned with thesis needs for both **technical depth** and **demonstrable end-to-end workflow**.
