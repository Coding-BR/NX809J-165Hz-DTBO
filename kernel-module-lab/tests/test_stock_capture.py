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


capture = load("run-stock-display-capture")
mapping = load("analyze-oem-mode-map")


class StockCaptureTests(unittest.TestCase):
    def test_parse_events_and_arguments(self):
        result = capture.parse_capture("""
ETAPA 120 Hz
oem_result_hz=120
active_sf_hz=120.00
find_ret calls=3 negative=0 reported=3
mode find hz=120 calls=3
mode set hz=120 calls=1
# entries-in-buffer/entries-written: 15/15   #P:8
""")
        self.assertEqual(result[0]["oem_result_hz"], 120)
        self.assertEqual(result[0]["sf_reported_hz"], [120.0])
        self.assertEqual(result[0]["mode_arguments_hz"]["set"], {"120": 1})
        self.assertEqual(result[0]["events"]["find_ret"]["negative_returns"], 0)
        self.assertEqual(result[0]["trace_entries_written"], 15)

    def test_mapping_from_switch(self):
        smali = """
.method public final convertModeToValue(I)V
    const/16 p0, 0x3c
    const/16 v1, 0x5a
    packed-switch p1, :table
    :pswitch_0
    return-void
    :pswitch_1
    sput p0, Ltest;->sSettingFps:I
    return-void
    :pswitch_2
    sput v1, Ltest;->sSettingFps:I
    return-void
    :table
    .packed-switch 0x0
        :pswitch_0
        :pswitch_1
        :pswitch_2
    .end packed-switch
.end method
"""
        self.assertEqual(mapping.parse_mapping(smali), {"0": "automatic", "1": 60, "2": 90})
        with self.assertRaises(ValueError):
            mapping.parse_mapping("missing")

    def test_published_oem_evidence(self):
        report = json.loads((LAB / "evidence/stock-display-oem-runtime.json").read_text(encoding="utf8"))
        self.assertTrue(report["original_state_restored"])
        self.assertEqual(report["original_mode_index"], report["restored_mode_index"])
        self.assertEqual([s["requested_hz"] for s in report["stages"]], [144, 120, 90, 60])
        for stage in report["stages"]:
            hz = str(stage["requested_hz"])
            self.assertGreater(stage["mode_arguments_hz"]["set"].get(hz, 0), 0)
            self.assertEqual(stage["events"]["set_ret"]["negative_returns"], 0)


if __name__ == "__main__":
    unittest.main()
