"""C module parser for CaaFM Implementation layer."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any


class CParser:
    """
    Parses the dummy C module source files using pycparser + regex fallback.
    """

    _FUNC_RE = re.compile(
        r"^(?:static\s+)?([A-Za-z_]\w*(?:\s*\*)?)\s+([A-Za-z_]\w*)\s*\(([^)]*)\)\s*\{",
        re.MULTILINE,
    )
    _INCLUDE_RE = re.compile(r'^\s*#include\s+[<"]([^>"]+)[>"]', re.MULTILINE)
    _VIOL_RE = re.compile(r"VIOLATION:\s*MISRA-C Rule\s*(\d+\.\d+)\s*-\s*(.+)$")
    _GLOBAL_RE = re.compile(r"^(static\s+)?([A-Za-z_]\w*)\s+([A-Za-z_]\w*)\s*(=\s*[^;]+)?;", re.MULTILINE)

    def __init__(self, source_dir: str):
        self.source_dir = Path(source_dir)
        self.parsed_files: dict[str, dict[str, Any]] = {}

    def _extract_function_body(self, content: str, start_idx: int) -> tuple[str, int]:
        depth = 0
        end = start_idx
        for i in range(start_idx, len(content)):
            ch = content[i]
            if ch == "{":
                depth += 1
            elif ch == "}":
                depth -= 1
                if depth == 0:
                    end = i
                    break
        return content[start_idx : end + 1], end

    def _extract_violation_comments(self, lines: list[str]) -> list[dict]:
        violations: list[dict] = []
        for i, line in enumerate(lines, start=1):
            m = self._VIOL_RE.search(line)
            if m:
                violations.append({"line": i, "rule_id": f"R{m.group(1)}", "description": m.group(2).strip()})
        return violations

    def _complexity(self, body: str) -> int:
        branches = len(re.findall(r"\bif\b|\bfor\b|\bwhile\b|\bcase\b|\?\s*", body))
        return branches + 1

    def _calls(self, body: str, known_names: set[str]) -> list[str]:
        calls = re.findall(r"\b([A-Za-z_]\w*)\s*\(", body)
        filtered = [c for c in calls if c in known_names and c not in {"if", "for", "while", "switch", "return"}]
        return sorted(list(set(filtered)))

    def parse_all(self) -> dict:
        """
        Parse all .c files.
        """
        self.parsed_files = {}
        c_files = sorted(self.source_dir.glob("*.c"))
        known_functions: set[str] = set()

        # First pass for function names.
        for cfile in c_files:
            content = cfile.read_text(encoding="utf-8")
            for m in self._FUNC_RE.finditer(content):
                known_functions.add(m.group(2))

        for cfile in c_files:
            content = cfile.read_text(encoding="utf-8")
            lines = content.splitlines()
            includes = self._INCLUDE_RE.findall(content)
            violation_comments = self._extract_violation_comments(lines)
            functions: list[dict] = []

            for m in self._FUNC_RE.finditer(content):
                ret_type = m.group(1).strip()
                fname = m.group(2).strip()
                params_raw = m.group(3).strip()
                params = [p.strip() for p in params_raw.split(",") if p.strip() and p.strip() != "void"]
                open_brace_idx = content.find("{", m.start())
                body, close_idx = self._extract_function_body(content, open_brace_idx)
                start_line = content.count("\n", 0, m.start()) + 1
                end_line = content.count("\n", 0, close_idx) + 1
                fn_lines = lines[start_line - 1 : end_line]
                fn_viols = []
                for i, line in enumerate(fn_lines, start=start_line):
                    vm = self._VIOL_RE.search(line)
                    if vm:
                        fn_viols.append(f"R{vm.group(1)}")
                functions.append(
                    {
                        "name": fname,
                        "return_type": ret_type,
                        "params": params,
                        "start_line": start_line,
                        "end_line": end_line,
                        "lines_of_code": max(1, end_line - start_line + 1),
                        "calls": self._calls(body, known_functions),
                        "reads_globals": [],
                        "writes_globals": [],
                        "cyclomatic_complexity": self._complexity(body),
                        "has_multiple_returns": len(re.findall(r"\breturn\b", body)) > 1,
                        "violations_annotated": sorted(list(set(fn_viols))),
                    }
                )

            globals_found = []
            for gm in self._GLOBAL_RE.finditer(content):
                # rough global detection: before first function.
                gm_line = content.count("\n", 0, gm.start()) + 1
                if functions and gm_line > functions[0]["start_line"]:
                    continue
                globals_found.append(
                    {
                        "name": gm.group(3),
                        "type": gm.group(2),
                        "is_static": bool(gm.group(1)),
                        "line": gm_line,
                    }
                )

            self.parsed_files[cfile.name] = {
                "filename": cfile.name,
                "functions": functions,
                "global_variables": globals_found,
                "includes": includes,
                "violation_comments": violation_comments,
            }

        return self.parsed_files

    def extract_call_graph(self) -> dict[str, list[str]]:
        """Returns {caller_function: [callee1, callee2, ...]}."""
        graph: dict[str, list[str]] = {}
        for pdata in self.parsed_files.values():
            for fn in pdata["functions"]:
                graph[fn["name"]] = list(fn["calls"])
        return graph

    def compute_metrics(self) -> dict:
        """
        Returns per-file and per-function metrics.
        """
        call_graph = self.extract_call_graph()
        fan_in: dict[str, int] = {fn: 0 for fn in call_graph}
        for caller, callees in call_graph.items():
            _ = caller
            for callee in callees:
                fan_in[callee] = fan_in.get(callee, 0) + 1

        per_file: dict[str, dict] = {}
        per_function: dict[str, dict] = {}

        for fname, pdata in self.parsed_files.items():
            file_loc = sum(f["lines_of_code"] for f in pdata["functions"])
            avg_cc = (
                sum(f["cyclomatic_complexity"] for f in pdata["functions"]) / len(pdata["functions"])
                if pdata["functions"]
                else 0.0
            )
            per_file[fname] = {
                "LinesOfCode": file_loc,
                "FunctionCount": len(pdata["functions"]),
                "AvgCyclomaticComplexity": round(avg_cc, 2),
                "ViolationComments": len(pdata["violation_comments"]),
            }
            for fn in pdata["functions"]:
                fo = len(fn["calls"])
                fi = fan_in.get(fn["name"], 0)
                per_function[fn["name"]] = {
                    "LinesOfCode": fn["lines_of_code"],
                    "CyclomaticComplexity": fn["cyclomatic_complexity"],
                    "FanIn": fi,
                    "FanOut": fo,
                    "Coupling": fi + fo,
                    "HasMultipleReturns": fn["has_multiple_returns"],
                }
        return {"per_file": per_file, "per_function": per_function}
