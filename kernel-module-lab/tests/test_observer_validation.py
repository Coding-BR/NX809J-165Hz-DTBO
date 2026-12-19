import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

path = Path(__file__).resolve().parents[1] / "scripts" / "validate-observer.py"
spec = importlib.util.spec_from_file_location("observer_validation", path)
validation = importlib.util.module_from_spec(spec)
spec.loader.exec_module(validation)


class ObserverValidationTests(unittest.TestCase):
    def test_missing_observer_export_fails(self):
        with patch.object(validation, "modinfo_value", side_effect=[
                "expected SMP modversions", "stock SMP modversions"]), \
             patch.object(validation.abi, "module_versions", side_effect=[
                {"module_layout": 1, "missing": 2}, {"module_layout": 1}]):
            result = validation.validate(b"observer", b"target", {"module_layout": 1}, "expected")
        self.assertFalse(result["offline_checks_passed"])
        self.assertEqual(result["observer_missing_exports"], ["missing"])

    def test_matching_imports_and_flags(self):
        with patch.object(validation, "modinfo_value", side_effect=[
                "expected SMP modversions", "stock SMP modversions"]), \
             patch.object(validation.abi, "module_versions", side_effect=[
                {"module_layout": 1}, {"module_layout": 1}]):
            result = validation.validate(b"observer", b"target", {"module_layout": 1}, "expected")
        self.assertTrue(result["offline_checks_passed"])
        self.assertFalse(result["runtime_tested"])


if __name__ == "__main__":
    unittest.main()
