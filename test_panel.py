import unittest
from unittest.mock import patch, Mock
from PIL import Image
from match_gate import Gate, matches
import panel


class Tests(unittest.TestCase):
    def test_menu_once_then_rearm(self):
        g = Gate(("game", 1920, 1080), [])
        self.assertEqual(g.decide(True, False), "wait")
        self.assertEqual(g.decide(True, False), "click")
        g.locked = True
        self.assertEqual(g.decide(True, False), "wait")
        for flags in [(False, False), (True, True), (False, True)]:
            self.assertEqual(g.decide(*flags), "wait")
        self.assertEqual(g.decide(False, True), "play")
        self.assertEqual(g.decide(True, False), "wait")
        self.assertEqual(g.decide(True, False), "click")

    def test_wrong_window(self):
        g = Gate(("game", 1920, 1080), [])
        with patch("match_gate.window", return_value=(None, None, None)):
            self.assertEqual(g.read(), "focus")
            self.assertFalse(g.click())

    def test_images(self):
        a = Image.new("RGB", (96, 28), "white")
        self.assertTrue(matches(a, a))
        self.assertFalse(matches(a, Image.new("RGB", (96, 28))))

    def test_worker(self):
        w = panel.Worker()
        w.minutes = 0
        w.keys = [6, 7, 8, 9]
        w.commands.put(panel.START)
        with patch.dict("sys.modules", {"vgamepad": Mock()}), patch("panel.Controller") as c:
            w.cycle()
            c.return_value.cycle.assert_called_once()
            w.commands.put(panel.PAUSE)
            w.cycle()
            self.assertEqual(w.session.state, "Paused")
            w.commands.put(panel.RESUME)
            w.cycle()
            w.commands.put(panel.STOP)
            w.cycle()
            self.assertIsNone(w.pad)
            self.assertEqual(w.session.state, "Ready")
