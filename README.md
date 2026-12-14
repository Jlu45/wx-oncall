# 微信值守 Skill (wechat-watch)

一个给通用 AI agent（CodeBuddy / Codex / Claude 等）用的技能：临时离开电脑时（午睡、打球），让 agent 远程盯 Windows 微信消息，有你关注的消息就用浏览器自动化触发手机系统级响铃叫醒你。

## 能做什么

- 用截图 + agent 视觉读图判断消息重要性（**不用 OCR**）
- 自动滑动会话列表，点开看具体内容再定级（"@所有人"但无关紧要 → 不提醒）
- 没有固定关注名单，由 agent 按内容自主判断 + 初始化时你确认的重点目标
- urgent 事件 → 浏览器自动化点手机厂商云服务"查找设备"的响铃按钮（系统级响铃，静音也响）
- 定时心跳 + 随机间隔（5–8 分钟）降低风控，你回来手动喊停并看汇总

## 安装

把本目录整个放到 agent 的 skills 目录，例如：

- CodeBuddy 用户级：`~/.codebuddy/skills/wechat-watch/`
- CodeBuddy 项目级：`<项目>/.codebuddy/skills/wechat-watch/`
- 其它 agent：放到它读取的 skills 目录，或直接把 `SKILL.md` 交给它读。

安装后，对 agent 说"**初始化微信值守**"或"**开始监控**"，它会自动读 `SKILL.md` 走首次初始化。

## 首次初始化

-agent 会先问你手机品牌，自检浏览器自动化能力，打开厂商云服务查找页让你登录
- 检查微信是否登录，测试截图能否读图
- 扫描会话列表，生成重点目标候选给你确认
- 三步完成后即可说"开始监控"

## 依赖

- Windows + Python 3.12 + 包：`pywin32`, `pillow`, `numpy`（`pip install pywin32 pillow numpy`）
- Windows 微信 4.x，登录状态保持，运行时不能最小化/锁屏
- 一种浏览器自动化能力（agent 自带的 computer-use、或 Playwright/Selenium/browser-use 等任选），用于登录云服务与点响铃

## 结构

```
wechat-watch/
├── SKILL.md              # agent 操作手册（入口）
├── README.md
├── references/
│   └── 架构说明.md
└── scripts/
    └── wxtool.py         # 微信窗口截图/滑动/点击/配置工具
```

运行时会在 `scripts/` 下生成 `watch_config.json` / `watch_state.json` / `wxtool_state.json` / `shots/`。

## 隐私

- 截图与聊天内容只在本地处理，不上传任何服务。
- 通知只点厂商云服务的响铃按钮，不发送聊天内容。
- 账号密码/验证码由你手动输入，不写入任何文件。
