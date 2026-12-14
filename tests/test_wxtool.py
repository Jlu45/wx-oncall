# -*- coding: utf-8 -*-
"""纯函数单元测试: 不启动微信、不做鼠标操作。运行: python -m unittest discover -s tests"""
import contextlib, io, json, os, sys, tempfile, time, unittest
from types import SimpleNamespace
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

    @patch.object(wx.time, "sleep")
    @patch.object(wx.win32gui, "GetForegroundWindow", return_value=999)
    @patch.object(wx.win32gui, "SetForegroundWindow")
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    def test_focus_failure_stops_before_mouse_input(self, iconic, set_foreground, foreground, sleep):
        with self.assertRaises(SystemExit) as result:
            wx.focus(123)
        self.assertEqual(result.exception.code, 1)

class TestPendingCheck(unittest.TestCase):
    def test_change_remains_pending_until_successful_ack(self):
        state = {"list_hash": "old", "last_sweep_ack": 1000}
        img = Image.new("RGB", (500, 300), (255, 255, 255))
        ImageDraw.Draw(img).rectangle((100, 100, 150, 150), fill=(0, 0, 0))
        def invoke(ack=None):
            output = io.StringIO()
            with contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
                wx.c_check(SimpleNamespace(ack=ack))
            return json.loads(output.getvalue())
        with patch.object(wx, "load", side_effect=lambda: state.copy()), \
             patch.object(wx, "save", side_effect=lambda s: (state.clear(), state.update(s))), \
             patch.object(wx, "find_hwnd", return_value=123), \
             patch.object(wx, "restore_minimized", return_value=False), \
             patch.object(wx, "grab", return_value=img), \
             patch.object(wx, "badges", return_value=[]), \
             patch.object(wx.time, "time", return_value=1100):
            first = invoke(); self.assertEqual(first["state"], "CHANGED")
            retry = invoke(); self.assertEqual(retry["state"], "CHANGED")
            self.assertEqual(invoke("wrong")["state"], "ACK_MISMATCH")
            self.assertEqual(invoke(first["pending_token"])["state"], "ACKNOWLEDGED")
            self.assertEqual(invoke()["state"], "UNCHANGED")

    def test_blank_capture_is_rejected(self):
        self.assertFalse(wx.capture_has_detail(Image.new("RGB", (100, 100), "black")))
        image = Image.new("RGB", (100, 100), "black")
        ImageDraw.Draw(image).rectangle((10, 10, 20, 20), fill="white")
        self.assertTrue(wx.capture_has_detail(image))

def marker_img(v):
    """内容由灰条亮度决定的假列表截图(亮度//24 不同=哈希不同)。"""
    im = Image.new("RGB", (400, 500), "white")
    ImageDraw.Draw(im).rectangle((10, 100, 390, 140), fill=(v, v, v))
    return im

class TestSweep(unittest.TestCase):
    def run_sweep(self, images, pages):
        # c_sweep 先用一次 grab 取列表框, 再进入每屏循环; 前面补一张占位图抵消这次调用
        images = [marker_img(0)] + images
        calls = {"grab": 0, "wheel": 0}
        def fake_grab(h):
            i = min(calls["grab"], len(images) - 1); calls["grab"] += 1
            return images[i]
        def fake_wheel(*args):
            calls["wheel"] += 1
        fake_user32 = SimpleNamespace(mouse_event=fake_wheel)
        output = io.StringIO()
        old_shots = wx.SHOTS
        try:
            with tempfile.TemporaryDirectory() as d:
                wx.SHOTS = d
                with patch.object(wx, "need_window", return_value=123), \
                     patch.object(wx, "guard_interact", return_value={}), \
                     patch.object(wx, "grab", side_effect=fake_grab), \
                     patch.object(wx, "box", return_value=(0, 0, 300, 500)), \
                     patch.object(wx, "focus"), \
                     patch.object(wx, "abs_xy", return_value=(150, 250)), \
                     patch.object(wx, "move_human"), \
                     patch.object(wx, "commit"), \
                     patch.object(wx, "cleanup_shots", return_value=(0, 0)), \
                     patch.object(wx, "user32", fake_user32), \
                     patch.object(wx.time, "sleep"), \
                     contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
                    wx.c_sweep(SimpleNamespace(pages=pages, step=2, force=False))
                return json.loads(output.getvalue()), calls
        finally:
            wx.SHOTS = old_shots

    def test_scans_past_four_screens_to_bottom(self):
        images = [marker_img(10 + i * 35) for i in range(7)]  # 7 个不同屏
        result, calls = self.run_sweep(images, pages=60)
        self.assertEqual(result["pages"], 7)          # 默认不是只看 4 屏
        self.assertTrue(result["reached_bottom"])
        self.assertGreater(calls["grab"], 7)          # 又多读了两屏确认到底

    def test_single_repeated_screen_does_not_stop_early(self):
        images = [marker_img(10), marker_img(10), marker_img(90)]  # 第二屏重复, 第三屏变化
        result, calls = self.run_sweep(images, pages=60)
        self.assertEqual(result["pages"], 2)          # 重复的没存, 变化的新存一屏
        self.assertTrue(result["reached_bottom"])

    def test_release_removes_lock_and_marker(self):
        with tempfile.TemporaryDirectory() as d:
            for name in ("orca_poll.lock", "orca_sweep_pending"):
                open(os.path.join(d, name), "w").close()
            output = io.StringIO()
            with patch.object(wx, "D", d), contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
                wx.c_release(SimpleNamespace())
            result = json.loads(output.getvalue())
            self.assertEqual(set(result["removed"]), {"orca_poll.lock", "orca_sweep_pending"})
            self.assertFalse(os.path.exists(os.path.join(d, "orca_poll.lock")))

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
