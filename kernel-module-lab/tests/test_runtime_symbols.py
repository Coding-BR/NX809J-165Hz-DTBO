import importlib.util
from pathlib import Path
import unittest

path = Path(__file__).resolve().parents[1] / "scripts" / "audit-runtime-symbols.py"
spec = importlib.util.spec_from_file_location("runtime_symbols", path)
symbols = importlib.util.module_from_spec(spec)
spec.loader.exec_module(symbols)


class RuntimeSymbolTests(unittest.TestCase):
    def test_owners_and_missing(self):
        listing = ("00000000 T kernel_only\n"
                   "00000000 t external [vendor_a]\n"
                   "00000000 t probe [msm_drm]\n")
        result = symbols.summarize(listing, {"kernel_only", "external", "absent"}, "probe")
        self.assertEqual(result["found_with_module_owner"], 1)
        self.assertEqual(result["module_owner_counts"], {"vendor_a": 1})
        self.assertEqual(result["found_only_in_kernel"], 1)
        self.assertEqual(result["not_found_names"], ["absent"])
        self.assertEqual(result["probe_symbol_owners"], ["msm_drm"])


if __name__ == "__main__":
    unittest.main()
