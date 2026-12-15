# wx-oncall — WeChat on-call skill for AI agents

> Step away from your PC (sleeping in, playing ball, going out, or any moment you can't keep an eye on WeChat) and let an AI agent watch Windows WeChat for you. When something truly important arrives — your boss, manager, advisor, partner, parents, or an urgent matter — a supported phone or other device can ring to alert you.

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success) [中文](README.md)

## Features

- **No automatic replies**: captures screenshots, scrolls the chat list and opens chats without typing or sending messages. Opening a chat may clear its unread indicator.
- **Importance judgment (relationship × content)**: the agent reads screenshots and judges importance by combining *who* sent it with *what was said* — neither sender identity alone nor a single line of text. You can ask the agent to adjust how selective its judgments and alerts are at any time.
- **Unread navigation** uses the chat icon to cycle through numbered unread badges and checks nearby chats. Muted groups further down the list may be missed.
- **Graded alerts**: `urgent` can ring a device through a supported vendor's "Find device" service; other levels do not ring. Support and behavior in silent mode depend on the vendor and device.
- **Low frequency, risk-aware**: randomized intervals, daily cap, yields when you use the PC, stops at security checks.
- **State & self-check**: concurrency-safe atomic state writes, heartbeat watchdog, one-command `doctor`, automatic screenshot cleanup.
- **Reply ideas**: for messages that involve you (@mentions, direct questions), the agent drafts suitable replies and hands them to you on return; you decide whether to send.

## How importance is judged

Core principle: **identity decides *whether to look*, content decides *whether to alert*** — both dimensions matter; relying on either alone causes misjudgments.

**Dimension 1 · Sender relationship**: messages from key contacts (boss, manager, advisor, partner, parents, …) enter the watch scope by default, but "important person" does not mean "this message is urgent" — their chit-chat, stickers and photo shares usually don't alert. Conversely, an infrequent contact sending a clear, urgent matter aimed at you must still be recognized.

**Dimension 2 · Message content**: check each message for ① direct address to you (@mention, name, a private question), ② time sensitivity (plans, deadlines, meetings, pickups, "you there?"), ③ a request or question needing your action, ④ urgency wording ("asap", "now", "something happened"). List previews are truncated, so open the chat to read the body before grading — never grade on the preview alone.

| Relationship × Content | Aimed at you / time-sensitive / needs your action | Not urgent (chit-chat, stickers, notices, ads) |
|---|---|---|
| Key contact | urgent → ring; important → log | logged only, or reply draft without ringing |
| Other contact | urgent → ring; important → log | noise → ignored |

Group messages are ignored by default unless `@me`/`@all` or the group is on the watch list — and the group and content still decide the grade per the table above.

## How it works

```mermaid
flowchart LR
    A[Scheduler wakes up] --> B{Time to check?}
    B -- No --> A
    B -- Yes --> C[wxtool check<br/>cheap change detection]
    C -- No change --> A
    C -- Changed --> D[unread navigation + agent reads<br/>relationship × content grading]
    D --> E[Open chat, read body, finalize grade]
    E -- urgent --> F[Browser rings cloud device to alert you]
    E -- needs a reply --> G[Log event + draft reply]
    E -- other --> H[Log event only]
    F --> A
    G --> A
    H --> A
```

An alert and a reply draft can both result from the same message. Say "I'm back" → stop scheduling → receive messages that involved you and their reply drafts.

## Requirements

Windows 10/11, Windows WeChat 4.x (logged in), Python 3.10+, and an agent with image understanding, browser automation, and scheduling or background execution. Ringing also requires a supported device, vendor cloud account, and valid login.

## Usage

1. Put this repo in your agent's skills directory and run `pip install -r requirements.txt` in the repo.
2. Say “start WeChat watch” to begin setup. Prefer an external browser such as Edge or Chrome that the scheduled task can access. On a trusted personal computer, consider saving the password in the browser’s password manager at first sign-in. The device finder may still require verification.
3. Say "I'm back" to stop and receive reply drafts.

See [SKILL.md](SKILL.md) and `references/` for details.

## Privacy & limits

- Screenshots are created locally and auto-purged; config and state files are git-ignored. Event summaries and reply drafts may be stored in local state.
- ⚠️ Reading screenshots means their content goes to the agent's model provider. You can ignore selected groups in config, but screenshots may still contain other visible chats.
- Ringing only clicks the cloud button; no chat content is sent; passwords and verification codes are not intentionally written to logs or config. The browser may retain login state.
- **Experimental lock-screen previews** can sample nearby chats while the PC is awake and WeChat remains on the chat list without being minimized. Previews never open chats or trigger a ring. Verify message text after unlocking.
- Windows WeChat 4.x only; monitoring is unreliable while the PC sleeps or locks, or if scheduling stops. A minimized WeChat window is restored when possible after the PC becomes idle. Checks run roughly every 5–8 minutes and can be delayed or miss messages; judgment can misjudge — don't rely on it for critical matters.

## Disclaimer

For personal use on your own account only. It simulates human viewing; no database decryption, key extraction, process hooks or auto-sending. Follow WeChat's terms and local law at your own risk.

## License

MIT
