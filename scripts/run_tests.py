"""Run the maintained feature and tooling suite from any working directory."""
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

if __name__ == "__main__":
    suite = unittest.defaultTestLoader.discover(
        start_dir=str(ROOT / "tests"), pattern="test_search_*.py"
    )
    suite.addTests(unittest.defaultTestLoader.discover(
        start_dir=str(ROOT / "tests"), pattern="test_measurements.py"
    ))
    if suite.countTestCases() == 0:
        raise SystemExit("No search regression tests were discovered.")
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    raise SystemExit(0 if result.wasSuccessful() else 1)
