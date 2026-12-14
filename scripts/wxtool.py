# -*- coding: utf-8 -*-
"""wxtool: 给通用 agent(Codex 等)用的 Windows 微信"眼和手"命令行工具。
agent 自己看截图、自己判断；本工具只负责: 截图、廉价变化检测、受限的滚动/点击、响铃、限流。
所有坐标均为【微信窗口内相对坐标】(与 shot 输出的截图像素一致)。
安全护栏: 永不输入文字/按键; 点击只允许会话列表区和左侧栏; 有间隔/每日上限/用户空闲检查。
"""
import argparse, ctypes, ctypes.wintypes as wt, datetime, hashlib, json, os, random, sys, threading, time
import win32gui, win32ui, win32con, winsound
from PIL import Image
import numpy as np

# 关键：声明 DPI aware，否则 PrintWindow 按 150% 缩放截窗口，导致右侧内容被截断、坐标错位
try: ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass

D = os.path.dirname(os.path.abspath(__file__))
SHOTS = os.path.join(D, "shots"); os.makedirs(SHOTS, exist_ok=True)
STATE = os.path.join(D, "wxtool_state.json")
CFG = dict(daily_cap=60, min_gap_s=15, idle_required_s=45,
           list_box=(84, 90, 385, None),      # x0,y0,x1,y1(None=窗口底), 会话列表
           sidebar_box=(0, 90, 84, None))     # 左侧图标栏
CFG.update(json.load(open(os.path.join(D, "wxtool_config.json"), encoding="utf-8")) if os.path.exists(os.path.join(D, "wxtool_config.json")) else {})
user32 = ctypes.windll.user32

def out(**k): print(json.dumps(k, ensure_ascii=False)); sys.exit(0 if k.get("ok", True) else 1)
def load():
    try: return json.load(open(STATE, encoding="utf-8"))
    except Exception: return {}
def save(s): json.dump(s, open(STATE, "w", encoding="utf-8"), ensure_ascii=False)

def find_hwnd():
    """只认微信主窗口(Qt 类, 标题'微信'); 排除内置浏览器窗口(Chrome_WidgetWin_0)"""
    r = []
    win32gui.EnumWindows(lambda h, _: r.append(h) if win32gui.GetWindowText(h) == "微信" and win32gui.GetClassName(h).startswith("Qt") else None, None)
    return r[0] if r else None

def need_window(allow_min=False):
    h = find_hwnd()
    if not h: out(ok=False, error="找不到微信窗口")
    if win32gui.IsIconic(h) and not allow_min: out(ok=False, error="微信窗口已最小化, 请先 restore 或让用户打开")
    return h

def grab(h):
    l, t, r, b = win32gui.GetWindowRect(h); w, hh = r - l, b - t
    hdc = win32gui.GetWindowDC(h); m = win32ui.CreateDCFromHandle(hdc); s = m.CreateCompatibleDC()
    bmp = win32ui.CreateBitmap(); bmp.CreateCompatibleBitmap(m, w, hh); s.SelectObject(bmp)
    user32.PrintWindow(h, s.GetSafeHdc(), 2)
    i = bmp.GetInfo()
    img = Image.frombuffer('RGB', (i['bmWidth'], i['bmHeight']), bmp.GetBitmapBits(True), 'raw', 'BGRX', 0, 1)
    s.DeleteDC(); m.DeleteDC(); win32gui.ReleaseDC(h, hdc); win32gui.DeleteObject(bmp.GetHandle())
    return img

def box(img, name):
    x0, y0, x1, y1 = CFG[name + "_box"]
    return (x0, y0, x1 or img.width, y1 or img.height)

def idle_seconds():
    class LII(ctypes.Structure): _fields_ = [("cb", wt.UINT), ("t", wt.DWORD)]
    li = LII(); li.cb = ctypes.sizeof(li); user32.GetLastInputInfo(ctypes.byref(li))
    return (ctypes.windll.kernel32.GetTickCount() - li.t) / 1000.0

def badges(img):
    """检测会话列表里的红点(未读角标)与红色小圆, 返回各红点中心 y(窗口相对)"""
    x0, y0, x1, y1 = box(img, "list")
    a = np.array(img.crop((x0, y0, x1, y1))).astype(int)
    red = (a[..., 0] > 220) & (a[..., 1] < 110) & (a[..., 2] < 110)
    ys, xs = np.nonzero(red)
    if len(ys) < 12: return []
    ys_sorted = np.sort(np.unique(ys)); groups, cur = [], [ys_sorted[0]]
    for y in ys_sorted[1:]:
        if y - cur[-1] > 6: groups.append(cur); cur = []
        cur.append(y)
    groups.append(cur)
    res = []
    for g in groups:
        m = (ys >= g[0]) & (ys <= g[-1])
        if 30 <= m.sum() <= 800: res.append(dict(x=int(xs[m].mean()) + x0, y=int((g[0] + g[-1]) / 2) + y0, px=int(m.sum())))
    return res

# ---------------- 限流/护栏 ----------------
def guard_interact(force=False):
    s = load(); today = str(datetime.date.today())
    if s.get("day") != today: s.update(day=today, count=0)
    if s["count"] >= CFG["daily_cap"]: out(ok=False, error=f"已达每日交互上限 {CFG['daily_cap']}")
    gap = time.time() - s.get("last", 0)
    if gap < CFG["min_gap_s"]: out(ok=False, error=f"交互过于频繁, 请 {CFG['min_gap_s'] - gap:.0f}s 后再试", retry_after=int(CFG['min_gap_s'] - gap) + 1)
    idle = idle_seconds()
    if not force and idle < CFG["idle_required_s"]: out(ok=False, error=f"用户正在使用电脑(空闲{idle:.0f}s<{CFG['idle_required_s']}s), 暂不操作", idle=int(idle))
    return s

def commit(s): s["count"] += 1; s["last"] = time.time(); save(s)

def in_box(x, y, b): return b[0] <= x < b[2] and b[1] <= y < b[3]

def abs_xy(h, x, y):
    l, t, _, _ = win32gui.GetWindowRect(h); return l + x, t + y

def focus(h):
    if win32gui.IsIconic(h): win32gui.ShowWindow(h, win32con.SW_RESTORE)
    try: win32gui.SetForegroundWindow(h)
    except Exception: pass
    time.sleep(0.4)

def move_human(x, y):
    p = wt.POINT(); user32.GetCursorPos(ctypes.byref(p)); sx, sy = p.x, p.y
    n = random.randint(12, 22)
    for i in range(1, n + 1):
        k = i / n; k = k * k * (3 - 2 * k)
        user32.SetCursorPos(int(sx + (x - sx) * k + random.uniform(-2, 2) * (1 - k)), int(sy + (y - sy) * k + random.uniform(-2, 2) * (1 - k)))
        time.sleep(random.uniform(0.008, 0.02))
    user32.SetCursorPos(x, y); time.sleep(random.uniform(0.08, 0.2))

# ---------------- 命令 ----------------
def c_shot(a):
    h = need_window(); img = grab(h)
    if a.region != "full": img = img.crop(box(img, a.region)) if a.region in ("list",) else img
    if a.region == "chat": img = img.crop((385, 0, img.width, img.height))
    p = os.path.join(SHOTS, f"{datetime.datetime.now():%H%M%S}_{a.region}.png"); img.save(p)
    for f in sorted(os.listdir(SHOTS))[:-40]: os.remove(os.path.join(SHOTS, f))   # 只保留最近40张
    out(path=p, size=img.size, window_rect=win32gui.GetWindowRect(h), note="坐标为窗口相对; list/chat 裁剪图的坐标需加上裁剪偏移(list:+84,+90; chat:+385,+0)")

def c_check(a):
    """廉价变化检测: 不需要 agent 看图。list 区域哈希 + 红点。"""
    h = find_hwnd()
    if not h: out(ok=False, state="NO_WINDOW", error="找不到微信窗口")
    if win32gui.IsIconic(h): out(ok=False, state="MINIMIZED", error="微信窗口最小化, 无法读取; 请提醒用户或 restore")
    img = grab(h); bd = badges(img)
    sm = img.crop(box(img, "list")).convert("L").resize((75, 150))
    arr = np.array(sm) // 24            # 量化, 抗抗锯齿抖动
    hs = hashlib.md5(arr.tobytes()).hexdigest()
    s = load(); old = s.get("list_hash"); s["list_hash"] = hs; save(s)
    out(state="CHANGED" if old != hs else "UNCHANGED", first=old is None, badges=bd, badge_count=len(bd),
        hint="CHANGED 或 badge_count>0 时请调用 shot --region list 让 agent 看图")

def c_restore(a):
    h = need_window(allow_min=True)
    if win32gui.IsIconic(h): win32gui.ShowWindow(h, win32con.SW_RESTORE)
    out(restored=True)

def c_sweep(a):
    """自动滑遍整个会话列表并逐屏截图(纯视觉, 不用 OCR):
    先滚到顶 -> 每屏存一张 list 截图 -> 向下滚 -> 到底停 -> 滚回顶。
    返回 shots 路径列表, 由 agent 用读图能力逐张识别有哪些会话/红点/@。"""
    h = need_window(); s = guard_interact(force=a.force)
    b = box(grab(h), "list"); x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    focus(h); ax, ay = abs_xy(h, x, y); move_human(ax, ay)
    def wheel(d):
        user32.mouse_event(0x0800, 0, 0, (120 if d == "up" else -120), 0)
    for _ in range(15): wheel("up"); time.sleep(0.1)   # 先回到列表顶部
    time.sleep(0.35)
    shots, prev = [], None
    for i in range(a.pages):
        img = grab(h); crop = img.crop(box(img, "list"))
        p = os.path.join(SHOTS, f"sweep_{datetime.datetime.now():%H%M%S}_{i:02d}.png")
        crop.save(p); shots.append(p)
        sm = np.array(crop.convert("L").resize((75, 150))) // 24   # 量化, 抗抖动
        hs = hashlib.md5(sm.tobytes()).hexdigest()
        if prev is not None and hs == prev: break                  # 内容不再变化=到底
        prev = hs
        for _ in range(a.step): wheel("down"); time.sleep(0.1)
        time.sleep(0.3)
    for _ in range(15): wheel("up"); time.sleep(0.1)   # 看完滚回顶部
    commit(s)
    out(ok=True, state="SWEEP", shots=shots, pages=len(shots),
        tip="agent 逐张读图(视觉), 不要用 OCR; 列表已回到顶部")

def c_scroll(a):
    h = need_window(); s = guard_interact()
    b = box(grab(h), "list"); x, y = (b[0] + b[2]) // 2, (b[1] + b[3]) // 2
    focus(h); ax, ay = abs_xy(h, x, y); move_human(ax, ay)
    for _ in range(a.n):
        user32.mouse_event(0x0800, 0, 0, (120 if a.dir == "up" else -120), 0); time.sleep(random.uniform(0.15, 0.4))
    commit(s); out(scrolled=a.dir, n=a.n, tip="滚动后请 shot --region list 重新看图")

def c_click(a):
    h = need_window(); img = grab(h)
    if not (in_box(a.x, a.y, box(img, "list")) or in_box(a.x, a.y, box(img, "sidebar"))):
        out(ok=False, error="拒绝: 只允许点击会话列表区(84..385)或左侧栏; 聊天区/输入框禁止点击")
    s = guard_interact(); focus(h)
    ax, ay = abs_xy(h, a.x + random.randint(-3, 3), a.y + random.randint(-2, 2)); move_human(ax, ay)
    user32.mouse_event(0x0002, 0, 0, 0, 0); time.sleep(random.uniform(0.05, 0.12)); user32.mouse_event(0x0004, 0, 0, 0, 0)
    commit(s); out(clicked=[a.x, a.y], tip="点击后请 shot 查看聊天内容; 看完请点'文件传输助手'或其他无关会话以避免长期停留在导师会话")

_stop = threading.Event()
def c_alarm(a):
    ack = os.path.join(D, "ack"); 
    if os.path.exists(ack): os.remove(ack)
    end = time.time() + a.seconds
    open(os.path.join(D, "alarm.log"), "a", encoding="utf-8").write(f"{datetime.datetime.now():%F %T} {a.msg}\n")
    while time.time() < end and not os.path.exists(ack):
        winsound.Beep(1500, 350); winsound.Beep(1000, 350); time.sleep(0.4)
    out(alarm="done", acked=os.path.exists(ack), msg=a.msg)

def c_sleep(a):
    t = random.uniform(a.min, a.max); time.sleep(t); out(slept=round(t, 1))

def c_status(a):
    h = find_hwnd(); s = load()
    out(window=bool(h), minimized=bool(h and win32gui.IsIconic(h)), idle_s=int(idle_seconds()), today_interactions=s.get("count", 0) if s.get("day") == str(datetime.date.today()) else 0, cap=CFG["daily_cap"])

# ---------------- 判读策略配置(可随时调整) ----------------
WATCH_CFG = os.path.join(D, "watch_config.json")
def load_watch_cfg():
    try: return json.load(open(WATCH_CFG, encoding="utf-8"))
    except Exception: return dict(focus_people=[], focus_groups=[], ignore_groups=[], at_groups=[], group_policy="at_only", notes="")

def c_config(a):
    """快捷调整判读策略: 重点人/重点群/忽略群/仅@关注群名单 + 群默认策略。用户可随时说'把X加入重点群'让 agent 调。"""
    c = load_watch_cfg(); lists = ("focus_people", "focus_groups", "ignore_groups", "at_groups")
    if a.show: out(ok=True, config=c, path=WATCH_CFG)
    if a.add:
        key, val = a.add
        if key not in lists: out(ok=False, error=f"未知名单 {key}; 可选 {','.join(lists)}")
        if val not in c[key]: c[key].append(val)
    elif a.remove:
        key, val = a.remove
        if key not in lists: out(ok=False, error=f"未知名单 {key}; 可选 {','.join(lists)}")
        c[key] = [x for x in c[key] if x != val]
    elif a.policy:
        if a.policy not in ("at_only", "all", "none"): out(ok=False, error="policy 只能是 at_only/all/none")
        c["group_policy"] = a.policy
    else:
        out(ok=False, error="请给 --show / --add KEY VAL / --remove KEY VAL / --policy at_only|all|none")
    json.dump(c, open(WATCH_CFG, "w", encoding="utf-8"), ensure_ascii=False, indent=2)
    out(ok=True, config=c, path=WATCH_CFG)

p = argparse.ArgumentParser(prog="wxtool"); sp = p.add_subparsers(dest="cmd", required=True)
x = sp.add_parser("shot"); x.add_argument("--region", choices=["full", "list", "chat"], default="full"); x.set_defaults(f=c_shot)
sp.add_parser("check").set_defaults(f=c_check)
sp.add_parser("restore").set_defaults(f=c_restore)
sp.add_parser("status").set_defaults(f=c_status)
x = sp.add_parser("sweep"); x.add_argument("--pages", type=int, default=4); x.add_argument("--step", type=int, default=3); x.add_argument("--force", action="store_true", help="初始化时跳过空闲护栏(需用户在场同意)"); x.set_defaults(f=c_sweep)
x = sp.add_parser("scroll"); x.add_argument("--dir", choices=["up", "down"], required=True); x.add_argument("--n", type=int, default=3); x.set_defaults(f=c_scroll)
x = sp.add_parser("click"); x.add_argument("--x", type=int, required=True); x.add_argument("--y", type=int, required=True); x.set_defaults(f=c_click)
x = sp.add_parser("alarm"); x.add_argument("--msg", default="微信有情况"); x.add_argument("--seconds", type=int, default=300); x.set_defaults(f=c_alarm)
x = sp.add_parser("sleep"); x.add_argument("--min", type=float, default=30); x.add_argument("--max", type=float, default=75); x.set_defaults(f=c_sleep)
x = sp.add_parser("config"); x.add_argument("--show", action="store_true"); x.add_argument("--add", nargs=2, metavar=("KEY", "VAL")); x.add_argument("--remove", nargs=2, metavar=("KEY", "VAL")); x.add_argument("--policy", choices=["at_only", "all", "none"]); x.set_defaults(f=c_config)
a = p.parse_args(); a.f(a)



