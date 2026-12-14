"""Gate Orca's scheduled wakeups without interacting with WeChat."""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

directory = Path(__file__).resolve().parent
try:
    # 每次唤醒都刷新心跳(不碰微信): 被本 precheck 跳过的轮次也要证明调度器还活着,
    # 否则 last_beat 会一直变旧, 值守时误报"心跳曾中断, 可能漏看消息"。
    subprocess.run([sys.executable, str(directory / "wxtool.py"), "state", "--beat"],
                   capture_output=True, text=True, encoding="utf-8", timeout=15)
    state = json.loads((directory / "watch_state.json").read_text(encoding="utf-8"))
    if not state.get("active") or float(state.get("next_due") or 0) > time.time():
        sys.exit(1)
    result = subprocess.run([sys.executable, str(directory / "wxtool.py"), "status"], capture_output=True, text=True, encoding="utf-8", timeout=15)
    status = json.loads(result.stdout)
    if result.returncode != 0 or status.get("idle_s", 0) < 45:
        sys.exit(1)
    lock = directory / "orca_poll.lock"
    try:
        if lock.exists() and time.time() - lock.stat().st_mtime > 900:
            lock.unlink()
        fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        sys.exit(1)
    with os.fdopen(fd, "w", encoding="utf-8") as handle:
        handle.write(str(int(time.time())))
except (OSError, ValueError, TypeError, subprocess.SubprocessError):
    sys.exit(1)
