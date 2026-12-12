import tempfile
import unittest
from pathlib import Path

from uzpac.api.security import resolve_result_download


class ResultDownloadSecurityTests(unittest.TestCase):
    def test_allows_existing_csv_inside_results(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            target = results / "output.csv"
            target.write_text("year,value\n", encoding="utf-8")
            import os
            previous = os.getcwd()
            try:
                os.chdir(root)
                self.assertEqual(resolve_result_download("results/output.csv", results), target)
            finally:
                os.chdir(previous)

    def test_rejects_path_traversal(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "results").mkdir()
            (root / "secret.txt").write_text("private", encoding="utf-8")
            import os
            previous = os.getcwd()
            try:
                os.chdir(root)
                with self.assertRaises(FileNotFoundError):
                    resolve_result_download("results/../secret.txt", root / "results")
            finally:
                os.chdir(previous)

    def test_rejects_non_result_extension(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            results = root / "results"
            results.mkdir()
            (results / "payload.txt").write_text("x", encoding="utf-8")
            import os
            previous = os.getcwd()
            try:
                os.chdir(root)
                with self.assertRaises(FileNotFoundError):
                    resolve_result_download("results/payload.txt", results)
            finally:
                os.chdir(previous)


if __name__ == "__main__":
    unittest.main()
