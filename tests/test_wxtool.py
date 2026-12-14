# -*- coding: utf-8 -*-
"""纯函数单元测试: 不启动微信、不做鼠标操作。运行: python -m unittest discover -s tests"""
import json, os, sys, tempfile, time, unittest
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import wxtool as wx
from PIL import Image, ImageDraw

def dot_image(bg, dot):
    img = Image.new("RGB", (500, 300), bg)
    ImageDraw.Draw(img).ellipse((112, 92, 128, 108), fill=dot)  # 中心 (120,100), 红点落在默认 list_box 内
    return img

class TestBadges(unittest.TestCase):
    def test_light_theme_red_dot(self):
        found = wx.badges(dot_image((255, 255, 255), (230, 50, 50)))
        self.assertEqual(len(found), 1, found)
        self.assertAlmostEqual(found[0]["y"], 100, delta=6)

    def test_dark_theme_red_dot(self):
        found = wx.badges(dot_image((20, 20, 20), (235, 70, 70)))
        self.assertEqual(len(found), 1, found)

    def test_no_red_dot(self):
        img = Image.new("RGB", (500, 300), (255, 255, 255))
        ImageDraw.Draw(img).ellipse((112, 92, 128, 108), fill=(80, 160, 80))
        self.assertEqual(wx.badges(img), [])

    def test_gray_dotdotdot_not_detected(self):
        # 免打扰灰点: 红通道不占优, 不应被当成红点
        self.assertEqual(wx.badges(dot_image((255, 255, 255), (150, 150, 150))), [])

class TestBox(unittest.TestCase):
    def test_in_box(self):
        b = (84, 90, 385, 300)
        self.assertTrue(wx.in_box(120, 100, b))
        self.assertFalse(wx.in_box(500, 100, b))
        self.assertFalse(wx.in_box(120, 50, b))

    def test_box_expands_none(self):
        img = Image.new("RGB", (500, 300))
        x0, y0, x1, y1 = wx.box(img, "list")
        self.assertEqual((x0, y0, x1, y1), (84, 90, 385, 300))

class TestRestore(unittest.TestCase):
    @patch.object(wx, "focus")
    @patch.object(wx.time, "sleep")
    @patch.object(wx, "guard_interact")
    @patch.object(wx, "idle_seconds", return_value=60)
    @patch.object(wx.win32gui, "ShowWindow")
    @patch.object(wx.win32gui, "IsIconic", side_effect=[True, False])
    def test_restores_minimized_window_when_idle(self, iconic, show, idle, guard, sleep, focus):
        self.assertTrue(wx.restore_minimized(123))
        show.assert_called_once_with(123, wx.win32con.SW_RESTORE)
        guard.assert_called_once()
        focus.assert_called_once_with(123)

    @patch.object(wx, "idle_seconds", return_value=3)
    @patch.object(wx.win32gui, "ShowWindow")
    @patch.object(wx.win32gui, "IsIconic", return_value=True)
    def test_does_not_restore_while_user_is_active(self, iconic, show, idle):
        with self.assertRaises(SystemExit) as result:
            wx.restore_minimized(123)
        self.assertEqual(result.exception.code, 1)
        show.assert_not_called()

    @patch.object(wx.time, "sleep")
    @patch.object(wx, "guard_interact")
    @patch.object(wx, "idle_seconds", return_value=60)
    @patch.object(wx.win32gui, "ShowWindow")
    @patch.object(wx.win32gui, "IsIconic", return_value=True)
    def test_failed_restore_reports_failure(self, iconic, show, idle, guard, sleep):
        with self.assertRaises(SystemExit) as result:
            wx.restore_minimized(123)
        self.assertEqual(result.exception.code, 1)

    @patch.object(wx.time, "sleep")
    @patch.object(wx.win32gui, "GetForegroundWindow", return_value=999)
    @patch.object(wx.win32gui, "SetForegroundWindow")
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    def test_focus_failure_stops_before_mouse_input(self, iconic, set_foreground, foreground, sleep):
        with self.assertRaises(SystemExit) as result:
            wx.focus(123)
        self.assertEqual(result.exception.code, 1)

class TestAtomicIO(unittest.TestCase):
    def test_roundtrip_and_no_tmp_left(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "state.json")
            wx.atomic_dump(p, {"events": [{"name": "测试", "kind": "urgent"}]})
            with open(p, encoding="utf-8") as f: data = json.load(f)
            self.assertEqual(data["events"][0]["kind"], "urgent")
            self.assertFalse(os.path.exists(p + ".tmp"))

    def test_load_missing_returns_empty(self):
        self.assertEqual(wx.load(os.path.join(tempfile.gettempdir(), "no_such_wx_state.json")), {})

class TestCleanup(unittest.TestCase):
    def test_removes_old_and_excess(self):
        old_shots, old_keep = wx.SHOTS, wx.CFG["shots_keep"]
        try:
            with tempfile.TemporaryDirectory() as d:
                wx.SHOTS = d; wx.CFG["shots_keep"] = 1
                for name, age in (("old.png", 2 * 86400), ("new.png", 0)):
                    p = os.path.join(d, name)
                    with open(p, "w") as f: f.write("x")
                    os.utime(p, (time.time() - age, time.time() - age))
                removed, left = wx.cleanup_shots()
                self.assertEqual(left, 1)
                self.assertTrue(os.path.exists(os.path.join(d, "new.png")))
                self.assertFalse(os.path.exists(os.path.join(d, "old.png")))
                self.assertEqual(removed, 1)
        finally:
            wx.SHOTS, wx.CFG["shots_keep"] = old_shots, old_keep

if __name__ == "__main__":
    unittest.main()
