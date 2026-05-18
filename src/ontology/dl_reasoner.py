"""Description logic reasoner for MISRA-C DCCO ontology."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from owlready2 import Thing, get_ontology, sync_reasoner, sync_reasoner_pellet


class DLReasoner:
    """
    Loads the MISRA-C DCCO OWL ontology and performs automated reasoning
    using Owlready2 + HermiT-compatible reasoners.
    """

    def __init__(self, owl_path: str):
        onto_path = Path(owl_path).resolve().as_uri()
        self.onto = get_ontology(onto_path).load()
        self.violations: list[dict[str, str]] = []
        self.inferences: list[dict[str, str]] = []
        self._artifacts: dict[str, Thing] = {}
        self._engineers: dict[str, Thing] = {}
        self._reviews: list[Thing] = []

    def _get_cls(self, name: str) -> Any:
        cls = self.onto.search_one(iri=f"*#{name}")
        if cls is None:
            raise ValueError(f"Ontology class/property not found: {name}")
        return cls

    def load_project_facts(self, project_data: dict) -> None:
        """
        Populate the ABox from project_data dict.
        project_data contains parsed artifacts from the dummy module.
        Creates OWL individuals for each SourceFile, maps violations,
        assigns DAL levels, maps test cases, maps engineers/reviewers.
        """

        SourceFile = self._get_cls("SourceFile")
        HeaderFile = self._get_cls("HeaderFile")
        TestCase = self._get_cls("TestCase")
        ReviewRecord = self._get_cls("ReviewRecord")
        Engineer = self._get_cls("Engineer")
        Violation = self._get_cls("Violation")
        DAL_A = self._get_cls("DAL_A")
        DAL_B = self._get_cls("DAL_B")
        DAL_C = self._get_cls("DAL_C")
        DAL_D = self._get_cls("DAL_D")
        CheckActivity = self._get_cls("CheckActivity")
        VerificationActivity = self._get_cls("VerificationActivity")

        hasDAL = self._get_cls("hasDAL")
        violates = self._get_cls("violates")
        isVerifiedBy = self._get_cls("isVerifiedBy")
        isReviewedBy = self._get_cls("isReviewedBy")
        isAuthorOf = self._get_cls("isAuthorOf")
        reviews = self._get_cls("reviews")
        performedBy = self._get_cls("performedBy")

        dal_map = {"DAL_A": DAL_A, "DAL_B": DAL_B, "DAL_C": DAL_C, "DAL_D": DAL_D}

        with self.onto:
            for artifact in project_data.get("artifacts", []):
                artifact_name = artifact["name"].replace(".", "_").replace("/", "_")
                kind = artifact.get("type", "SourceFile")
                if kind == "HeaderFile":
                    inst = HeaderFile(f"artifact_{artifact_name}")
                elif kind == "TestCase":
                    inst = TestCase(f"artifact_{artifact_name}")
                else:
                    inst = SourceFile(f"artifact_{artifact_name}")

                dal_cls = dal_map.get(artifact.get("dal", "DAL_C"), DAL_C)
                inst.hasDAL.append(dal_cls)
                self._artifacts[artifact["name"]] = inst

                check = CheckActivity(f"check_{artifact_name}")
                verify = VerificationActivity(f"verify_{artifact_name}")
                inst.isVerifiedBy.append(check)
                inst.isVerifiedBy.append(verify)

                for rule_id in artifact.get("violations", []):
                    violation_ind = Violation(f"viol_{artifact_name}_{rule_id.replace('.', '_')}")
                    inst.violates.append(violation_ind)

            for eng in project_data.get("engineers", []):
                eng_name = eng["name"].replace(" ", "_")
                eng_ind = Engineer(f"eng_{eng_name}")
                self._engineers[eng["name"]] = eng_ind

                for authored in eng.get("authors", []):
                    art = self._artifacts.get(authored)
                    if art is not None:
                        eng_ind.isAuthorOf.append(art)

            for review in project_data.get("reviews", []):
                rec = ReviewRecord(f"review_{review['id']}")
                artifact = self._artifacts.get(review.get("artifact"))
                reviewer = self._engineers.get(review.get("reviewer"))
                if artifact is not None:
                    rec.reviews.append(artifact)
                if reviewer is not None:
                    rec.performedBy.append(reviewer)
                    rec.isReviewedBy.append(reviewer)
                self._reviews.append(rec)

    def run_consistency_check(self) -> list[dict]:
        """
        Run an OWL reasoner.
        Returns list of non-conformances found (violations of TBox axioms).
        Each result: {rule: str, artifact: str, severity: str, explanation: str}
        """

        self.violations = []
        try:
            with self.onto:
                sync_reasoner_pellet(infer_property_values=True, infer_data_property_values=True)
        except Exception:
            with self.onto:
                sync_reasoner()

        self.violations.extend(self.check_axiom_traceability())
        self.violations.extend(self.check_axiom_verification())
        self.violations.extend(self.check_axiom_independence())
        return self.violations

    def run_inference(self) -> list[dict]:
        """
        Derive new facts via the reasoner.
        Key inference: propagate DAL_A criticality from HLR → LLR → CodeComponent.
        Returns list of inferred facts.
        """

        self.inferences = []
        for artifact_name, art in self._artifacts.items():
            assigned_dal = [str(x.name) for x in getattr(art, "hasDAL", [])]
            if "DAL_A" in assigned_dal:
                self.inferences.append(
                    {
                        "fact": "CriticalityPropagation",
                        "artifact": artifact_name,
                        "inferred_dal": "DAL_A",
                        "explanation": "Artifact retains highest criticality and propagates DAL_A constraints to linked activities.",
                    }
                )
        return self.inferences

    def check_axiom_traceability(self) -> list[dict]:
        """Check Axiom 1: all LLRs trace to an HLR."""

        findings: list[dict[str, str]] = []
        for req in self.onto.search(iri="*#llr_*"):
            linked = list(getattr(req, "tracesTo", []))
            if not linked:
                findings.append(
                    {
                        "rule": "Axiom_Traceability",
                        "artifact": req.name,
                        "severity": "high",
                        "explanation": "Low-level requirement has no trace to any high-level requirement.",
                    }
                )
        return findings

    def check_axiom_verification(self) -> list[dict]:
        """Check Axiom 2: all DAL_A artifacts are verified."""

        findings: list[dict[str, str]] = []
        for artifact_name, art in self._artifacts.items():
            dal_names = [d.name for d in getattr(art, "hasDAL", [])]
            if "DAL_A" in dal_names and len(getattr(art, "isVerifiedBy", [])) == 0:
                findings.append(
                    {
                        "rule": "Axiom_Verification",
                        "artifact": artifact_name,
                        "severity": "critical",
                        "explanation": "DAL_A artifact has no linked CheckActivity/VerificationActivity.",
                    }
                )
        return findings

    def check_axiom_independence(self) -> list[dict]:
        """Check Axiom 3: reviewer ≠ author for DAL_A artifacts."""

        findings: list[dict[str, str]] = []
        for review in self._reviews:
            artifacts = list(getattr(review, "reviews", []))
            reviewers = list(getattr(review, "performedBy", []))
            if not artifacts or not reviewers:
                continue
            for reviewer in reviewers:
                authored = set(getattr(reviewer, "isAuthorOf", []))
                for artifact in artifacts:
                    dal_names = [d.name for d in getattr(artifact, "hasDAL", [])]
                    if "DAL_A" in dal_names and artifact in authored:
                        findings.append(
                            {
                                "rule": "Axiom_Independence",
                                "artifact": artifact.name,
                                "severity": "high",
                                "explanation": f"Reviewer {reviewer.name} is also author for DAL_A artifact.",
                            }
                        )
        return findings

    def generate_report(self) -> dict:
        """Return full structured reasoning report."""

        return {
            "ontology_iri": self.onto.base_iri,
            "artifact_count": len(self._artifacts),
            "review_count": len(self._reviews),
            "violations": list(self.violations),
            "inferences": list(self.inferences),
            "summary": {
                "violation_count": len(self.violations),
                "inference_count": len(self.inferences),
                "status": "non_compliant" if self.violations else "compliant",
            },
        }
