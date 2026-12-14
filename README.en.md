# wx-oncall — WeChat on-call skill for AI agents

> Step away from your PC (nap, ball game, meeting) and let an AI agent watch Windows WeChat for you. When something truly important arrives, it triggers your phone's **system-level ring** to wake you up.

A **generic AI-agent skill** — it does not assume any particular agent, CLI, or desktop app. The agent inspects its own capabilities and adapts; the skill only defines interfaces and constraints.

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success)

## What it does

- **Read-only**: `wxtool.py` only screenshots the window, scrolls the conversation list, and clicks conversations — it never types or sends messages.
- **Vision, not OCR**: the agent reads screenshots and judges importance by *content*, not by sender identity.
- **Graded alerts**: `urgent` → browser automation clicks your phone vendor's "Find device → Ring" button (rings even when silenced, ~2 min); other levels only appear in the final summary.
- **Low-frequency, randomized**: 5–8 minute randomized checks, daily cap, and idle detection (no interaction while you're using the PC).

## Quick start

```powershell
pip install pywin32 pillow numpy
git clone https://github.com/Jlu45/wx-oncall.git
# place the folder in your agent's skills directory, or just hand SKILL.md to the agent
```

Requirements: Windows 10/11, WeChat 4.x (logged in, not minimized, PC must not sleep), Python 3.10+, and one browser-automation capability (computer-use / Playwright / Selenium / browser-use).

Then tell the agent: **"Initialize WeChat on-call"**. It will ask your phone brand, log you into the vendor's cloud "Find device" page (you type credentials manually), test the WeChat screenshot, and scan the conversation list to propose a focus list.

Start with **"Start monitoring"**; stop with **"I'm back"** (you get a graded Chinese summary).

## Scheduling (agent decides)

The agent cannot stay resident by itself; something must wake it. **How is up to the agent** — no binding to any specific agent/CLI/tool:

- Built-in scheduler / planned tasks → use it as the heartbeat; prompt = `references/poll_prompt.md`.
- Desktop hooks / automation / OS task scheduler → trigger one check round your own way.
- Background script OK → optional generic helper `watch_daemon.py` does only `next_due` gating + `last_beat` heartbeat + runs **your** `--cmd`:
  ```powershell
  python "<skill-dir>/scripts/watch_daemon.py" --cmd "your agent invocation %PROMPT%"
  # --dry-run inspect; --quiet 23:00-07:00 DND; %PROMPT% = poll prompt, %SKILL% = skill dir
  ```
- Long-lived session → wait on `next_due` yourself.

The generic interface is always just: `watch_state.json` + `wxtool.py state/config` + `poll_prompt.md`.

## Commands (agent-facing, JSON output)

| Command | Purpose |
|---|---|
| `doctor` | one-shot self-check (DPI, window, screenshot, badges, config, shots dir) |
| `status` | window / idle / daily cap / heartbeat freshness |
| `check` | cheap change detection (list hash + red dots) |
| `sweep --pages 4 --step 3` | scroll whole list, take one screenshot per page |
| `shot --region list\|chat\|full` | single screenshot (returns `offset` for click conversion) |
| `click --x X --y Y` | click list area / sidebar only |
| `config --show\|--add\|--remove\|--policy` | adjust judgment policy |
| `state --show\|--init\|--stop\|--beat\|--next-due N\|--add-event JSON` | atomic watch state |
| `calibrate` / `purge` | layout calibration / delete all screenshots |

## Privacy & data flow

- Screenshots and state/config files are local and git-ignored.
- ⚠️ **Agent vision means screenshots are sent to your agent's model provider.** Do not use on sensitive chats unless you accept that; use `ignore_groups` to mask them.
- No credentials are stored in files. Ringing only clicks a cloud button — no chat content is uploaded.

## Limitations

Windows WeChat 4.x only; layout depends on the default window (use `calibrate` after resizing); the PC must not sleep or lock; vision can misjudge — don't rely on this as the sole guard for critical matters.

## License

MIT. Personal use on your own account, via simulated human viewing only — no database decryption, no key extraction, no process hooking, no auto-sending.
