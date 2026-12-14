# -*- coding: utf-8 -*-
"""watch_daemon: 可选的通用值守调度辅助(完全不绑定任何 agent / CLI / 桌面应用)。

本 skill 不假设你用的是哪个 agent、是 CLI 还是桌面端、有没有 cron。
调度方式一律由 agent 自检后自行决定:内置的定时任务/计划能力、系统计划任务、
桌面端 hooks/自动化、后台脚本循环、或在会话里自己按节奏工作,都可以。

watch_daemon.py 只是其中一种可选的通用实现,它只做三件事:
  1. 读 watch_state.json 的 next_due 做门控(到点才执行);
  2. 每轮刷新 last_beat(心跳看门狗);
  3. 到点执行【你通过 --cmd 提供的命令】,把轮询 prompt 交给它跑一轮,然后等它返回。

它不认识任何具体 agent,不读微信,不做判断。--cmd 由使用者/agent 按自己的调用方式给出:
  python watch_daemon.py --cmd "你的调用命令 %PROMPT%"     # %PROMPT%=轮询 prompt, %SKILL%=skill 目录
  python watch_daemon.py --cmd "..." --dry-run            # 先看会执行什么
若 agent 用自己的调度机制(如内置定时器),本脚本可完全不用——通用接口只有:
  状态文件 watch_state.json + wxtool.py state/config 命令 + references/poll_prompt.md。

按 Ctrl+C 停止(state.active 不变; 用户回来说"我回来了"由 agent 置 false 并汇总)。
"""
import argparse, datetime, json, os, re, shlex, subprocess, sys, time

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(D)
STATE = os.path.join(D, "watch_state.json")
PROMPT_FILE = os.path.join(ROOT, "references", "poll_prompt.md")
LOG = os.path.join(D, "watch_daemon.log")
WXT = os.path.join(D, "wxtool.py")

def log(msg):
    line = f"[{datetime.datetime.now():%F %T}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f: f.write(line + "\n")

def read_state():
    try: return json.load(open(STATE, encoding="utf-8"))
    except Exception: return {}

def beat():
    """通过 wxtool 原子刷新 last_beat。"""
    try: subprocess.run([sys.executable, WXT, "state", "--beat"], cwd=D, capture_output=True, timeout=30)
    except Exception as e: log(f"心跳写入失败: {e}")

def hhmm_to_min(s):
    m = re.fullmatch(r"(\d{1,2}):(\d{2})", s or "")
    return int(m.group(1)) * 60 + int(m.group(2)) if m else None

def in_quiet(quiet):
    if not quiet: return False
    a, b = quiet.split("-", 1) if "-" in quiet else (quiet, quiet)
    start, end = hhmm_to_min(a), hhmm_to_min(b)
    if start is None or end is None: return False
    now = datetime.datetime.now(); cur = now.hour * 60 + now.minute
    return (cur >= start and cur < end) if start <= end else (cur >= start or cur < end)

def main():
    ap = argparse.ArgumentParser(description="通用值守调度辅助: 门控 + 心跳 + 执行你提供的 --cmd")
    ap.add_argument("--cmd", required=True, help="到点时执行的命令模板, 须含 %%PROMPT%%(轮询 prompt); 可含 %%SKILL%%(skill 目录)。怎么调用 agent 由你决定")
    ap.add_argument("--prompt-file", default=PROMPT_FILE)
    ap.add_argument("--poll", type=int, default=30, help="未到点时每隔多少秒检查一次停止/时钟(默认30)")
    ap.add_argument("--cooldown", type=int, default=60, help="两次调用之间最小间隔秒(默认60)")
    ap.add_argument("--quiet", metavar="HH:MM-HH:MM", help="免打扰时段, 例如 23:00-07:00(仅跳过检查, 不结束值守)")
    ap.add_argument("--max-hours", type=float, default=12, help="最长运行小时数兜底(默认12)")
    ap.add_argument("--dry-run", action="store_true", help="只打印将执行的命令, 不实际执行")
    a = ap.parse_args()

    # posix=False 保留 Windows 路径反斜杠; 去掉 token 外层引号
    argv = shlex.split(a.cmd, posix=False)
    argv = [t[1:-1] if len(t) > 1 and t[0] in "\"'" and t[-1] == t[0] else t for t in argv]
    if "%PROMPT%" not in argv: log("命令模板必须含 %PROMPT% 占位符"); return 2

    try: prompt = open(a.prompt_file, encoding="utf-8").read()
    except Exception as e: log(f"读取 prompt 失败: {e}"); return 2
    prompt = prompt.replace("<skill-dir>", ROOT)
    argv = [ROOT if t == "%SKILL%" else prompt if t == "%PROMPT%" else t for t in argv]

    st = read_state()
    if not st.get("active"):
        log("watch_state.json 未处于 active=true; 请先说'开始监控'再启动调度器"); return 2
    lb = st.get("last_beat")
    if lb and time.time() - lb > 900: log(f"警告: 上次心跳距今 {int(time.time()-lb)}s, 调度可能曾中断")

    end_at = time.time() + a.max_hours * 3600
    log(f"值守调度启动: 免打扰={a.quiet or '无'}, 最长={a.max_hours}h")
    log(f"执行命令(由使用者提供): {a.cmd}")
    if a.dry_run:
        log("dry-run: " + " ".join(shlex.quote(x) for x in argv[:6]) + " ..."); return 0

    last_call = 0
    try:
        while time.time() < end_at:
            st = read_state()
            if not st.get("active"):
                log("检测到 active=false(用户已喊停), 调度器退出"); break
            beat()
            if in_quiet(a.quiet):
                time.sleep(a.poll); continue
            due = st.get("next_due", 0) or 0
            now = time.time()
            if now < due or now - last_call < a.cooldown:
                time.sleep(min(a.poll, max(1, int(min(due - now, a.poll)))))
                continue
            log(f"到点, 执行一轮检查 (job={st.get('job_id','-')})")
            try:
                t0 = time.time()
                r = subprocess.run(argv, cwd=ROOT, timeout=1800)
                log(f"命令返回 code={r.returncode}, 用时 {int(time.time()-t0)}s")
            except subprocess.TimeoutExpired:
                log("命令超时(>30min), 本轮跳过")
            except Exception as e:
                log(f"命令执行失败: {e}")
            last_call = time.time()
            beat()
        else:
            log(f"达到最长运行 {a.max_hours}h, 调度器退出(state.active 仍为 true, 用户回来喊停即可)")
    except KeyboardInterrupt:
        log("收到 Ctrl+C, 调度器停止(state.active 未改; 用户回来说'我回来了'由 agent 置 false 并汇总)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
