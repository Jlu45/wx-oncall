# wx-oncall — WeChat on-call skill for AI agents

> Step away from your PC (sleeping in, playing ball, going out, or any moment you can't keep an eye on WeChat) and let an AI agent watch Windows WeChat for you. When something truly important arrives — your boss, manager, advisor, partner, parents, or an urgent matter — your phone (or watch, earbuds, any connected device) rings at system level to alert you.

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success) [中文](README.md)

## Features

- **Read-only**: only screenshots, scrolls the chat list and opens chats to view; never types or sends.
- **Importance judgment (relationship × content)**: the agent reads screenshots and judges importance by combining *who* sent it with *what was said* — neither sender identity alone nor a single line of text. Thresholds can be adjusted at any time.
- **Auto sweep**: cheap change pre-check, then automatic scrolling and per-screen capture to cover off-screen chats.
- **Graded alerts**: `urgent` rings your phone (or watch, earbuds, any connected device) via the vendor's "Find device" cloud service (even when silenced); other levels are only logged, never ring.
- **Low frequency, risk-aware**: randomized intervals, daily cap, yields when you use the PC, stops at security checks.
- **State & self-check**: atomic state/config, heartbeat watchdog, one-command `doctor`, automatic screenshot cleanup.
- **Reply ideas**: for messages that involve you (@mentions, direct questions), the agent drafts suitable replies and hands them to you on return; you decide whether to send.

## How importance is judged

Core principle: **identity decides *whether to look*, content decides *whether to alert*** — both dimensions matter; relying on either alone causes misjudgments.

**Dimension 1 · Sender relationship**: messages from key contacts (boss, manager, advisor, partner, parents, …) enter the watch scope by default, but "important person" does not mean "this message is urgent" — their chit-chat, stickers and photo shares usually don't alert. Conversely, an infrequent contact sending a clear, urgent matter aimed at you must still be recognized.

**Dimension 2 · Message content**: check each message for ① direct address to you (@mention, name, a private question), ② time sensitivity (plans, deadlines, meetings, pickups, "you there?"), ③ a request or question needing your action, ④ urgency wording ("asap", "now", "something happened"). List previews are truncated, so open the chat to read the body before grading — never grade on the preview alone.

| Relationship × Content | Aimed at you / time-sensitive / needs your action | Not urgent (chit-chat, stickers, notices, ads) |
|---|---|---|
| Key contact | urgent / important → ring to alert | logged only, or reply draft without ringing |
| Other contact | urgent / important → ring to alert | noise → ignored |

Group messages are ignored by default unless `@me`/`@all` or the group is on the watch list — and the group and content still decide the grade per the table above.

## How it works

```mermaid
flowchart LR
    A[Scheduler wakes up] --> B{Time to check?}
    B -- No --> A
    B -- Yes --> C[wxtool check<br/>cheap change detection]
    C -- No change --> A
    C -- Changed --> D[sweep screenshots + agent reads<br/>relationship × content grading]
    D --> E[Open chat, read body, finalize grade]
    E -- urgent --> F[Browser rings cloud device to alert you]
    E -- needs a reply --> G[Log event + draft reply]
    E -- other --> H[Log event only]
    F --> A
    G --> A
    H --> A
```

Say "I'm back" → stop scheduling → receive messages that involved you and their reply drafts.

## Requirements

Windows 10/11, Windows WeChat 4.x (logged in), Python 3.10+ (`pip install -r requirements.txt`), an agent with browser automation.

## Usage

1. Put this repo in your agent's skills directory.
2. Say anything like "start WeChat watch" when leaving; the skill triggers automatically and runs first-time setup if it hasn't been done.
3. Say "I'm back" to stop and receive reply drafts.

See [SKILL.md](SKILL.md) and `references/` for details.

## Privacy & limits

- Screenshots stay local and are auto-purged; config/state files are git-ignored.
- ⚠️ Reading screenshots means their content goes to the agent's model provider; mask sensitive chats in config.
- Ringing only clicks the cloud button; no chat content is sent; credentials are never written to disk.
- Windows WeChat 4.x only; no monitoring while the PC sleeps/locks; judgment can misjudge — don't rely on it for critical matters.

## Disclaimer

For personal use on your own account only. It simulates human viewing; no database decryption, key extraction, process hooks or auto-sending. Follow WeChat's terms and local law at your own risk.

## License

MIT