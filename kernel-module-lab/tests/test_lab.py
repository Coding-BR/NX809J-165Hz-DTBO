import base64
import hashlib
import importlib.util
from pathlib import Path
import struct
import tempfile
import unittest
import zipfile

LAB = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, LAB / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


abi = load("compare-abi")
pack = load("build-ksu-zip")
profile = load("extract-panel-profile")


def elf_with_extended_versions():
    names = b"\0.shstrtab\0__version_ext_names\0__version_ext_crcs\0"
    payloads = [
        (b".shstrtab", 3, names),
        (b"__version_ext_names", 1, b"alpha\0module_layout\0"),
        (b"__version_ext_crcs", 1, struct.pack("<II", 0x12345678, 0xabcdef01)),
    ]
    data = bytearray(64)
    data[:6] = b"\x7fELF\x02\x01"
    struct.pack_into("<H", data, 18, 183)
    headers = [bytes(64)]
    for name, kind, payload in payloads:
        offset = len(data)
        data.extend(payload)
        headers.append(struct.pack("<IIQQQQIIQQ", names.index(name), kind,
                                   0, 0, offset, len(payload), 0, 0, 1, 0))
    shoff = len(data)
    data.extend(b"".join(headers))
    struct.pack_into("<Q", data, 40, shoff)
    struct.pack_into("<HHH", data, 58, 64, len(headers), 1)
    return bytes(data)


class AbiTests(unittest.TestCase):
    def test_extended_versions(self):
        self.assertEqual(abi.module_versions(elf_with_extended_versions()),
                         {"alpha": 0x12345678, "module_layout": 0xabcdef01})

    def test_mismatch_is_reported(self):
        result = abi.compare({"module_layout": 1, "a": 2}, {"module_layout": 3, "a": 2})
        self.assertFalse(result["module_layout_matches"])
        self.assertEqual(result["matching_crc"], 1)
        self.assertEqual(result["different_examples"], ["module_layout"])

    def test_rejects_non_elf(self):
        with self.assertRaises(ValueError):
            abi.module_versions(b"not an ELF")

    def test_symvers(self):
        self.assertEqual(abi.read_symvers("0x1234\tfoo\tvmlinux\tEXPORT_SYMBOL\n"),
                         {"foo": 0x1234})


class PackageTests(unittest.TestCase):
    def test_reproducible_diagnostic_package(self):
        with tempfile.TemporaryDirectory() as tmp:
            a, b = Path(tmp) / "a.zip", Path(tmp) / "b.zip"
            pack.build(a)
            pack.build(b)
            self.assertEqual(a.read_bytes(), b.read_bytes())
            with zipfile.ZipFile(a) as z:
                self.assertIsNone(z.testzip())
                self.assertEqual(set(z.namelist()),
                                 {"module.prop", "action.sh", "diagnose.sh", "skip_mount"})
                self.assertNotIn("service.sh", z.namelist())
                self.assertNotIn("post-fs-data.sh", z.namelist())
                self.assertIn(b"diagn", z.read("module.prop").lower())
            with self.assertRaises(FileExistsError):
                pack.build(a)

    def test_property_encoding(self):
        data = bytes(range(32))
        encoded = profile.encode_property(data)
        self.assertEqual(base64.b64decode(encoded["base64"]), data)
        self.assertEqual(encoded["sha256"], hashlib.sha256(data).hexdigest())
        self.assertEqual(encoded["bytes"], len(data))


if __name__ == "__main__":
    unittest.main()
