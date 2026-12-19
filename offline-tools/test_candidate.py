import unittest

from build_candidate import (commands, osc_on, osc_switch, restore_switch,
                             OSC_ON, OSC_SWITCH, RESTORE_PREFIX, RESTORE_SUFFIX)


class CommandTests(unittest.TestCase):
    def setUp(self):
        self.command = bytes.fromhex('39 00 00 40 00 00 02 fe 00')
        self.on_command = bytes.fromhex('15 01 00 00 00 00 02 fe 00')

    def test_truncated_commands_are_rejected(self):
        for value in (b'\x39', self.command[:-1]):
            with self.assertRaises(ValueError):
                commands(value)

    def test_restore_keeps_final_command(self):
        value = self.command * 3
        self.assertEqual(restore_switch(value), RESTORE_PREFIX + self.command * 2 + RESTORE_SUFFIX + self.command)

    def test_osc_switch_keeps_final_command(self):
        value = self.command * 3
        self.assertEqual(osc_switch(value), self.command * 2 + OSC_SWITCH + self.command)

    def test_osc_on_keeps_final_seven_commands(self):
        value = self.on_command * 10
        self.assertEqual(osc_on(value), self.on_command * 3 + OSC_ON + self.on_command * 7)

    def test_short_sequences_are_rejected(self):
        with self.assertRaises(ValueError):
            restore_switch(self.command)
        with self.assertRaises(ValueError):
            osc_on(self.on_command)


if __name__ == '__main__':
    unittest.main()
