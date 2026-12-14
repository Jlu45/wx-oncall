# -*- coding: utf-8 -*-
"""watch_daemon: 给没有 CronCreate 工具的 agent(Codex CLI / Claude Code 等)用的值守调度器。

它不读微信、不做判断——只做三件事:
  1. 读 watch_state.json 的 next_due 做随机门控(到点才唤醒 agent);
  2. 每次循环刷新 last_beat(心跳看门狗, agent 或用户回来时可发现调度器已死);
  3. 到点时用一次性 CLI 调用 agent, 把 poll_prompt 交给它执行一轮检查, 然后等它返回。

用法(先说"开始监控"生成 watch_state.json, 再在**另一个终端**跑):
  python watch_daemon.py --agent codex          # 自动探测 codex / claude / codebuddy
  python watch_daemon.py --agent claude --dry-run
  python watch_daemon.py --cmd "myagent -p %PROMPT%"   # 自定义命令模板

按 Ctrl+C 停止调度器(state.active 不变; 用户回来说"我回来了"由 agent 置 false 并汇总)。
"""
import argparse, datetime, json, os, re, shlex, subprocess, sys, time

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(D)
STATE = os.path.join(D, "watch_state.json")
PROMPT_FILE = os.path.join(ROOT, "references", "poll_prompt.md")
LOG = os.path.join(D, "watch_daemon.log")
WXT = os.path.join(D, "wxtool.py")

# 命令模板(token 列表, 避免 Windows 路径反斜杠被 shlex 吃掉): %PROMPT% = 轮询 prompt, %SKILL% = skill 根目录。
# 按你的 CLI 版本用 --cmd 覆盖(该字符串用 posix=False 解析, 保留反斜杠)。
PRESETS = {
    "codex": ["codex", "exec", "--skip-git-repo-check", "--full-auto", "--cd", "%SKILL%", "%PROMPT%"],
    "claude": ["claude", "-p", "%PROMPT%", "--cwd", "%SKILL%", "--allowedTools", "Bash,Read,Write,Edit,Glob,Grep,ToolSearch,DeferExecuteTool"],
    "codebuddy": ["codebuddy", "-p", "%PROMPT%"],
}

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

def detect():
    for k in ("codex", "claude", "codebuddy"):
        try:
            subprocess.run([k, "--help"], capture_output=True, timeout=8)
            return k
        except FileNotFoundError: pass
        except Exception: return k
    return None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--agent", choices=list(PRESETS) + ["auto"], default="auto")
    ap.add_argument("--cmd", help="覆盖命令模板, 含 %%PROMPT%% 与 %%SKILL%% 占位符")
    ap.add_argument("--prompt-file", default=PROMPT_FILE)
    ap.add_argument("--poll", type=int, default=30, help="未到点时每隔多少秒检查一次停止/时钟(默认30)")
    ap.add_argument("--cooldown", type=int, default=60, help="两次 agent 调用之间最小间隔秒(默认60)")
    ap.add_argument("--quiet", metavar="HH:MM-HH:MM", help="免打扰时段, 例如 23:00-07:00(仅跳过检查, 不结束值守)")
    ap.add_argument("--max-hours", type=float, default=12, help="最长运行小时数兜底(默认12)")
    ap.add_argument("--dry-run", action="store_true", help="只打印将执行的命令, 不调用 agent")
    a = ap.parse_args()

    agent = a.agent
    if agent == "auto":
        agent = detect()
        if not agent:
            if a.cmd: agent = "custom"
            else: log("未检测到 codex/claude/codebuddy CLI; 请用 --cmd 指定命令模板"); return 2
    template = a.cmd or PRESETS[agent]
    if isinstance(template, str):
        # 自定义命令串: posix=False 保留 Windows 路径反斜杠; 去掉 token 外层引号
        argv = shlex.split(template, posix=False)
        argv = [t[1:-1] if len(t) > 1 and t[0] in "\"'" and t[-1] == t[0] else t for t in argv]
    else:
        argv = list(template)
    if "%PROMPT%" not in argv: log("命令模板必须含 %PROMPT% 占位符"); return 2

    try: prompt = open(a.prompt_file, encoding="utf-8").read()
    except Exception as e: log(f"读取 prompt 失败: {e}"); return 2
    prompt = prompt.replace("<skill-dir>", ROOT)
    argv = [ROOT if t == "%SKILL%" else prompt if t == "%PROMPT%" else t for t in argv]
    shown_cmd = " ".join(PRESETS[agent]) if not a.cmd else a.cmd

    st = read_state()
    if not st.get("active"):
        log("watch_state.json 未处于 active=true; 请先说'开始监控'再启动调度器"); return 2
    lb = st.get("last_beat")
    if lb and time.time() - lb > 900: log(f"警告: 上次心跳距今 {int(time.time()-lb)}s, 调度器可能曾中断")

    end_at = time.time() + a.max_hours * 3600
    log(f"值守调度启动: agent={agent}, 免打扰={a.quiet or '无'}, 最长={a.max_hours}h")
    log(f"agent 命令: {shown_cmd}")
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
            log(f"到点, 唤醒 agent 执行一轮检查 (job={st.get('job_id','-')})")
            try:
                t0 = time.time()
                r = subprocess.run(argv, cwd=ROOT, timeout=1800)
                log(f"agent 返回 code={r.returncode}, 用时 {int(time.time()-t0)}s")
            except subprocess.TimeoutExpired:
                log("agent 超时(>30min), 本轮跳过")
            except Exception as e:
                log(f"agent 调用失败: {e}")
            last_call = time.time()
            beat()
        else:
            log(f"达到最长运行 {a.max_hours}h, 调度器退出(state.active 仍为 true, 用户回来喊停即可)")
    except KeyboardInterrupt:
        log("收到 Ctrl+C, 调度器停止(state.active 未改; 用户回来说'我回来了'由 agent 置 false 并汇总)")
    return 0

if __name__ == "__main__":
    sys.exit(main())
