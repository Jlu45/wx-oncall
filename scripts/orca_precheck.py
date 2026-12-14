"""Gate Orca's scheduled wakeups without interacting with WeChat.

被跳过的分钟唤醒会刷新调度心跳; 真正放行时不先刷新, 这样若调度刚从中断恢复,
值守 agent 仍能看到旧的 last_beat 并如实提示可能漏看。
"""
import json
import os
import subprocess
import sys
import time
from pathlib import Path

directory = Path(__file__).resolve().parent

def beat():
    subprocess.run([sys.executable, str(directory / "wxtool.py"), "state", "--beat"],
                   capture_output=True, text=True, encoding="utf-8", timeout=15)

def main():
    try:
        state = json.loads((directory / "watch_state.json").read_text(encoding="utf-8"))
        if not state.get("active"):
            sys.exit(1)
        if float(state.get("next_due") or 0) > time.time():
            beat()
            sys.exit(1)

        result = subprocess.run([sys.executable, str(directory / "wxtool.py"), "status"],
                                capture_output=True, text=True, encoding="utf-8", timeout=15)
        status = json.loads(result.stdout)
        if result.returncode != 0 or status.get("idle_s", 0) < 45:
            beat()
            sys.exit(1)

        # 正在运行的轮次独占锁; 锁有上限, 防止崩溃后永久卡死。
        lock = directory / "orca_poll.lock"
        try:
            if lock.exists() and time.time() - lock.stat().st_mtime > 1800:
                lock.unlink()
            fd = os.open(str(lock), os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            beat()
            sys.exit(1)
        with os.fdopen(fd, "w", encoding="utf-8") as handle:
            handle.write(str(int(time.time())))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        sys.exit(1)

if __name__ == "__main__":
    main()
