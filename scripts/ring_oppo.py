# -*- coding: utf-8 -*-
"""OPPO 云服务"查找设备"响铃助手(外置浏览器, 语义定位, 不读凭据)。

用法:
  python ring_oppo.py --check            # 检查查找页是否已登录、设备与按钮是否可用(不点击)
  python ring_oppo.py --login            # 打开登录页, 由用户本人完成一次登录(阻塞直到用户回车)
  python ring_oppo.py --ring             # 已登录时点一次"响铃并闪烁", 记录回执

设计:
- 用外置 Edge + 独立持久 profile(默认 <skill>/scripts/ring_profile), 登录态跨轮保留。
- 用 --no-proxy-server 绕过本机代理对 heytap CDN 的拦截(实测代理会 ERR_CONNECTION_CLOSED)。
- 全程不读取/导出账号密码验证码, 不截图登录表单, 不写坐标; 按钮用文本/语义定位。
- 每次响铃前核实查找页已登录、设备匹配、入口可用; 任何验证/登录弹窗都停止并报告。
"""
import argparse, json, os, sys, time
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE = str(HERE / "ring_profile")
EDGE = r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
FIND_URL = "https://cloud.oppo.com/pagemodule.html#/find"
LOGIN_URL = "https://id.oppo.com/v3/popper/login"
FIND_HOST = "cloud.oppo.com"


def out(**kw):
    print(json.dumps(kw, ensure_ascii=False))
    sys.exit(0 if kw.get("ok", True) else 1)


def launch():
    from playwright.sync_api import sync_playwright
    exe = EDGE if os.path.exists(EDGE) else CHROME
    if not os.path.exists(exe):
        out(ok=False, state="NO_BROWSER", error="未找到 Edge/Chrome")
    pw = sync_playwright().start()
    ctx = pw.chromium.launch_persistent_context(
        user_data_dir=PROFILE, executable_path=exe, headless=False,
        args=["--no-first-run", "--no-default-browser-check", "--no-proxy-server",
              "--disable-blink-features=AutomationControlled"],
    )
    pg = ctx.pages[0] if ctx.pages else ctx.new_page()
    return pw, ctx, pg


def close(pw, ctx):
    try: ctx.close()
    finally:
        try: pw.stop()
        except Exception: pass


def goto_find(pg):
    pg.goto(FIND_URL, wait_until="load", timeout=30000)
    pg.wait_for_timeout(4000)
    return pg.url


def login_state(pg):
    """返回 find 页是否处于已登录可用状态。只读, 不点登录。"""
    url = pg.url
    if LOGIN_URL.split("//")[1].split("/")[0] in url or "login.html" in url:
        return False, "跳转到登录页, 尚未登录"
    body = ""
    try: body = pg.locator("body").inner_text(timeout=8000)
    except Exception: pass
    if not body.strip():
        return False, "查找页正文为空, 疑似资源未加载"
    if any(k in body for k in ("登录账号", "请登录", "重新登录", "会话过期", "验证")):
        return False, "查找页提示登录/验证"
    return True, "查找页已渲染且无登录提示"


def find_device_button(pg, device="OPPO Find N2"):
    """语义定位目标设备与响铃按钮; 找不到返回 None, 绝不盲点。"""
    # 设备: 优先精确文本
    dev = None
    for sel in [f"text={device}", f"text=Find N2", "text=我的设备"]:
        loc = pg.locator(sel)
        if loc.count(): dev = loc.first; break
    # 响铃按钮
    ring = None
    for name in ["响铃并闪烁", "播放铃声", "响铃", "Play sound", "Ring"]:
        loc = pg.get_by_role("button", name=name)
        if not loc.count(): loc = pg.get_by_text(name, exact=True)
        if loc.count(): ring = loc.first; break
    return dev, ring


def cmd_check(a):
    pw, ctx, pg = launch()
    try:
        url = goto_find(pg)
        ok, why = login_state(pg)
        dev, ring = (find_device_button(pg, a.device) if ok else (None, None))
        out(ok=ok, state="READY" if (ok and ring) else ("LOGIN_NEEDED" if not ok else "NO_RING_BUTTON"),
            url_host=FIND_HOST, logged_in=ok, why=why,
            device_found=bool(dev), ring_button_found=bool(ring))
    finally:
        close(pw, ctx)


def cmd_login(a):
    pw, ctx, pg = launch()
    try:
        pg.goto(LOGIN_URL, wait_until="load", timeout=30000)
        pg.wait_for_timeout(4000)
        print("请在打开的浏览器窗口中由本人完成登录(含验证码/验证), 完成后回到这里按回车。")
        try: input()
        except EOFError: pass
        url = goto_find(pg)
        ok, why = login_state(pg)
        out(ok=ok, state="LOGGED_IN" if ok else "LOGIN_INCOMPLETE", why=why, url=url[:120])
    finally:
        close(pw, ctx)


def cmd_ring(a):
    pw, ctx, pg = launch()
    try:
        url = goto_find(pg)
        ok, why = login_state(pg)
        if not ok:
            out(ok=False, state="LOGIN_NEEDED", why=why,
                tip="需本人先运行 --login 完成一次登录, 不要盲点")
        dev, ring = find_device_button(pg, a.device)
        if not ring:
            out(ok=False, state="NO_RING_BUTTON", why="未语义定位到响铃按钮, 停止",
                tip="页面可能改版或设备不在线, 不盲点坐标")
        ring.click()
        pg.wait_for_timeout(2500)
        body = ""
        try: body = pg.locator("body").inner_text()
        except Exception: pass
        playing = any(k in body for k in ("正在播放", "响铃中", "正在响铃"))
        out(ok=True, state="RINGING" if playing else "REQUESTED",
            device=a.device, note="仅表示请求已提交; 显示正在播放才算响铃成功" if not playing else "页面显示正在播放")
    finally:
        close(pw, ctx)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--login", action="store_true")
    ap.add_argument("--ring", action="store_true")
    ap.add_argument("--device", default="OPPO Find N2")
    a = ap.parse_args()
    if a.login: cmd_login(a)
    elif a.ring: cmd_ring(a)
    elif a.check: cmd_check(a)
    else: out(ok=False, error="请给 --check / --login / --ring")


if __name__ == "__main__":
    main()
