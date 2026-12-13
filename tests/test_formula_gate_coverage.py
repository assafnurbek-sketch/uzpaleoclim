"""Static regression checks for registered scientific calculation gates."""
from __future__ import annotations

import ast
import json
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
REGISTRY = ROOT / "data" / "formula_registry.json"


def _calls_formula_gate(node: ast.AST) -> bool:
    return any(
        isinstance(child, ast.Call)
        and isinstance(child.func, ast.Name)
        and child.func.id == "require_scientific_formula_use"
        for child in ast.walk(node)
    )


class FormulaGateCoverageTests(unittest.TestCase):
    def test_every_registered_legacy_entrypoint_has_a_fail_closed_gate(self):
        payload = json.loads(REGISTRY.read_text(encoding="utf-8"))
        entrypoints = payload["policy"]["guarded_entrypoints"]
        self.assertTrue(entrypoints)

        for entrypoint in entrypoints:
            with self.subTest(entrypoint=entrypoint):
                if entrypoint.endswith(" module execution"):
                    module_name = entrypoint.removesuffix(" module execution").strip()
                    tree = ast.parse((ROOT / f"{module_name}.py").read_text(encoding="utf-8"))
                    top_level_nodes = [
                        node for node in tree.body
                        if not isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef))
                    ]
                    self.assertTrue(
                        any(_calls_formula_gate(node) for node in top_level_nodes),
                        f"{entrypoint} must call the formula gate at module execution",
                    )
                    continue

                module_name, function_name = entrypoint.split(".", 1)
                tree = ast.parse((ROOT / f"{module_name}.py").read_text(encoding="utf-8"))
                functions = [
                    node for node in tree.body
                    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef))
                    and node.name == function_name
                ]
                self.assertEqual(len(functions), 1, f"{entrypoint} must resolve to one function")
                self.assertTrue(
                    _calls_formula_gate(functions[0]),
                    f"{entrypoint} must call the formula gate before calculation",
                )


if __name__ == "__main__":
    unittest.main()
