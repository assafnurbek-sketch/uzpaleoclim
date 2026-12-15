import unittest
from pathlib import Path


class FrontendInventorySeparationTests(unittest.TestCase):
    def test_descriptive_inventory_has_its_own_panel(self):
        html = (Path(__file__).resolve().parents[1] / "frontend/index.html").read_text(encoding="utf-8")
        self.assertIn('id="dataInventoryPanel"', html)
        self.assertIn('id="calculationReadinessPanel"', html)
        self.assertIn("DESCRIPTIVE DATA INVENTORY — NOT A CLIMATE RECONSTRUCTION", html)

    def test_inventory_is_loaded_and_rendered_before_reconstruction_readiness(self):
        html = (Path(__file__).resolve().parents[1] / "frontend/index.html").read_text(encoding="utf-8")
        start = html.index("async function runCalculationMode()")
        end = html.index("async function runExploratoryCalculation()", start)
        function = html[start:end]
        inventory_fetch = function.index('fetch("/api/data_analysis?"')
        inventory_render = function.index("renderDataInventory(inventoryData)")
        readiness_fetch = function.index('fetch("/api/calculation_readiness?"')
        self.assertLess(inventory_fetch, inventory_render)
        self.assertLess(inventory_render, readiness_fetch)
        self.assertIn("Keep an already rendered inventory visible if calculation readiness fails.", function)
        self.assertNotIn('document.getElementById("dataInventoryPanel").style.display = "none";\n    errorBox', function)


if __name__ == "__main__":
    unittest.main()
