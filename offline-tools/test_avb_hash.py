import hashlib
import struct
import tempfile
import unittest
from pathlib import Path

from check_avb_hash import hash_descriptor, matches


class HashDescriptorTests(unittest.TestCase):
    def test_hash_comparison(self):
        payload, salt, name = b'example dtbo', b'salt', b'dtbo'
        expected = hashlib.sha256(salt + payload).digest()
        descriptor = bytearray(132 + len(name + salt + expected))
        descriptor.extend(b'\0' * (-len(descriptor) % 8))
        struct.pack_into('>QQQ', descriptor, 0, 2, len(descriptor) - 16, len(payload))
        descriptor[24:30] = b'sha256'
        struct.pack_into('>IIII', descriptor, 56, len(name), len(salt), len(expected), 0)
        descriptor[132:132 + len(name + salt + expected)] = name + salt + expected
        header = bytearray(256)
        header[:4] = b'AVB0'
        struct.pack_into('>Q', header, 104, len(descriptor))
        parsed = hash_descriptor(header + descriptor, 'dtbo')
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / 'image'
            path.write_bytes(payload)
            self.assertTrue(matches(path, parsed))
            path.write_bytes(payload + b'ignored padding')
            self.assertTrue(matches(path, parsed))
            path.write_bytes(b'changed')
            self.assertFalse(matches(path, parsed))

    def test_invalid_header(self):
        with self.assertRaises(ValueError):
            hash_descriptor(b'not vbmeta', 'dtbo')


if __name__ == '__main__':
    unittest.main()
