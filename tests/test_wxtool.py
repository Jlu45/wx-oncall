# -*- coding: utf-8 -*-
"""纯函数单元测试: 不启动微信、不做鼠标操作。运行: python -m unittest discover -s tests"""
import contextlib, io, json, os, sys, tempfile, threading, time, unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
import wxtool as wx
import orca_precheck as pre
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

class UnlockedCase(unittest.TestCase):
    def setUp(self):
        desktop = patch.object(wx, "desktop_state", return_value="unlocked")
        desktop.start()
        self.addCleanup(desktop.stop)

class TestNavigation(UnlockedCase):
    def test_sidebar_requires_green_icon_and_separate_red_badge(self):
        img = Image.new("RGB", (500, 600), "white")
        d = ImageDraw.Draw(img)
        d.ellipse((51, 122, 69, 140), fill=(250,81,81))
        self.assertEqual(wx.sidebar_state(img), (False, True))
        d.rectangle((39,134,52,146), fill=(0,195,117))
        self.assertEqual(wx.sidebar_state(img), (True, True))

    def test_background_wheel_stops_on_focus(self):
        with patch.object(wx, "win32gui") as gui, contextlib.redirect_stdout(io.StringIO()):
            gui.GetForegroundWindow.return_value = 4
            with self.assertRaises(SystemExit):
                wx.background_wheel(4, 30, 100, -2)
            gui.PostMessage.assert_not_called()

    def test_partial_ack_not_full(self):
        data={"pending_hash":"a","last_sweep_ack":12}
        with patch.object(wx,"load",return_value=data), patch.object(wx,"save"), contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            wx.c_check(SimpleNamespace(ack="a",partial=True))
        self.assertEqual(data["last_sweep_ack"],12)
        self.assertGreater(data["last_scan_ack"],12)
        self.assertNotIn("pending_hash",data)

    def test_cycle_or_stalled(self):
        for values,expected in [([1,2,3,1,2],"CYCLE"),([1,1,1],"STALLED")]:
            with tempfile.TemporaryDirectory() as d, patch.object(wx,"SHOTS",d), patch.object(wx,"need_window",return_value=1), patch.object(wx,"guard_interact"), patch.object(wx,"try_focus",return_value=True), patch.object(wx,"commit"), patch.object(wx,"jump_unread"), patch.object(wx,"sidebar_state",return_value=(True,True)), patch.object(wx,"grab",return_value=Image.new("RGB",(500,600))), patch.object(wx,"_list_hash",side_effect=values), patch.object(wx,"win32gui") as gui, patch.object(wx,"abs_xy",return_value=(225,405)), patch.object(wx.time,"sleep"), contextlib.redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit):
                gui.GetForegroundWindow.return_value=1
                gui.IsIconic.return_value=False
                wx.c_unread(None)
            self.assertEqual(json.loads(buf.getvalue())["state"],expected)

class TestDesktopPreview(unittest.TestCase):
    def test_locked_ack_denied(self):
        with patch.object(wx,"desktop_state",return_value="locked"), patch.object(wx,"save") as save, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            wx.c_check(SimpleNamespace(ack="a"))
        save.assert_not_called()

    def test_unknown_desktop_no_focus(self):
        with patch.object(wx,"desktop_state",return_value="unknown"), patch.object(wx,"win32gui") as gui, contextlib.redirect_stdout(io.StringIO()), self.assertRaises(SystemExit):
            wx.focus(7)
        gui.SetForegroundWindow.assert_not_called()

    def test_focus_blocked_routes_to_preview(self):
        with patch.object(wx,"desktop_state",return_value="unlocked"), patch.object(wx,"try_focus",return_value=False), patch.object(wx,"need_window",return_value=7), patch.object(wx,"guard_interact",return_value={}), patch.object(wx,"preview_list") as preview:
            wx.c_unread(None)
        preview.assert_called_once_with(7, {}, "unlocked")

    def run_preview(self, offsets, unlock=False):
        def frame(y):
            img = Image.new("RGB",(500,810),"white")
            d = ImageDraw.Draw(img)
            d.rectangle((39,134,52,146),fill=(0,195,117))
            for i in range(-5,9):
                top = 100 + i*80 + y
                d.rectangle((98,top,140,top+40),fill=(90+i*12,80,90))
            return img
        with contextlib.ExitStack() as stack:
            def mock(name, **opts):
                return stack.enter_context(patch.object(wx,name,**opts))
            mock("desktop_state",side_effect=["locked","locked","unlocked"] if unlock else None,return_value="locked")
            mock("idle_seconds",return_value=120)
            mock("find_hwnd",return_value=7)
            mock("need_window",return_value=7)
            mock("try_focus",side_effect=AssertionError)
            mock("jump_unread",side_effect=AssertionError)
            mock("guard_interact",return_value={"pending_hash":"waiting"})
            gui=mock("win32gui")
            gui.GetForegroundWindow.return_value=8
            gui.IsIconic.return_value=False
            mock("commit")
            save=mock("save")
            mock("grab",side_effect=[frame(y) for y in offsets])
            wheel=mock("post_list_wheel")
            stack.enter_context(patch.object(wx.time,"sleep"))
            stack.enter_context(patch.object(wx,"SHOTS",stack.enter_context(tempfile.TemporaryDirectory())))
            with contextlib.redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit):
                wx.c_unread(None)
            if save.called:
                self.assertEqual(save.call_args.args[0]["pending_hash"],"waiting")
            return json.loads(buf.getvalue()), [c.args[-1] for c in wheel.call_args_list]

    def test_partial_scroll_returns_exact_distance(self):
        result, deltas = self.run_preview([0,300,470,300,0])
        self.assertEqual(deltas,[480,480,-272,-480])
        self.assertTrue(result["returned_to_start"])
        self.assertFalse(result["ack_allowed"])
        self.assertEqual(result["state"],"PREVIEW_ONLY")

    def test_frozen_capture_not_success(self):
        result, _ = self.run_preview([0,0,0])
        self.assertEqual(result["state"],"NO_SCROLL_PROOF")
        self.assertFalse(result["ok"])

    def test_unlock_stops_wheel(self):
        result, deltas = self.run_preview([0],unlock=True)
        self.assertEqual(result["state"],"INPUT_INTERRUPTED")
        self.assertEqual(deltas,[])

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

class TestRestore(UnlockedCase):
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


class TestBackgroundClick(unittest.TestCase):
    @patch.object(wx.time, "sleep")
    @patch.object(wx.win32gui, "PostMessage")
    @patch.object(wx.win32gui, "GetForegroundWindow", return_value=999999)
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    def test_post_click_sends_down_up_on_locked_background(self, iconic, foreground, post, sleep):
        wx.post_click(123, 200, 430)
        msgs = [call.args[1] for call in post.call_args_list]
        self.assertEqual(msgs, [wx.win32con.WM_LBUTTONDOWN, wx.win32con.WM_LBUTTONUP])

    @patch.object(wx, "post_click")
    @patch.object(wx, "guard_interact", return_value={"count": 0, "last": 0, "day": __import__("datetime").date.today().isoformat()})
    @patch.object(wx, "grab")
    @patch.object(wx, "find_hwnd", return_value=123)
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    @patch.object(wx, "desktop_state", return_value="locked")
    def test_click_bg_allows_list_and_clicks(self, desktop, iconic, find, grab, guard, click):
        img = Image.new("RGB", (500, 300), "white")
        grab.return_value = img
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            wx.c_click_bg(SimpleNamespace(x=150, y=120))
        click.assert_called_once_with(123, 150, 120)

    @patch.object(wx, "post_click")
    @patch.object(wx, "guard_interact", return_value={})
    @patch.object(wx, "grab")
    @patch.object(wx, "find_hwnd", return_value=123)
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    @patch.object(wx, "desktop_state", return_value="locked")
    def test_click_bg_rejects_chat_area(self, desktop, iconic, find, grab, guard, click):
        grab.return_value = Image.new("RGB", (500, 300), "white")
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            wx.c_click_bg(SimpleNamespace(x=400, y=200))  # x>=385 list_box right edge -> chat area
        click.assert_not_called()


class TestBackgroundRestoreOnLock(unittest.TestCase):
    @patch.object(wx, "focus")
    @patch.object(wx, "require_unlocked")
    @patch.object(wx.time, "sleep")
    @patch.object(wx, "guard_interact")
    @patch.object(wx, "idle_seconds", return_value=600)
    @patch.object(wx.win32gui, "ShowWindow")
    @patch.object(wx.win32gui, "IsIconic", side_effect=[True, False])
    def test_restores_in_background_without_foreground(self, iconic, show, idle, guard, sleep, require, focus):
        self.assertTrue(wx.restore_background(123))
        show.assert_called_once_with(123, wx.win32con.SW_RESTORE)
        guard.assert_called_once()
        require.assert_not_called()
        focus.assert_not_called()

    @patch.object(wx, "restore_background", return_value=True)
    @patch.object(wx, "restore_minimized")
    @patch.object(wx, "badges", return_value=[])
    @patch.object(wx, "grab")
    @patch.object(wx, "find_hwnd", return_value=123)
    @patch.object(wx.win32gui, "IsIconic", return_value=True)
    @patch.object(wx, "desktop_state", return_value="locked")
    @patch.object(wx, "load", side_effect=lambda: {})
    @patch.object(wx, "save")
    def test_check_background_restores_when_locked_and_minimized(self, save, load, desktop, iconic, find, grab, badges, rm, rbg):
        img = Image.new("RGB", (500, 300), "white")
        grab.return_value = img
        buf = io.StringIO()
        with contextlib.redirect_stdout(buf), self.assertRaises(SystemExit):
            wx.c_check(SimpleNamespace(ack=None))
        rbg.assert_called_once_with(123)
        rm.assert_not_called()
        self.assertIn("CHANGED", buf.getvalue())

    @patch.object(wx, "restore_background", return_value=True)
    @patch.object(wx, "preview_list")
    @patch.object(wx, "guard_interact", return_value={})
    @patch.object(wx, "find_hwnd", return_value=123)
    @patch.object(wx.win32gui, "IsIconic", return_value=True)
    @patch.object(wx, "desktop_state", return_value="locked")
    def test_preview_background_restores_when_locked_and_minimized(self, desktop, iconic, find, guard, preview, rbg):
        wx.c_preview(SimpleNamespace())
        rbg.assert_called_once_with(123)
        preview.assert_called_once()

    @patch.object(wx.time, "sleep")
    @patch.object(wx.win32gui, "GetForegroundWindow", return_value=999)
    @patch.object(wx.win32gui, "SetForegroundWindow")
    @patch.object(wx.win32gui, "IsIconic", return_value=False)
    def test_focus_failure_stops_before_mouse_input(self, iconic, set_foreground, foreground, sleep):
        with self.assertRaises(SystemExit) as result:
            wx.focus(123)
        self.assertEqual(result.exception.code, 1)

class TestPendingCheck(UnlockedCase):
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
    def run_sweep(self, images, pages, stabilizations=None):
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
                     patch.object(wx, "verify_pointer"), patch.object(wx, "move_human"), \
                     patch.object(wx, "commit"), \
                     patch.object(wx, "cleanup_shots", return_value=(0, 0)), \
                     patch.object(wx, "_stabilize_edge", side_effect=stabilizations or [(True, 0), (True, 0)]), \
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

    def test_page_budget_exhaustion_is_not_reported_as_bottom(self):
        images = [marker_img(10 + i * 35) for i in range(6)]
        result, _ = self.run_sweep(images, pages=3)
        self.assertFalse(result["reached_bottom"])
        self.assertIn("增大 --pages", result["tip"])

    def test_unconfirmed_top_stops_before_scan(self):
        result, calls = self.run_sweep([], pages=60, stabilizations=[(False, 60)])
        self.assertFalse(result["ok"])
        self.assertEqual(result["state"], "SWEEP_TOP_UNREACHED")
        self.assertFalse(result["reached_bottom"])
        self.assertEqual(calls["grab"], 1)            # 只有取列表框的那次, 没有开始截图

    def test_top_search_covers_more_than_fifteen_scrolls(self):
        pos = {"index": 25, "scrolls": 0}
        def read():
            return pos["index"]
        def scroll():
            pos["scrolls"] += 1
            if pos["index"] > 0:
                pos["index"] -= 1
        reached, probes = wx._stabilize_edge(read, scroll, 35)
        self.assertTrue(reached)
        self.assertGreater(pos["scrolls"], 15)
        self.assertEqual(probes, 28)

    def test_edge_search_reports_budget_exhaustion(self):
        counter = {"value": 0}
        def read():
            counter["value"] += 1
            return counter["value"]
        reached, probes = wx._stabilize_edge(read, lambda: None, 5)
        self.assertFalse(reached)
        self.assertEqual(probes, 5)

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

    def test_release_reports_undeleted_file(self):
        with tempfile.TemporaryDirectory() as d:
            open(os.path.join(d, "orca_poll.lock"), "w").close()
            output = io.StringIO()
            with patch.object(wx, "D", d), patch.object(wx.os, "remove", side_effect=PermissionError("locked")), \
                 contextlib.redirect_stdout(output), self.assertRaises(SystemExit):
                wx.c_release(SimpleNamespace())
            result = json.loads(output.getvalue())
            self.assertFalse(result["ok"])
            self.assertEqual(result["failed"][0]["name"], "orca_poll.lock")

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

    def test_cross_process_lock_prevents_lost_updates(self):
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "shared.json")
            wx.atomic_dump(p, {"count": 0})
            def worker():
                for _ in range(30):
                    with wx.file_lock(p):
                        data = wx.load(p)
                        time.sleep(0.001)
                        wx.atomic_dump(p, {"count": data["count"] + 1})
            threads = [threading.Thread(target=worker) for _ in range(2)]
            for thread in threads: thread.start()
            for thread in threads: thread.join()
            self.assertEqual(wx.load(p)["count"], 60)

class TestOrcaPrecheck(unittest.TestCase):
    def test_eligible_run_preserves_old_heartbeat_and_takes_lock(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            (directory / "watch_state.json").write_text(json.dumps({"active": True, "next_due": 99}), encoding="utf-8")
            status = SimpleNamespace(returncode=0, stdout='{"idle_s": 90}')
            with patch.object(pre, "directory", directory), patch.object(pre, "beat") as beat, \
                 patch.object(pre.time, "time", return_value=100), patch.object(pre.subprocess, "run", return_value=status):
                pre.main()                              # 放行时正常返回, 不抛 SystemExit
            beat.assert_not_called()
            self.assertEqual((directory / "orca_poll.lock").read_text(encoding="utf-8"), "100")

    def test_future_due_run_refreshes_heartbeat_and_skips(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            (directory / "watch_state.json").write_text(json.dumps({"active": True, "next_due": 101}), encoding="utf-8")
            with patch.object(pre, "directory", directory), patch.object(pre, "beat") as beat, \
                 patch.object(pre.time, "time", return_value=100):
                with self.assertRaises(SystemExit) as result:
                    pre.main()
            self.assertEqual(result.exception.code, 1)
            beat.assert_called_once()

    def test_active_user_skip_refreshes_heartbeat(self):
        with tempfile.TemporaryDirectory() as d:
            directory = Path(d)
            (directory / "watch_state.json").write_text(json.dumps({"active": True, "next_due": 0}), encoding="utf-8")
            status = SimpleNamespace(returncode=0, stdout='{"idle_s": 3}')
            with patch.object(pre, "directory", directory), patch.object(pre, "beat") as beat, \
                 patch.object(pre.time, "time", return_value=100), patch.object(pre.subprocess, "run", return_value=status):
                with self.assertRaises(SystemExit) as result:
                    pre.main()
            self.assertEqual(result.exception.code, 1)
            beat.assert_called_once()
            self.assertFalse((directory / "orca_poll.lock").exists())

class TestCleanup(unittest.TestCase):
    def test_long_sweep_survives_until_next_cleanup(self):
        with tempfile.TemporaryDirectory() as directory, patch.object(wx, "SHOTS", directory):
            paths = {os.path.join(directory, f"{i}.png") for i in range(55)}
            for path in paths:
                Path(path).touch()
            self.assertEqual(wx.cleanup_shots(paths), (0, 55))
            self.assertTrue(all(map(os.path.exists, paths)))
            self.assertEqual(wx.cleanup_shots(), (15, 40))

    def test_pointer_interruption(self):
        with patch.object(wx, "win32gui") as gui, contextlib.redirect_stdout(io.StringIO()):
            gui.GetForegroundWindow.return_value = 1
            gui.GetCursorPos.return_value = (5, 6)
            wx.verify_pointer(1, 5, 6)
            with self.assertRaises(SystemExit):
                wx.verify_pointer(1, 6, 6)
            with self.assertRaises(SystemExit):
                wx.verify_pointer(2, 5, 6)

    def test_heartbeat_cannot_mask_missing_scan(self):
        with patch.object(wx, "find_hwnd", return_value=None), patch.object(wx, "idle_seconds", return_value=0), patch.object(wx, "load", return_value={}), patch.object(wx, "load_watch", return_value={"last_beat": time.time()}), contextlib.redirect_stdout(io.StringIO()) as buf, self.assertRaises(SystemExit):
            wx.c_status(None)
        result = json.loads(buf.getvalue())
        self.assertFalse(result["beat_stale"])
        self.assertTrue(result["sweep_due"])
        self.assertIsNone(result["last_sweep_age_s"])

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
