"""Structured MISRA-C:2012 rule database for CaaFM Layer 1."""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Iterable


class MISRACategory(Enum):
    """MISRA rule criticality categories."""

    MANDATORY = "mandatory"
    REQUIRED = "required"
    ADVISORY = "advisory"


@dataclass(frozen=True)
class MISRARule:
    """Structured representation of a MISRA-C:2012 rule."""

    rule_id: str
    category: MISRACategory
    title: str
    description: str
    rationale: str
    applicable_dal: list[str]
    cwe_mapping: list[str]
    detectable: bool
    checker_pattern: str


ALL_DAL_LEVELS: list[str] = ["DAL_A", "DAL_B", "DAL_C", "DAL_D"]

# Requested complete ruleset coverage.
RULE_IDS: list[str] = [
    "R1.1", "R1.3", "R2.1", "R2.2", "R2.3", "R2.4", "R2.6", "R2.7",
    "R4.1", "R4.2",
    "R5.1", "R5.2", "R5.3", "R5.4", "R5.5", "R5.6", "R5.7", "R5.8", "R5.9",
    "R6.1", "R6.2",
    "R7.1", "R7.2", "R7.3", "R7.4",
    "R8.1", "R8.2", "R8.3", "R8.4", "R8.5", "R8.6", "R8.7", "R8.8", "R8.9",
    "R8.10", "R8.11", "R8.12", "R8.13", "R8.14",
    "R9.1", "R9.2", "R9.3", "R9.4", "R9.5",
    "R10.1", "R10.2", "R10.3", "R10.4", "R10.5", "R10.6", "R10.7", "R10.8",
    "R11.1", "R11.2", "R11.3", "R11.4", "R11.5", "R11.6", "R11.7", "R11.8", "R11.9",
    "R12.1", "R12.2", "R12.3", "R12.4", "R12.5",
    "R13.1", "R13.2", "R13.3", "R13.4", "R13.5", "R13.6",
    "R14.1", "R14.2", "R14.3", "R14.4",
    "R15.1", "R15.2", "R15.3", "R15.4", "R15.5", "R15.6", "R15.7",
    "R16.1", "R16.2", "R16.3", "R16.4", "R16.5", "R16.6", "R16.7",
    "R17.1", "R17.2", "R17.3", "R17.4", "R17.5", "R17.6", "R17.7", "R17.8",
    "R18.1", "R18.2", "R18.3", "R18.4", "R18.5", "R18.6", "R18.7", "R18.8",
    "R19.1", "R19.2",
    "R20.1", "R20.2", "R20.3", "R20.4", "R20.5", "R20.6", "R20.7", "R20.8",
    "R20.9", "R20.10", "R20.11", "R20.12", "R20.13", "R20.14",
    "R21.1", "R21.2", "R21.3", "R21.4", "R21.5", "R21.6", "R21.7", "R21.8",
    "R21.9", "R21.10", "R21.11", "R21.12", "R21.13", "R21.14", "R21.15", "R21.16",
    "R22.1", "R22.2", "R22.3", "R22.4", "R22.5", "R22.6", "R22.7", "R22.8", "R22.9", "R22.10",
]

_CHAPTER_THEME: dict[int, str] = {
    1: "Language environment and implementation-defined behavior",
    2: "Compilation and dead/unreachable code hygiene",
    4: "Lexical conventions and character handling",
    5: "Identifier uniqueness and naming discipline",
    6: "Type declarations and bit-field representation",
    7: "Literals and constant expression consistency",
    8: "Declarations, definitions, linkage, and visibility",
    9: "Initialization completeness and aggregate setup",
    10: "Essential type model and implicit conversion safety",
    11: "Pointer conversions and cast safety",
    12: "Expression evaluation, precedence, and side-effect control",
    13: "Side effects, sequencing, and expression purity",
    14: "Control flow well-formedness and boolean clarity",
    15: "Function exit and structured statement design",
    16: "Switch statement completeness and clarity",
    17: "Function interfaces, arguments, recursion, and declarations",
    18: "Array and pointer bounds and arithmetic safety",
    19: "Union and type-punning restrictions",
    20: "Preprocessor discipline and include correctness",
    21: "Standard library prohibition/restriction set",
    22: "Runtime library error handling and resource control",
}

_CHAPTER_CWE: dict[int, list[str]] = {
    1: ["CWE-758", "CWE-119"],
    2: ["CWE-561", "CWE-670"],
    4: ["CWE-172", "CWE-176"],
    5: ["CWE-706", "CWE-710"],
    6: ["CWE-190", "CWE-704"],
    7: ["CWE-681", "CWE-686"],
    8: ["CWE-478", "CWE-563"],
    9: ["CWE-457", "CWE-665"],
    10: ["CWE-190", "CWE-192", "CWE-681"],
    11: ["CWE-704", "CWE-588"],
    12: ["CWE-783", "CWE-691"],
    13: ["CWE-768", "CWE-691"],
    14: ["CWE-570", "CWE-571"],
    15: ["CWE-393", "CWE-670"],
    16: ["CWE-478", "CWE-484"],
    17: ["CWE-758", "CWE-628"],
    18: ["CWE-119", "CWE-125", "CWE-787"],
    19: ["CWE-843", "CWE-704"],
    20: ["CWE-829", "CWE-706"],
    21: ["CWE-242", "CWE-676"],
    22: ["CWE-252", "CWE-404"],
}

_CATEGORY_OVERRIDES: dict[str, MISRACategory] = {
    "R1.1": MISRACategory.MANDATORY,
    "R1.3": MISRACategory.MANDATORY,
    "R2.1": MISRACategory.REQUIRED,
    "R2.2": MISRACategory.REQUIRED,
    "R8.4": MISRACategory.REQUIRED,
    "R10.1": MISRACategory.REQUIRED,
    "R10.3": MISRACategory.REQUIRED,
    "R11.3": MISRACategory.REQUIRED,
    "R12.1": MISRACategory.ADVISORY,
    "R14.4": MISRACategory.REQUIRED,
    "R15.5": MISRACategory.ADVISORY,
    "R17.3": MISRACategory.REQUIRED,
    "R18.1": MISRACategory.REQUIRED,
    "R21.6": MISRACategory.REQUIRED,
}

_DETECTABILITY_OVERRIDES: dict[str, bool] = {
    "R1.1": False,
    "R1.3": False,
    "R2.3": False,
    "R2.4": False,
    "R15.7": False,
    "R22.6": False,
    "R22.7": False,
}

_PATTERN_OVERRIDES: dict[str, str] = {
    "R1.3": r"(array\s*\+\s*size|ptr\s*\+\s*len|undefined_behavior)",
    "R2.1": r"return\s+[^;]+;\s*[^}]+",
    "R2.2": r"(\w+)\s*=\s*[^;]+;\s*(?:/\*.*\*/\s*)*(?!.*\b\1\b)",
    "R8.4": r"function_definition_without_visible_prototype",
    "R10.1": r"signed_unsigned_mixed_expression",
    "R10.3": r"narrowing_assignment",
    "R11.3": r"\(\s*(?:u?int(?:32|64)_t|long|int)\s*\)\s*\w+",
    "R12.1": r"ambiguous_precedence_without_parentheses",
    "R14.4": r"if\s*\(\s*[^!=<>()]+\s*\)",
    "R15.5": r"multiple_return_points",
    "R17.3": r"call_without_prototype",
    "R18.1": r"array_index_out_of_bounds|ptr_arith_bound",
    "R21.6": r"\b(printf|scanf|gets|sprintf|vsprintf)\b",
}

_TITLE_OVERRIDES: dict[str, str] = {
    "R1.1": "Compilation environment shall be documented and understood",
    "R1.3": "No occurrence of undefined or critical unspecified behavior",
    "R2.1": "Unreachable code shall not be present",
    "R2.2": "Dead code shall not be present",
    "R8.4": "A compatible declaration shall be visible for each function definition",
    "R10.1": "Operands shall follow essential type model constraints",
    "R10.3": "Expression value shall not be assigned to narrower or different essential type",
    "R11.3": "Cast between pointer and integer types shall not be performed",
    "R12.1": "Operator precedence should be explicit with parentheses",
    "R14.4": "Conditional expressions shall be essentially boolean",
    "R15.5": "A function should have a single point of exit at the end",
    "R17.3": "A function shall not be called before a prototype is visible",
    "R18.1": "Pointer arithmetic shall remain within the bounds of an array",
    "R21.6": "Standard I/O functions from stdio.h shall not be used",
}

_DESC_OVERRIDES: dict[str, str] = {
    "R1.3": "Code shall avoid constructs whose behavior is undefined by the C language or depends on implementation-specific undefined semantics.",
    "R2.1": "Statements that cannot be executed in any runtime path are prohibited and must be removed.",
    "R2.2": "Computed values that are never observed or consumed are disallowed as dead code.",
    "R8.4": "Every externally or internally linked function definition requires a compatible prototype visible before the definition.",
    "R10.1": "Expressions shall avoid implicit signed/unsigned essential type mixing that can alter value interpretation.",
    "R10.3": "Assignments shall not silently narrow, truncate, or reinterpret an expression into an incompatible essential type.",
    "R11.3": "Conversions between pointers and integral types are prohibited except where explicitly permitted by architecture abstraction.",
    "R12.1": "Parentheses should be used to remove ambiguity when expression meaning depends on operator precedence.",
    "R14.4": "Conditions in if/while/for shall evaluate an essentially boolean expression rather than arithmetic objects.",
    "R15.5": "Functions should terminate through one final return path to simplify verification and post-condition reasoning.",
    "R17.3": "A function shall be declared with a prototype before any call site to guarantee argument and return type checking.",
    "R18.1": "Any pointer arithmetic must remain within the same array object or one-past boundary without dereferencing beyond range.",
    "R21.6": "Use of stdio-formatted I/O is prohibited in safety code due to nondeterminism and hidden runtime dependencies.",
}


def _default_category(chapter: int) -> MISRACategory:
    if chapter in {1, 4, 5, 8, 9, 10, 11, 14, 17, 18, 20, 21, 22}:
        return MISRACategory.REQUIRED
    if chapter in {2, 6, 16, 19}:
        return MISRACategory.MANDATORY
    return MISRACategory.ADVISORY


def _parse_rule_id(rule_id: str) -> tuple[int, int]:
    chapter_str, rule_str = rule_id[1:].split(".")
    return int(chapter_str), int(rule_str)


def _build_rule(rule_id: str) -> MISRARule:
    chapter, number = _parse_rule_id(rule_id)
    category = _CATEGORY_OVERRIDES.get(rule_id, _default_category(chapter))
    theme = _CHAPTER_THEME[chapter]
    title = _TITLE_OVERRIDES.get(rule_id, f"{theme}: rule {chapter}.{number} control")
    description = _DESC_OVERRIDES.get(
        rule_id,
        (
            f"MISRA-C 2012 Rule {chapter}.{number} constrains {theme.lower()} to keep "
            "safety-critical C behavior deterministic, analyzable, and reviewable."
        ),
    )
    rationale = (
        f"Rule {chapter}.{number} reduces latent defects in high-assurance avionics software by enforcing "
        "predictable coding patterns, strengthening static analysis coverage, and improving certification evidence."
    )
    if category == MISRACategory.MANDATORY:
        dal = ["DAL_A", "DAL_B", "DAL_C", "DAL_D"]
    elif category == MISRACategory.REQUIRED:
        dal = ["DAL_A", "DAL_B", "DAL_C"]
    else:
        dal = ["DAL_A", "DAL_B"]

    detectable = _DETECTABILITY_OVERRIDES.get(rule_id, True)
    pattern = _PATTERN_OVERRIDES.get(rule_id, rf"misra_rule_{chapter}_{number}_pattern")

    return MISRARule(
        rule_id=rule_id,
        category=category,
        title=title,
        description=description,
        rationale=rationale,
        applicable_dal=dal,
        cwe_mapping=_CHAPTER_CWE[chapter],
        detectable=detectable,
        checker_pattern=pattern,
    )


MISRA_RULES_DB: dict[str, MISRARule] = {rule_id: _build_rule(rule_id) for rule_id in RULE_IDS}


def get_rules_by_category(category: MISRACategory) -> list[MISRARule]:
    """Return all rules matching the requested MISRA category."""

    return sorted(
        [rule for rule in MISRA_RULES_DB.values() if rule.category == category],
        key=lambda r: (int(r.rule_id[1:].split(".")[0]), int(r.rule_id.split(".")[1])),
    )


def get_rules_by_dal(dal_level: str) -> list[MISRARule]:
    """Return all rules that apply to the given DAL level."""

    dal_norm = dal_level.strip().upper()
    return sorted(
        [rule for rule in MISRA_RULES_DB.values() if dal_norm in rule.applicable_dal],
        key=lambda r: (int(r.rule_id[1:].split(".")[0]), int(r.rule_id.split(".")[1])),
    )


def iter_rules() -> Iterable[MISRARule]:
    """Yield all rules in chapter/rule order."""

    yield from sorted(
        MISRA_RULES_DB.values(),
        key=lambda r: (int(r.rule_id[1:].split(".")[0]), int(r.rule_id.split(".")[1])),
    )
