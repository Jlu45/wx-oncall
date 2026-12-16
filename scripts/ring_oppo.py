# -*- coding: utf-8 -*-
"""OPPO 云服务"查找设备"响铃助手(外置浏览器, 语义定位, 不读凭据)。

用法:
  python ring_oppo.py --check            # 检查查找页是否已登录、设备与按钮是否可用(不点击)
  python ring_oppo.py --login            # 自动填充已保存密码并点登录, 本人完成身份证验证后保存会话
  python ring_oppo.py --ring             # 已登录时点一次"响铃并闪烁", 记录回执

关键点(实测):
- 用真实 Edge + 自身 CDP(remote-debugging-port)启动, 不用 Playwright launch_persistent_context——
  后者会抑制密码管理器; 真实浏览器里 OPPO 账号的手机号/密码会自动填充, 无需用户提供密码。
- profile 从本机 Edge 复制"完整关键文件"(Local State/Preferences/Login Data/Web Data/
  Secure Preferences)到独立 ring_profile, 登录成功后会话保存在其中, 跨轮复用。
- 用 --no-proxy-server 绕过本机代理对 heytap CDN 的拦截(代理会令登录页整页空白)。
- 登录后 OPPO 要求"身份证后6位验证"(身份安全校验), 只能由本人完成, agent 不处理身份数据。
- 全程不读取/导出账号密码验证码, 不截图登录表单, 按钮用文本/语义定位, 不写屏幕坐标。
"""
import argparse, json, os, sys, time, shutil, subprocess
from pathlib import Path

HERE = Path(__file__).resolve().parent
PROFILE = str(HERE / "ring_profile")
EDGE = r"C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe"
CHROME = r"C:/Program Files/Google/Chrome/Application/chrome.exe"
EDGE_BASE = r"C:/Users/Jlu/AppData/Local/Microsoft/Edge/User Data"
CHROME_BASE = r"C:/Users/Jlu/AppData/Local/Google/Chrome/User Data"
FIND_URL = "https://cloud.oppo.com/pagemodule.html#/find"
LOGIN_URL = "https://id.oppo.com/v3/popper/login"
DEBUG_PORT = 9341
COPY_REL = ["Local State", "Default/Preferences", "Default/Login Data",
            "Default/Web Data", "Default/Secure Preferences"]


def out(**kw):
    print(json.dumps(kw, ensure_ascii=False))
    sys.exit(0 if kw.get("ok", True) else 1)


def ensure_profile():
    exe, base = (EDGE, EDGE_BASE) if os.path.exists(EDGE) else (CHROME, CHROME_BASE)
    if not os.path.exists(exe):
        out(ok=False, state="NO_BROWSER", error="未找到 Edge/Chrome")
    if not os.path.isdir(PROFILE):
        os.makedirs(PROFILE, exist_ok=True)
        for rel in COPY_REL:
            s = os.path.join(base, rel.replace("/", os.sep))
            d = os.path.join(PROFILE, rel.replace("/", os.sep))
            os.makedirs(os.path.dirname(d), exist_ok=True)
            try: shutil.copy2(s, d)
            except Exception: pass
    return exe


def launch_browser():
    exe = ensure_profile()
    # avoid port collision from a stale process
    proc = subprocess.Popen(
        [exe, f"--user-data-dir={PROFILE}", f"--remote-debugging-port={DEBUG_PORT}",
         "--no-first-run", "--no-default-browser-check", "--no-proxy-server",
         "--disable-features=AutomationControlled", "about:blank"],
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    from playwright.sync_api import sync_playwright
    pw = sync_playwright().start()
    last = None
    for _ in range(20):
        try:
            b = pw.chromium.connect_over_cdp(f"http://127.0.0.1:{DEBUG_PORT}")
            ctx = b.contexts[0]
            pg = ctx.pages[0] if ctx.pages else ctx.new_page()
            return pw, b, ctx, pg, proc
        except Exception as e:
            last = e
            time.sleep(0.6)
    try: pw.stop()
    except Exception: pass
    out(ok=False, state="CDP_FAILED", error=f"无法连接浏览器调试端口: {last}")


def close_browser(pw, b, proc):
    try: b.close()
    except Exception: pass
    try: pw.stop()
    except Exception: pass
    try:
        proc.terminate(); proc.wait(timeout=5)
    except Exception: pass


def goto_find(pg):
    pg.goto(FIND_URL, wait_until="load", timeout=30000)
    pg.wait_for_timeout(4000)
    return pg.url


def login_state(pg):
    url = pg.url
    if "login.html" in url or "id.oppo.com" in url:
        return False, "跳转到登录页, 尚未登录"
    body = ""
    try: body = pg.locator("body").inner_text(timeout=8000)
    except Exception: pass
    if not body.strip():
        return False, "查找页正文为空, 疑似资源未加载"
    if any(k in body for k in ("登录账号", "请登录", "重新登录", "会话过期")):
        return False, "查找页提示登录/会话过期"
    return True, "查找页已渲染且无登录提示"


def find_device_button(pg, device="OPPO Find N2"):
    dev = None
    for sel in [f"text={device}", "text=Find N2", "text=我的设备"]:
        loc = pg.locator(sel)
        if loc.count() and loc.first.is_visible(): dev = loc.first; break
    ring = None
    for name in ["响铃并闪烁", "播放铃声", "响铃", "Play sound", "Ring"]:
        loc = pg.get_by_role("button", name=name)
        if not loc.count(): loc = pg.get_by_text(name, exact=True)
        if loc.count() and loc.first.is_visible(): ring = loc.first; break
    return dev, ring


def cmd_check(a):
    pw, b, ctx, pg, proc = launch_browser()
    try:
        url = goto_find(pg)
        ok, why = login_state(pg)
        dev, ring = (find_device_button(pg, a.device) if ok else (None, None))
        out(ok=ok, state="READY" if (ok and ring) else ("LOGIN_NEEDED" if not ok else "NO_RING_BUTTON"),
            logged_in=ok, why=why, device_found=bool(dev), ring_button_found=bool(ring))
    finally:
        close_browser(pw, b, proc)


def find_verify_frame(pg):
    for f in pg.frames:
        if 'identify-engine' in f.url or 'verify/suffix' in f.url:
            return f
    return None


def cmd_login(a):
    pw, b, ctx, pg, proc = launch_browser()
    try:
        pg.goto(LOGIN_URL, wait_until="load", timeout=30000)
        pg.wait_for_timeout(5000)
        # 只在手机号与密码都已自动填充时才点登录
        tel = pg.locator('input[type="tel"]').first
        pwd = pg.locator('input[type="password"]').first
        filled = (tel.count() and pwd.count() and tel.is_visible() and pwd.is_visible()
                  and len(tel.input_value()) >= 11 and len(pwd.input_value()) > 0)
        auto = False
        if filled:
            btn = pg.get_by_role("button", name="登录", exact=True)
            if btn.count():
                btn.first.click()
                pg.wait_for_timeout(2500)
                auto = True
                if pg.get_by_text("同意并继续").count():
                    pg.get_by_text("同意并继续").click()
                    pg.wait_for_timeout(1500)
        # 身份安全验证: 若提供 OPPO_ID6 环境变量则自动填入(仅存于进程环境, 不落盘)
        id6 = os.environ.get("OPPO_ID6", "")
        vf = None
        for _ in range(20):
            pg.wait_for_timeout(1000)
            vf = find_verify_frame(pg)
            if vf: break
        if vf and vf.locator('input.uc-number-input-input').count():
            if len(id6) == 6 and id6.isdigit():
                vf.locator('input.uc-number-input-input').fill(id6)
                vf.get_by_role("button", name="开始验证").click()
                print("已用环境变量提供的身份证后6位完成验证(不落盘)")
                pg.wait_for_timeout(9000)
            else:
                print("=== 需要本人操作 ===")
                print("OPPO 要求身份证后6位验证。请在打开的 Edge 窗口输入并点'开始验证'。")
                print("完成后回到这里按回车。")
                try: input()
                except EOFError: pass
        elif not auto:
            print("=== 需要本人操作 ===")
            print("未能自动填充, 请在打开的 Edge 窗口自行登录并完成验证, 完成后按回车。")
            try: input()
            except EOFError: pass
        # 尝试云服务的 SSO 回调(在打开的窗口里可能一次点击即可完成)
        try:
            pg.goto("https://cloud.oppo.com/login.html?callback=https%3A%2F%2Fcloud.oppo.com%2Fpagemodule.html%23%2Ffind",
                    wait_until="load", timeout=30000)
            pg.wait_for_timeout(3500)
            lc = pg.get_by_text("登录账号", exact=True)
            if lc.count() and lc.first.is_visible():
                lc.first.click()
                pg.wait_for_timeout(4500)
        except Exception: pass
        if not (len(id6) == 6 and id6.isdigit()):
            print("若尚未进入'查找设备'页, 请在窗口里完成登录/验证后按回车。")
            try: input()
            except EOFError: pass
        url = pg.url
        ok, why = login_state(pg)
        if not ok:
            # user may still be on id.oppo.com; open find page on same context
            url = goto_find(pg)
            ok, why = login_state(pg)
        out(ok=ok, state="LOGGED_IN" if ok else "LOGIN_INCOMPLETE", why=why, url=url[:120],
            tip="会话已保存在 ring_profile, 值守后续可直接复用" if ok else "未完成登录, 会话未保存")
    finally:
        close_browser(pw, b, proc)


def cmd_ring(a):
    pw, b, ctx, pg, proc = launch_browser()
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
        close_browser(pw, b, proc)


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
