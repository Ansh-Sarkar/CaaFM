"""Tests for MISRA checker over dummy avionics module."""

from __future__ import annotations

from pathlib import Path

from src.layer1_normative.misra_rules import MISRA_RULES_DB
from src.layer3_implementation.c_parser import CParser
from src.layer4_verification.misra_checker import MISRAChecker


def _build_checker(source_dir: Path) -> MISRAChecker:
    parser = CParser(str(source_dir))
    parser.parse_all()
    return MISRAChecker(parser, MISRA_RULES_DB)


def test_all_13_injected_violations_detected() -> None:
    checker = _build_checker(Path("data/dummy_module/src"))
    all_v = checker.check_all()
    rules = {v["rule_id"] for v in all_v}
    expected = {
        "R1.3", "R2.1", "R2.2", "R8.4", "R10.1", "R10.3", "R11.3",
        "R12.1", "R14.4", "R15.5", "R17.3", "R18.1", "R21.6",
    }
    assert expected.issubset(rules)


def test_each_checker_method_finds_its_target_rule() -> None:
    checker = _build_checker(Path("data/dummy_module/src"))
    assert any(v["rule_id"] == "R1.3" for v in checker.check_R1_3())
    assert any(v["rule_id"] == "R2.1" for v in checker.check_R2_1())
    assert any(v["rule_id"] == "R2.2" for v in checker.check_R2_2())
    assert any(v["rule_id"] == "R8.4" for v in checker.check_R8_4())
    assert any(v["rule_id"] == "R10.1" for v in checker.check_R10_1())
    assert any(v["rule_id"] == "R10.3" for v in checker.check_R10_3())
    assert any(v["rule_id"] == "R11.3" for v in checker.check_R11_3())
    assert any(v["rule_id"] == "R12.1" for v in checker.check_R12_1())
    assert any(v["rule_id"] == "R14.4" for v in checker.check_R14_4())
    assert any(v["rule_id"] == "R15.5" for v in checker.check_R15_5())
    assert any(v["rule_id"] == "R17.3" for v in checker.check_R17_3())
    assert any(v["rule_id"] == "R18.1" for v in checker.check_R18_1())
    assert any(v["rule_id"] == "R21.6" for v in checker.check_R21_6())


def test_false_positive_clean_code_returns_no_violations(tmp_path: Path) -> None:
    src = tmp_path / "src"
    src.mkdir(parents=True, exist_ok=True)
    (src / "clean.c").write_text(
        "static int add(int a, int b) {\n"
        "    int c = a + b;\n"
        "    return c;\n"
        "}\n",
        encoding="utf-8",
    )
    checker = _build_checker(src)
    all_v = checker.check_all()
    assert all_v == []


def test_compliance_score_below_100_and_dal_a_false_with_mandatory() -> None:
    checker = _build_checker(Path("data/dummy_module/src"))
    checker.check_all()
    score = checker.compute_compliance_score()
    assert score["compliance_percentage"] < 100.0
    assert score["dal_a_compliant"] is False
