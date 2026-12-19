import importlib.util
from pathlib import Path
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/summarize-display-comparison.py"
spec = importlib.util.spec_from_file_location("display_comparison", SCRIPT)
comparison = importlib.util.module_from_spec(spec)
spec.loader.exec_module(comparison)


def report(stock="stock", similarity=0.5, exact=False):
    return {"stock_sha256": stock, "functions": {"f": {
        "instruction_word_similarity": similarity,
        "opcode_sequence_similarity": similarity,
        "instruction_words_equal": exact,
    }}}


class DisplayComparisonTests(unittest.TestCase):
    def test_comparison(self):
        result = comparison.summarize(report(similarity=1, exact=True), report())
        self.assertEqual(result["function_count"], 1)
        self.assertEqual(result["instruction_word_similarity"]["redmagic_higher"], 1)
        self.assertEqual(result["identical_instruction_words"]["redmagic"], ["f"])

    def test_rejects_different_stock_or_functions(self):
        with self.assertRaises(ValueError):
            comparison.summarize(report(), report(stock="other"))
        other = report()
        other["functions"] = {}
        with self.assertRaises(ValueError):
            comparison.summarize(report(), other)


if __name__ == "__main__":
    unittest.main()
