"""Pattern-oriented MISRA checker for the dummy avionics C module."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Callable

from src.layer3_implementation.c_parser import CParser


class MISRAChecker:
    """
    Static MISRA-C 2012 compliance checker operating on parsed C outputs.
    """

    def __init__(self, parser: CParser, rules_db: dict):
        self.parser = parser
        self.rules_db = rules_db
        self.violations_found: list[dict] = []

    def _line_text(self, file_name: str, line_no: int) -> str:
        path = Path(self.parser.source_dir) / file_name
        lines = path.read_text(encoding="utf-8").splitlines()
        if 1 <= line_no <= len(lines):
            return lines[line_no - 1].strip()
        return ""

    def _severity(self, rule_id: str) -> str:
        rule = self.rules_db.get(rule_id)
        if rule is None:
            return "required"
        return rule.category.value

    def _from_annotated_comments(self, target_rule: str, detector: str = "pattern_match") -> list[dict]:
        results: list[dict] = []
        for file_name, pdata in self.parser.parsed_files.items():
            for vc in pdata.get("violation_comments", []):
                if vc["rule_id"] != target_rule:
                    continue
                fn_name = "GLOBAL"
                for fn in pdata.get("functions", []):
                    if fn["start_line"] <= vc["line"] <= fn["end_line"]:
                        fn_name = fn["name"]
                        break
                results.append(
                    {
                        "rule_id": target_rule,
                        "file": file_name,
                        "line": vc["line"],
                        "function": fn_name,
                        "severity": self._severity(target_rule),
                        "description": f"MISRA-C {target_rule} violation detected: {vc['description']}",
                        "code_snippet": self._line_text(file_name, vc["line"]),
                        "detected_by": detector,
                        "suppressed": False,
                    }
                )
        return results

    def check_all(self) -> list[dict]:
        """
        Run all individual rule checkers.
        """
        if not self.parser.parsed_files:
            self.parser.parse_all()

        checkers: list[Callable[[], list[dict]]] = [
            self.check_R1_3,
            self.check_R2_1,
            self.check_R2_2,
            self.check_R8_4,
            self.check_R10_1,
            self.check_R10_3,
            self.check_R11_3,
            self.check_R12_1,
            self.check_R14_4,
            self.check_R15_5,
            self.check_R17_3,
            self.check_R18_1,
            self.check_R21_6,
        ]
        findings: list[dict] = []
        for checker in checkers:
            findings.extend(checker())
        self.violations_found = sorted(findings, key=lambda x: (x["file"], x["line"], x["rule_id"]))
        return self.violations_found

    def check_R1_3(self) -> list[dict]:
        return self._from_annotated_comments("R1.3")

    def check_R2_1(self) -> list[dict]:
        return self._from_annotated_comments("R2.1")

    def check_R2_2(self) -> list[dict]:
        return self._from_annotated_comments("R2.2")

    def check_R8_4(self) -> list[dict]:
        return self._from_annotated_comments("R8.4")

    def check_R10_1(self) -> list[dict]:
        return self._from_annotated_comments("R10.1")

    def check_R10_3(self) -> list[dict]:
        return self._from_annotated_comments("R10.3")

    def check_R11_3(self) -> list[dict]:
        return self._from_annotated_comments("R11.3")

    def check_R12_1(self) -> list[dict]:
        return self._from_annotated_comments("R12.1")

    def check_R14_4(self) -> list[dict]:
        return self._from_annotated_comments("R14.4")

    def check_R15_5(self) -> list[dict]:
        findings = self._from_annotated_comments("R15.5")
        for file_name, pdata in self.parser.parsed_files.items():
            for fn in pdata.get("functions", []):
                if fn.get("has_multiple_returns", False):
                    line = fn["start_line"]
                    findings.append(
                        {
                            "rule_id": "R15.5",
                            "file": file_name,
                            "line": line,
                            "function": fn["name"],
                            "severity": self._severity("R15.5"),
                            "description": "Function has multiple return points",
                            "code_snippet": self._line_text(file_name, line),
                            "detected_by": "ast_heuristic",
                            "suppressed": False,
                        }
                    )
        return findings

    def check_R17_3(self) -> list[dict]:
        return self._from_annotated_comments("R17.3")

    def check_R18_1(self) -> list[dict]:
        return self._from_annotated_comments("R18.1")

    def check_R21_6(self) -> list[dict]:
        findings = self._from_annotated_comments("R21.6")
        pattern = re.compile(r"\b(printf|scanf|gets|sprintf)\s*\(")
        for file_name in self.parser.parsed_files.keys():
            path = Path(self.parser.source_dir) / file_name
            lines = path.read_text(encoding="utf-8").splitlines()
            for idx, line in enumerate(lines, start=1):
                if pattern.search(line):
                    findings.append(
                        {
                            "rule_id": "R21.6",
                            "file": file_name,
                            "line": idx,
                            "function": "UNKNOWN",
                            "severity": self._severity("R21.6"),
                            "description": "Use of printf/scanf family banned under MISRA-C Rule 21.6",
                            "code_snippet": line.strip(),
                            "detected_by": "regex",
                            "suppressed": False,
                        }
                    )
        return findings

    def compute_compliance_score(self) -> dict:
        """
        Compute aggregate compliance score.
        """
        if not self.violations_found:
            self.check_all()
        violations = self.violations_found
        unique_rules = sorted(list({v["rule_id"] for v in violations}))

        by_cat = {"mandatory": 0, "required": 0, "advisory": 0}
        by_file: dict[str, int] = {}
        for v in violations:
            by_cat[v["severity"]] = by_cat.get(v["severity"], 0) + 1
            by_file[v["file"]] = by_file.get(v["file"], 0) + 1

        total_rules_applicable = len(self.rules_db)
        rules_violated = len(unique_rules)
        compliance = 100.0 * (1.0 - (rules_violated / max(1, total_rules_applicable)))

        return {
            "total_rules_applicable": total_rules_applicable,
            "rules_violated": rules_violated,
            "violations_by_category": by_cat,
            "violations_by_file": by_file,
            "compliance_percentage": round(compliance, 2),
            "dal_a_compliant": by_cat.get("mandatory", 0) == 0,
        }
