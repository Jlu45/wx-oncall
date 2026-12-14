# wx-oncall — WeChat on-call skill for AI agents

> Step away from your PC (nap, ball game, meeting) and let an AI agent watch Windows WeChat for you. When something truly important arrives, your phone rings at system level to wake you.

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success) [中文](README.md)

## Features

- **Generic skill**: not tied to any agent, CLI or desktop app; the agent adapts scheduling itself.
- **Read-only**: only screenshots, scrolls the chat list and opens chats to view; never types or sends.
- **Vision, not OCR**: the agent reads screenshots and judges importance by *content*, not sender.
- **Auto sweep**: cheap change pre-check, then automatic scrolling and per-screen capture to cover off-screen chats.
- **Graded alerts**: `urgent` rings your phone via the vendor's "Find device" cloud service (even when silenced); other levels go into a summary.
- **Low frequency, risk-aware**: randomized intervals, daily cap, yields when you use the PC, stops at security checks.
- **State & self-check**: atomic state/config, heartbeat watchdog, one-command `doctor`, automatic screenshot cleanup.
- **Away summary**: a prioritized summary when you return.

## Requirements

Windows 10/11, Windows WeChat 4.x (logged in), Python 3.10+ (`pip install -r requirements.txt`), an agent with browser automation.

## Usage

1. Put this repo in your agent's skills directory (or have it read `SKILL.md`).
2. Tell the agent to initialize WeChat on-call (cloud login + screenshot test).
3. Say "start monitoring" when leaving, "I'm back" when returning.

See [SKILL.md](SKILL.md) and `references/` for details.

## Privacy & limits

- Screenshots stay local and are auto-purged; config/state files are git-ignored.
- ⚠️ Reading screenshots means their content goes to the agent's model provider; mask sensitive chats in config.
- Ringing only clicks the cloud button; no chat content is sent; credentials are never written to disk.
- Windows WeChat 4.x only; no monitoring while the PC sleeps/locks; vision can misjudge — don't rely on it for critical matters.

## Disclaimer

For personal use on your own account only. It simulates human viewing; no database decryption, key extraction, process hooks or auto-sending. Follow WeChat's terms and local law at your own risk.

## License

MIT