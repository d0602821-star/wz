import unittest
from unittest.mock import Mock, call, patch

import session_control as sc
from controller_gui import Controller


class SessionTests(unittest.TestCase):
    def setUp(self):
        self.keys = []
        self.s = sc.Session(lambda: self.keys.pop(0) if self.keys else None, 60)
        clock = patch.object(sc.time, "monotonic", return_value=0)
        self.now = clock.start()
        self.addCleanup(clock.stop)

    def send(self, key):
        self.keys.append(key)
        self.s.check()

    def test_limit_excludes_pause(self):
        self.send(sc.START)
        self.now.return_value = 15
        self.send(sc.PAUSE)
        self.now.return_value = 300
        self.send(sc.START)
        self.assertEqual(self.s.state, "Paused")
        self.assertEqual(self.s.elapsed(), 15)
        self.send(sc.RESUME)
        self.now.return_value = 345
        self.s.check()
        self.assertEqual(self.s.state, "Time up")

    def test_stop_before_start(self):
        self.send(sc.RESUME)
        self.assertEqual(self.s.state, "Ready")
        self.send(sc.STOP)
        self.send(sc.START)
        self.assertEqual(self.s.state, "Stopped")

    def test_stop_while_paused(self):
        self.send(sc.START)
        self.send(sc.PAUSE)
        self.send(sc.STOP)
        self.assertEqual(self.s.state, "Stopped")

    def test_release_mid_action(self):
        for key in (sc.PAUSE, sc.STOP):
            pad = Mock()
            controller = Controller(pad, "A", self.s.wait)
            self.send(sc.START)
            self.keys.append(key)
            with self.assertRaises(sc.Interrupted):
                controller.run_action(controller.jump_and_move)
            self.assertEqual(pad.method_calls[-4:], [
                call.release_button(button="A"), call.update(), call.reset(), call.update()
            ])
            if key == sc.PAUSE:
                self.send(sc.RESUME)

    def test_unlimited(self):
        self.s.limit = 0
        self.send(sc.START)
        self.now.return_value = 86401
        self.s.check()
        self.assertEqual(self.s.state, "Running")
        self.assertEqual(sc.hms(self.s.elapsed()), "24:00:01")
