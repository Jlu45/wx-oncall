# 微信值守 · wx-oncall

> 人离开电脑(午睡 / 打球 / 开会)时,让 AI agent 替你盯 Windows 微信;有真正重要的消息,就让你的手机**系统级响铃**叫醒你。

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success) [English](README.en.md)

## 它是什么

一个**通用 AI agent Skill**——不绑定任何具体 agent、CLI 或桌面端;agent 先自检自身能力再自行适配:

- **只读**:`wxtool.py` 只做窗口截图、滚动会话列表、点击会话——**从不输入文字、从不发消息**。
- **视觉判断,不用 OCR**:agent 直接读截图,按内容(而非发送者身份)判断重要性。
- **分级通知**:urgent → 浏览器自动化点手机厂商云服务"查找设备 → 响铃"(静音也响);其余级别只进汇总。
- **低频随机心跳**:5–8 分钟随机间隔 + 每日上限 + 用户在用电脑时不操作,降低风控风险。

## 工作流程

```mermaid
flowchart LR
    A[调度器唤醒] --> B{到检查时间?}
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

用户回来说"我回来了" → 停止调度 → 输出按级别排序的中文汇总。

## 快速开始

### 1. 安装依赖

```powershell
pip install pywin32 pillow numpy
```

环境要求:Windows 10/11、Windows 微信 4.x(保持登录,运行期间不要最小化、不要锁屏/睡眠)、Python 3.10+、agent 具备一种浏览器自动化能力(computer-use / Playwright / Selenium / browser-use 均可)。

### 2. 安装 Skill

```powershell
git clone https://github.com/Jlu45/wx-oncall.git
# 放到你所用 agent 的 skills 目录,或直接把 SKILL.md 交给它读
```

### 3. 对 agent 说

> 初始化微信值守

首次初始化会依次:问手机品牌 → 登录厂商云"查找设备"(**账号/验证码由你手动输入**) → 测试微信截图 → 扫描会话列表并让你确认重点目标。完成后说 **"开始监控"**,回来说 **"我回来了"**。

### 4. 启动值守循环

agent 自己无法常驻,必须靠某种调度机制唤醒。**用什么由 agent 自检决定**,skill 不绑定具体 agent / CLI / 工具:

- 有内置定时/计划任务能力 → 用它做心跳,prompt 用 `references/poll_prompt.md`;
- 有桌面端 hooks / 自动化 / 系统计划任务 → 用你熟悉的方式定期触发一轮;
- 能跑后台脚本 → 可用可选的通用辅助 `watch_daemon.py`,它只做 `next_due` 门控 + `last_beat` 心跳 + 执行你提供的 `--cmd`:
  ```powershell
  python "<skill-dir>/scripts/watch_daemon.py" --cmd "你的调用命令 %PROMPT%"
  # --dry-run 查看将执行的命令;--quiet 23:00-07:00 免打扰
  # %PROMPT% 会被替换为轮询 prompt,%SKILL% 为 skill 目录
  ```
- 能长时间保持会话 → 会话内自己按 `next_due` 节奏等待并执行。

无论哪种方式,通用接口只有三样:`watch_state.json` + `wxtool.py state/config` 命令 + `poll_prompt.md`。回来说"我回来了"→ agent 取消自己建的调度并置 `active=false`,输出汇总。

## 常用命令(agent 调用,输出均为 JSON)

| 命令 | 作用 |
|---|---|
| `doctor` | **一键自检**:依赖 / DPI / 窗口 / 截图 / 红点 / 配置 / 截图目录 |
| `status` | 窗口/最小化/空闲秒数/今日交互/心跳新鲜度 |
| `check` | 廉价变化检测(列表 hash + 红点),决定是否需要读图 |
| `sweep --pages 4 --step 3` | 滑动会话列表并逐屏截图(默认 4 屏,翻过置顶看上浮消息) |
| `shot --region full\|list\|chat` | 单张截图,返回 `offset` 供点击换算 |
| `click --x X --y Y` | 只允许点会话列表区/左侧栏 |
| `config --show\|--add\|--remove\|--policy\|--notes` | 查看/调整判读配置(原子写入) |
| `state --show\|--init\|--stop\|--beat\|--next-due N\|--add-event JSON` | 值守状态原子读写(自带事件去重) |
| `calibrate` | 窗口布局校准(比例+亮度梯度找分界线,生成 verify_shot 供读图确认) |
| `purge` | 清空截图(隐私) |

## 自检与测试

```powershell
python "<skill-dir>/scripts/wxtool.py" doctor      # 装好后先跑,排错也先跑
python -m unittest discover -s tests                # 纯函数单元测试(不碰微信)
```

截图自动清理:最多保留最近 40 张且不超过 24 小时,可在 `wxtool_config.json` 调 `shots_keep` / `shots_max_age_h`。

## 安全护栏

- 永不输入文字/按键;点击仅限会话列表与左侧栏。
- 两次交互最小间隔 15s、每日上限 60、用户空闲 ≥45s 才操作;遇需键盘的安全验证 → 记 window 事件并停,**不绕过**。
- 判读配置/状态一律用 `config`/`state` 命令改(原子写入),避免崩溃损坏文件。
- 心跳看门狗:`last_beat` 超过 900s 未更新会提示"调度中断,可能漏看"。

## 隐私与数据流(请务必了解)

- 截图保存在本地 `scripts/shots/`,配置与状态文件已加入 `.gitignore`,不会进仓库。
- ⚠️ **agent 读图 = 截图内容会发送给你所用 agent 对应的大模型服务**。如不接受,请勿对敏感会话使用,并用 `config --add ignore_groups` 屏蔽。
- 响铃只点击云服务按钮,不发送任何聊天内容。
- 账号密码/验证码不写入任何文件。

## 已知限制

- 仅支持 Windows 微信 4.x;界面坐标依赖默认布局,改变窗口大小/缩放后跑 `calibrate`(或手动改 `wxtool_config.json`)。
- 点击使用真实鼠标移动,用户正在操作电脑时会自动让行。
- 值守的存活取决于你用的调度机制(窗口关掉/进程结束/任务过期都会失效)。电脑睡眠/锁屏则轮询不触发。
- 红点检测用相对红通道差值(自适应明暗主题);免打扰灰点检测不到,靠读图补。
- 视觉判断可能误判,**请勿作为唯一的关键事务保障**。

## 免责声明

本项目仅用于**个人对自己账号**的辅助提醒,通过模拟人工查看窗口实现,不解密数据库、不提取密钥、不 hook 进程、不自动发送消息。请遵守微信服务条款及当地法律,风险自担。

## 目录结构

```
wx-oncall/
├── SKILL.md                       # agent 入口(轻量主文件)
├── README.md / README.en.md
├── LICENSE / requirements.txt / ROADMAP.md
├── watch_config.example.json      # 判读配置示例
├── references/
│   ├── 判读与配置.md              # 判读维度/点开看内容/群优先级/分级
│   ├── 通知响铃.md                # 浏览器语义定位/各品牌页/失败降级
│   ├── 首次初始化.md              # 三步初始化流程
│   ├── 值守调度.md                # 自选调度方式/状态字段/看门狗/风控
│   ├── poll_prompt.md             # 每轮检查 prompt(与调度方式无关)
│   └── 架构说明.md                # 架构背景与验收
├── scripts/
│   ├── wxtool.py                  # 截图/滑动/点击/限流/自检/原子状态
│   └── watch_daemon.py            # 可选通用调度辅助(--cmd 自定义,不绑定 agent)
└── tests/test_wxtool.py           # 纯函数单元测试
```

运行时在 `scripts/` 生成 `watch_config.json` / `watch_state.json` / `wxtool_state.json` / `shots/` / `watch_daemon.log`(均已忽略)。

## License

MIT
