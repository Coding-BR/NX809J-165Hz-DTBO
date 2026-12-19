import importlib.util
import json
from pathlib import Path
import unittest

LAB = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, LAB / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


analysis = load("analyze-display-module")
export = load("export-display-source")
planner = load("plan-display-profile")


class DisplayAnalysisTests(unittest.TestCase):
    def test_function_symbols_and_exports_are_distinct(self):
        table = """
0000000000000000 l F .text 000000000000000c foo
0000000000000020 g F .text 0000000000000004 bar
0000000000000000 l O __ksymtab 000000000000000c __ksymtab_bar
"""
        symbols = analysis.symbol_table(table)
        self.assertEqual(symbols["foo"], [(".text", 0, 12)])
        self.assertEqual(analysis.export_names(table), {"bar"})

    def test_direct_relocated_and_indirect_calls(self):
        text = """
       0: 94000000 bl 0x0 <foo>
          0: R_AARCH64_CALL26 dsi_test
       4: d63f0000 blr x0
       8: 94000000 bl 0x20 <bar>
"""
        result = analysis.summarize_function(text, ".text", 0, 12, {"bar": [(".text", 32, 4)]})
        self.assertEqual(result["relocated_calls"], {"dsi_test": 1})
        self.assertEqual(result["resolved_local_calls"], {"bar": 1})
        self.assertEqual(result["indirect_call_sites"], 1)
        self.assertEqual(result["instruction_count"], 3)

    def test_git_blob_verification_handles_windows_line_endings(self):
        expected = export.blob_hash(b"one\ntwo\n")
        self.assertEqual(export.verified_bytes(b"one\r\ntwo\r\n", expected), b"one\ntwo\n")
        with self.assertRaises(ValueError):
            export.verified_bytes(b"changed\n", expected)

    def test_panel_scalar_requires_four_bytes(self):
        key = planner.PREFIX + "panel-framerate"
        self.assertEqual(planner.scalar({key: b"\0\0\0\xa5"}, "panel-framerate"), 165)
        with self.assertRaises(ValueError):
            planner.scalar({key: b"\xa5"}, "panel-framerate")

    def test_pinned_reference_metadata(self):
        lock = json.loads((LAB / "display-reference-lock.json").read_text(encoding="utf-8"))
        self.assertRegex(lock["commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(lock["archive_sha256"], r"^[0-9a-f]{64}$")
        self.assertTrue(all(len(sha) == 40 for sha in lock["files"].values()))
        self.assertEqual(len(analysis.FUNCTIONS), len(set(analysis.FUNCTIONS)))


if __name__ == "__main__":
    unittest.main()
