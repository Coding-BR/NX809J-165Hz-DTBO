import gzip
import importlib.util
import json
from pathlib import Path
import struct
import unittest

LAB = Path(__file__).resolve().parents[1]


def load(name):
    spec = importlib.util.spec_from_file_location(name, LAB / "scripts" / (name + ".py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


verify = load("verify-op15r-image")
prepare = load("prepare-op15r")


class Op15rTests(unittest.TestCase):
    def test_source_lock(self):
        lock = json.loads((LAB / "source-lock.json").read_text(encoding="utf-8"))
        for _, sha in lock["github_sources"].values():
            self.assertRegex(sha, r"^[0-9a-f]{40}$")
        self.assertRegex(lock["clang"]["commit"], r"^[0-9a-f]{40}$")
        self.assertRegex(lock["image_sha256"], r"^[0-9a-f]{64}$")

    def test_boot_v4(self):
        image = b"test kernel"
        boot = bytearray(4096 + len(image))
        boot[:8] = b"ANDROID!"
        struct.pack_into("<I", boot, 8, len(image))
        struct.pack_into("<I", boot, 40, 4)
        boot[4096:] = image
        self.assertEqual(verify.boot_kernel(boot), image)
        with self.assertRaises(ValueError):
            verify.boot_kernel(boot[:4096])

    def test_embedded_config(self):
        config = b"CONFIG_MODULES=y\n"
        image = b"prefixIKCFG_ST" + gzip.compress(config) + b"IKCFG_ED"
        self.assertEqual(verify.embedded_config(image), config)
        with self.assertRaises(ValueError):
            verify.embedded_config(b"missing")

    def test_upstream_step_replacement(self):
        action = ('    - name: Apply Other Patches\n'
                  '      run: |\n'
                  '        KERNEL_VERSION="${{ env.KERNEL_VER }}"\n'
                  '        copied_modules=""\n'
                  '        echo skipped\n'
                  '    - name: Next\n')
        code = prepare.action_script(action, "Apply Other Patches")
        self.assertIn('KERNEL_VERSION="6.12"', code)
        self.assertNotIn("skipped", code)


if __name__ == "__main__":
    unittest.main()
