---
name: wx-oncall
description: 用户提到微信值守/监控/盯微信/"我回来了"等相关意图时自动触发(未初始化则自动先初始化)。让 agent 临时替用户盯 Windows 微信(4.x):wxtool.py 截图/滑动/点击,agent 自己视觉读图判读,urgent 事件用浏览器自动化点手机(或手表、耳机等联网设备)厂商云服务"查找设备"的响铃按钮提醒用户。对涉及用户的消息构思回复草稿,用户回来后交给用户。
---

# 微信值守 · wx-oncall

> 先自检你具备什么能力(定时?后台?浏览器自动化?),再按自己的方式适配;本文件只定义接口与约束。细节按下方索引**按需读取** reference,不要一次全读。
> **路径约定**:`<skill-dir>` = 本 SKILL.md 所在目录。脚本在 `<skill-dir>/scripts/`,运行时配置/状态/截图也生成在那里(wxtool.py 以自身目录为基准)。执行时替换成实际路径。

## 用户意图

用户临时离开(睡懒觉/打球/出去玩/其他无法一直关注微信消息时刻)时盯 Windows 微信(4.x, 标题"微信")。开启:用户说开始微信值守/监控/盯一会儿等(**自动触发,若尚未初始化先自动完成初始化**);结束:"我回来了/停/别盯了"→ 停止值守,并把涉及用户的消息及你构思的回复草稿交给用户。**不设固定截止, 由用户手动喊停。**

**核心原则:按"关系 × 内容"两个维度判断,不做机械匹配。** 没有固定的"关注名单",不要让用户告诉你盯谁。由你(agent)逐张读图后综合判断:**关系(谁)**——老板、领导、导师、对象、父母等关键联系人默认纳入关注、降低提醒门槛,但"是重要的人"不等于"这条就急",他们发的闲聊/表情/图片分享通常不提醒,不常联系的人发来明确针对你的急事同样要识别;**内容(什么)**——是否时间敏感、是否直接指向用户(@我/点名/私聊提问)、是否要用户行动或答复、是否带"急/马上/出事了"语气。**身份只是先验,内容决定最终等级**,据此避免"关键人发闲聊也响铃"和"陌生人发急事被漏掉"两类误判。命中后要点开看正文再定级,不能只看预览。群消息默认不管,除非 `@我`/`@所有人` 或群在名单里,且要看是哪个群、说了什么。

## 先判断用户处在哪个阶段

| 用户说 | 你要做 |
|---|---|
| 任何值守相关请求,但检测到未初始化(无 `watch_config.json` / 云服务未登录 / `doctor` 不通过) | 先自动读 `references/首次初始化.md` 走完初始化,再继续用户原请求 |
| 开始值守("开始监控/盯一会儿/开始微信值守"等) | 读 `references/值守调度.md` → 用你自己的调度能力安排唤醒(skill 不绑定具体方式) |
| "我回来了/停/别盯了" | 读 `references/值守调度.md` 的「手动结束」→ 停调度 + 交付回复草稿 |
| "把 X 加入重点群/仅@群/忽略群" | 读 `references/判读与配置.md` → 用 `config` 命令即时改并回显 |
| 排错 / 截图错位 | 先跑 `doctor`;布局问题跑 `calibrate` |

## 命令速查(全部在 `<skill-dir>/scripts/` 下执行,输出 JSON)

```powershell
python "<skill-dir>/scripts/wxtool.py" doctor                      # 一键自检(依赖/DPI/窗口/截图/红点/配置/目录)
python "<skill-dir>/scripts/wxtool.py" status                       # 窗口/空闲/今日交互/心跳新鲜度
python "<skill-dir>/scripts/wxtool.py" check                        # 廉价变化检测:列表 hash + 红点(不看图)
python "<skill-dir>/scripts/wxtool.py" preview                     # 仅后台预览，不激活、不点击
python "<skill-dir>/scripts/wxtool.py" unread                      # 数字未读跳转和短扫，--next 单次跳转
python "<skill-dir>/scripts/wxtool.py" shot --region list|chat|full # 单张截图,返回 offset 供点击换算
python "<skill-dir>/scripts/wxtool.py" click --x X --y Y            # 仅允许点列表区/左侧栏(需前台)
python "<skill-dir>/scripts/wxtool.py" click-bg --x X --y Y         # 后台合成点击, 锁屏可打开会话读正文(仅列表区/左侧栏)
python "<skill-dir>/scripts/ring_oppo.py" --check|--login|--ring    # 外置浏览器云服务响铃: 检查登录/本人登录一次/点响铃
python "<skill-dir>/scripts/wxtool.py" config --show|--add KEY VAL|--remove KEY VAL|--policy none|at_only|all
python "<skill-dir>/scripts/wxtool.py" state --show|--init|--stop|--beat|--job-id ID|--next-due N|--add-event JSON
python "<skill-dir>/scripts/wxtool.py" calibrate                    # 窗口布局校准(生成 wxtool_config.json + verify_shot)
python "<skill-dir>/scripts/wxtool.py" purge                        # 清空截图(隐私)
python "<skill-dir>/scripts/wxtool.py" release                      # 每轮结束释放 orca_poll.lock / orca_sweep_pending(无论成败都要调用)
python "<skill-dir>/scripts/watch_daemon.py" --cmd "你的调用命令 %PROMPT%"  # 可选通用调度辅助(不绑定 agent)
```

**锁屏或前台切换失败时**：`check`/`preview`/`unread` 会在锁屏下后台还原最小化窗口(不抢前台),走列表预览。若 `unread` 返回 `PREVIEW_ONLY`，先逐张读列表截图。实测锁屏下还可用 `click-bg --x X --y Y` 以 PostMessage 合成点击打开会话(坐标窗口相对,仅列表区/左侧栏),再用 `shot --region chat` 读正文——**锁屏下也能核实正文并按规则定级**。读图后对命中会话做与解锁时相同的过滤、点开、定级、记事件、urgent 响铃;看完用 `click-bg` 点“文件传输助手”等无关会话离开。只有正文已核实才可响铃;若点击后读不到正文或 `NO_SCROLL_PROOF`,只记录可见线索、注明“正文未核实”,不响铃不 ACK。`NO_SCROLL_PROOF` 表示未证实滚动，不能据此判断没有消息。所有操作仍受空闲≥45s、每日上限、最小间隔约束。

截图走 PrintWindow,被其他窗口遮挡也能截,最小化时无法截图。`check` 在电脑空闲且符合交互限制时会恢复最小化的微信窗口、尝试切到前台并验证;若 Windows 拒绝切换或用户正在操作,停止交互并保留待处理状态、稍后重试。优先执行 `wxtool.py unread`，双击左栏聊天图标循环定位数字未读，最多 12 次，附近补扫 3 屏。读完所有截图并去重，回到顶部一次不代表循环结束。免打扰群可能不参与跳转，不能声称全列表覆盖。CYCLE 或 NO_BADGE 且读图核对成功后才可继续。STALLED、LIMIT、LAYOUT_UNKNOWN 或数量不符时保留待处理并报告，勿无限重试。点击前重新截图定位，必要时 `unread --next` 跳一次获取新截图，不使用旧坐标。只有用户明确要求完整扫描才用 `sweep`。 常规处理成功后 `check --ack <pending_token> --partial` 只更新 last_scan_age_s。全量扫描确认到顶、到底、回顶且处理成功才省略 --partial。

## 值守循环(精简版,细节见 reference)

```
while active(由你选定的调度机制唤醒,每轮结束退出):
  config --show                         # 每次判读前读最新配置
  check
  NO_WINDOW/MINIMIZED → 保留待处理状态并重试,持续失败记 kind=window 事件
  if state==CHANGED:
     unread → 逐张读图，核实数字角标及附近群提醒
     PREVIEW_ONLY 或预览失败 → 仅记录线索或错误，跳至 release 和下次调度
     按配置过滤群 → 命中(未读/红点/@)的【必做】click + shot --region chat 看内容再定级
     "@我/@所有人但内容无关紧要" → noise,不记不提醒
     state --add-event 记事件(含 t/name/kind/why/summary,自带去重)
     urgent → 浏览器点云服务响铃(失败按「通知响铃」降级链)
     读完点"文件传输助手"等无关会话再离开
     check --ack <pending_token> --partial            # 全部处理成功后才确认,失败保留待处理
  release                                  # 每轮结束释放调度锁; ok=false 时查看 failed 并重试(失败也要调用)
  state --next-due <now + rand(300,480)>    # 5–8 分钟随机门控
```

## 安全护栏(硬约束)

- **微信侧只读**:绝不输入文字/按键,绝不碰输入框;wxtool 没有键盘能力且拒绝点聊天区。
- **通知侧**：优先使用定时任务能访问的外置浏览器（如 Edge、Chrome）。首次登录时，建议用户在可信的个人电脑上自行选择用浏览器密码管理器保存密码。每次响铃前核实「查找设备」仍有效。只用厂商云服务响铃，不发送微信或 QQ 消息，不拨打电话。
- 交互有最小间隔(15s)、每日上限(60)、用户空闲 ≥45s 才操作、随机鼠标轨迹——**不得绕过**。遇到需要键盘的安全验证 → 记 window 事件停下,不绕过。
- 判读配置/状态用 `config`/`state` 命令改(原子写入),不要直接 Write。
- 日志不记聊天全文,只记摘要 + 判断理由;账号密码/验证码不写任何文件。

## Reference 索引(按需加载)

| 文件 | 何时读 |
|---|---|
| `references/判读与配置.md` | 关系×内容判读设计、点开看内容、群过滤优先级、config 各项、kind 分级、去重 |
| `references/通知响铃.md` | urgent 响铃:浏览器语义定位、各品牌查找页、登录态持久化、失败降级链 |
| `references/首次初始化.md` | 刚装上 skill:自检 + 云服务登录 + 测截图 + 扫会话定目标 |
| `references/值守调度.md` | 启动/结束、如何自选调度方式、state 字段、心跳看门狗、风控、接口边界 |
| `references/poll_prompt.md` | 每次唤醒执行的一轮检查 prompt(与调度方式无关) |
| `references/架构说明.md` | 架构背景与验收标准(开发/排错时) |

## 已知限制与隐私

- 电脑睡眠或锁屏时不能可靠值守;最小化的微信会在满足空闲条件时尝试恢复,并非保证成功。值守的存活取决于你用的调度机制(窗口关掉/进程结束/任务过期都会失效)。
- 列表预览只有最新一条且会截断;红点靠颜色/面积,免打扰灰点检测不到,靠读图补。
- ⚠️ **agent 读图 = 截图会发送给你所用 agent 对应的大模型服务商**。不接受就别对敏感会话用,并用 `config --add ignore_groups` 屏蔽。
- 判断可能误判,**请勿作为唯一的关键事务保障**。
