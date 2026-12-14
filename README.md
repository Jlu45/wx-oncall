# 微信值守 · wx-oncall

> 人离开电脑(午睡 / 打球 / 开会)时,让 AI agent 替你盯 Windows 微信;有真正重要的消息,就让你的手机**系统级响铃**叫醒你。

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success)

## 它是什么

一个给通用 AI agent(CodeBuddy / Codex / Claude Code 等)用的 **Skill**:

- **只读**:`wxtool.py` 只做窗口截图、滚动会话列表、点击会话——**从不输入文字、从不发消息**。
- **视觉判断,不用 OCR**:agent 直接读截图,按内容(而非发送者身份)判断重要性。
- **分级通知**:urgent → 浏览器自动化点手机厂商云服务"查找设备 → 响铃"(静音也响);其余级别只进汇总。
- **低频随机心跳**:5–8 分钟随机间隔 + 每日上限 + 用户在用电脑时不操作,降低风控风险。

## 工作流程

```mermaid
flowchart LR
    A[定时心跳] --> B{到检查时间?}
    B -- 否 --> A
    B -- 是 --> C[wxtool check<br/>廉价变化检测]
    C -- 无变化 --> A
    C -- 有变化 --> D[sweep 截图 + agent 读图]
    D --> E[点开会话读内容并定级]
    E -- urgent --> F[浏览器点云服务响铃]
    E -- 其他 --> G[记入汇总]
    F --> A
    G --> A
```

用户回来说"我回来了" → 停止任务 → 输出按级别排序的中文汇总。

## 快速开始

### 1. 安装依赖

```powershell
pip install pywin32 pillow numpy
```

环境要求:Windows 10/11、Windows 微信 4.x(保持登录,运行期间不要最小化、不要锁屏/睡眠)、Python 3.10+、agent 具备一种浏览器自动化能力(computer-use / Playwright / Selenium / browser-use 均可)。

### 2. 安装 Skill

```powershell
git clone https://github.com/Jlu45/wx-oncall.git
# 复制/克隆到 agent 的 skills 目录,例如:
#   CodeBuddy 用户级  ~/.codebuddy/skills/wx-oncall/
#   CodeBuddy 项目级  <项目>/.codebuddy/skills/wx-oncall/
#   其他 agent        放到其 skills 目录,或直接把 SKILL.md 交给它读
```

### 3. 对 agent 说

> 初始化微信值守

首次初始化会依次:问手机品牌 → 登录厂商云"查找设备"(**账号/验证码由你手动输入**) → 测试微信截图 → 扫描会话列表并让你确认重点目标。完成后说 **"开始监控"**,回来说 **"我回来了"**。

## 常用命令(agent 调用,输出均为 JSON)

| 命令 | 作用 |
|---|---|
| `wxtool.py check` | 廉价变化检测(红点/画面差异),决定是否需要读图 |
| `wxtool.py sweep --pages 4 --step 3` | 滑动会话列表并逐页截图 |
| `wxtool.py shot --region full\|list\|chat` | 单张截图 |
| `wxtool.py restore` | 恢复最小化的微信窗口 |
| `wxtool.py config --show` | 查看判读配置(群策略、重点目标等) |

## 安全护栏

- 永不输入文字/按键;点击仅限会话列表与左侧栏。
- 两次交互最小间隔、每日交互上限、用户空闲 ≥45s 才操作。
- 遇到需要键盘的安全验证:记录事件并停止,**不绕过**。

## 隐私与数据流(请务必了解)

- 截图保存在本地 `scripts/shots/`,配置与状态文件已加入 `.gitignore`,不会进仓库。
- ⚠️ **agent 读图 = 截图内容会发送给你所用 agent 对应的大模型服务**。如不接受,请勿对敏感会话使用,并用"判读配置"屏蔽相应群/联系人。
- 响铃只点击云服务按钮,不发送任何聊天内容。
- 账号密码/验证码不写入任何文件。

## 已知限制

- 仅支持 Windows 微信 4.x;界面坐标依赖默认布局,改变窗口大小/缩放后可能需重新校准(`wxtool_config.json`)。
- 点击使用真实鼠标移动,用户正在操作电脑时会自动让行。
- 值守任务是会话级:agent 窗口关闭或电脑睡眠即失效。
- 视觉判断可能误判,**请勿作为唯一的关键事务保障**。

## 免责声明

本项目仅用于**个人对自己账号**的辅助提醒,通过模拟人工查看窗口实现,不解密数据库、不提取密钥、不 hook 进程、不自动发送消息。请遵守微信服务条款及当地法律,风险自担。

## 目录结构

```
wx-oncall/
├── SKILL.md              # agent 操作手册(入口)
├── README.md
├── LICENSE
├── requirements.txt
├── ROADMAP.md            # 优化规划
├── references/架构说明.md
└── scripts/wxtool.py     # 截图/滑动/点击/限流工具
```

运行时在 `scripts/` 生成 `watch_config.json` / `watch_state.json` / `wxtool_state.json` / `shots/`(均已忽略)。

## License

MIT
