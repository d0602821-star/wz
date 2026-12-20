import sys
import unittest
from unittest.mock import Mock, call, patch

import controller_gui as app


class ControllerTests(unittest.TestCase):
    def setUp(self):
        self.pad = Mock()
        self.c = app.Controller(self.pad, "A")
        timer = patch.object(app.time, "sleep")
        self.sleep = timer.start()
        self.addCleanup(timer.stop)

    def test_start(self):
        with patch("builtins.input", side_effect=["", "0", "abc", "1"]) as read:
            app.wait_for_start()
            self.assertEqual(read.call_count, 4)

    def test_target_then_neutral(self):
        self.c.look(-32768, 32767, 2)
        self.assertEqual(self.pad.method_calls, [
            call.right_joystick(x_value=-16384, y_value=16384), call.update(),
            call.right_joystick(x_value=-32768, y_value=32767), call.update(),
            call.right_joystick(x_value=0, y_value=0), call.update(),
        ])

    def test_invalid_input(self):
        for args in [(0, 0, 0), (0, 0, -1), (0, 0, 1.5), (32768, 0), (0, -32769)]:
            with self.assertRaises(ValueError):
                self.c.look(*args)
        self.assertFalse(self.pad.method_calls)

    def test_jump(self):
        self.c.run_action(self.c.jump_and_move)
        self.sleep.assert_called_once_with(0.08)
        self.assertEqual(self.pad.method_calls[1:], [
            call.update(), call.press_button(button="A"), call.update(),
            call.release_button(button="A"), call.update(), call.reset(), call.update()
        ])

    def test_interrupt(self):
        self.sleep.side_effect = KeyboardInterrupt
        with self.assertRaises(KeyboardInterrupt):
            self.c.run_action(lambda: self.c.shoot(0.2))
        self.assertEqual(self.pad.method_calls[-4:], [
            call.right_trigger(value=0), call.update(), call.reset(), call.update()
        ])

    def test_device_error(self):
        self.pad.update.side_effect = [OSError("device"), None]
        with self.assertRaises(OSError):
            self.c.run_action(self.c.move)
        self.assertEqual(self.pad.method_calls[-2:], [call.reset(), call.update()])

    def test_actions(self):
        with patch.object(app.random, "random", return_value=0):
            for action in (self.c.natural_movement_sequence, self.c.tactical_movement,
                           self.c.combat_sequence, self.c.human_like_scan):
                self.c.run_action(action)
                self.assertEqual(self.pad.method_calls[-2:], [call.reset(), call.update()])
                self.pad.reset_mock()

    def test_stop_during_pause(self):
        vg = Mock()
        vg.VX360Gamepad.return_value = self.pad

        def stop_in_pause(seconds):
            if seconds != app.STEP_SECONDS:
                self.assertEqual(self.pad.method_calls[-2:], [call.reset(), call.update()])
                raise KeyboardInterrupt

        self.sleep.side_effect = stop_in_pause
        with patch.dict(sys.modules, {"vgamepad": vg}), patch("builtins.input", return_value="1"), \
                patch.object(app.random, "choice", side_effect=lambda actions: actions[-1]):
            self.assertEqual(app.main(), 0)
        self.assertEqual(self.pad.reset.call_count, 2)


if __name__ == "__main__":
    unittest.main()
