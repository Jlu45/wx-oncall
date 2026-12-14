---
name: wechat-watch
description: 用户说"开始监控/盯一会儿"或"初始化微信值守"时使用。先走「首次初始化」(浏览器登录手机厂商云查找设备、测微信截图、扫会话定重点目标)，再用 wxtool.py 截图/滑动 Windows 微信、由 agent 视觉读图自主判读消息；urgent 事件用浏览器自动化点云服务响铃按钮叫醒用户。CronCreate 定时唤醒、随机低频间隔，用户手动喊停。
allowed-tools: Bash, Read, Write, Edit, Glob, Grep, WebFetch, WebSearch, ToolSearch, DeferExecuteTool
---

# 微信值守（给 Codex/通用 agent 的操作手册）

> **路径约定**：文中的 `<skill-dir>` 指**本 SKILL.md 所在目录**（即 skill 安装目录）。所有脚本在 `<skill-dir>/scripts/` 下；运行时生成的配置/状态/截图也在 `<skill-dir>/scripts/` 下（wxtool.py 以自身所在目录为基准）。执行前把 `<skill-dir>` 替换为本文件的实际路径。

## 用户意图
临时离开（午睡/打球/忙一会儿）时盯 Windows 微信(4.x, 标题"微信")。

**重要：没有固定的"关注名单"，不要让用户告诉你盯谁。** 由你(agent)逐张读图后自己判断每条消息的值不值得记、有多重要。理由：不重要的人可能发来重要消息，重要的人可能发来不重要消息，必须分情况判断，不能按发送者身份机械匹配。

判断时可综合（这些只是参考维度，**不是规则**，由你自己权衡）：
- 是否**直接指向用户**：@我、点名、私聊专门问用户事。
- 是否**时间敏感**：约定/截止/会议/接人/"在吗"/需要马上回复。
- 是否**请求或问题**：需要用户行动或答复。
- 语气信号："急""尽快""马上""出事了"等。
- **关系 × 内容的组合**：重要的人发闲聊/表情/图片分享 → 多半不重要；不重要的人发来明确针对用户的紧急事 → 要识别为重要。
- 重点目标是初始化时由用户确认的（见首次初始化），但即便某人/群在重点名单里，内容无关紧要照样判 noise——名单只决定"要不要看",内容才决定"要不要提醒"。

**群消息默认不管**，除非命中 `@我`/`@所有人`，或该群在硬名单里——而且还要看是哪个群。判读前**每次都要读配置** `<skill-dir>/scripts/watch_config.json`（见下「判读配置」）。

判定结果：
- 写进 `watch_state.json` 的 events（分级 kind + 理由 why）。
- **urgent 级 → 触发通知叫醒用户**：用浏览器自动化登录手机厂商云服务的"查找设备"页，点"响铃"按钮（系统级响铃，静音也响约 2 分钟，见「通知：浏览器自动化」）。这是唯一能真正叫醒睡眠中用户的免费方式。
- 核心交付物 = 用户回来时的**中文事件汇总**（按重要性排序，注明判断理由）。

**开启/结束方式**：用户说"开始监控/盯一会儿"→开启，不设固定截止；用户回来说"我回来了/停/别盯了"→手动结束并汇总。用户也可能自己关掉会话窗口（cron 随之失效），或 3 天后 recurring 任务自动过期兜底。

## 工具（全部在 <skill-dir> 下执行，输出 JSON）
| 命令 | 作用 |
|---|---|
| `python "<skill-dir>/scripts/wxtool.py" status` | 窗口是否存在/最小化、空闲秒数、今日交互次数 |
| `python "<skill-dir>/scripts/wxtool.py" check` | 廉价检测：列表像素 hash 是否变化 + 红点位置。纯截图、不模拟输入 |
| `python "<skill-dir>/scripts/wxtool.py" sweep --pages 4 --step 3` | **主命令**：自动滚到顶→逐屏截图→下滚→到底停→滚回顶，返回截图路径列表。你逐张读图枚举全列表的会话/红点/@/预览。**纯视觉，不用 OCR** |
| `python "<skill-dir>/scripts/wxtool.py" sweep --pages 4 --step 3 --force` | 初始化专用：跳过空闲护栏（你在场同意时），用于首次扫会话列表做初步设定 |
| `python "<skill-dir>/scripts/wxtool.py" shot --region list\|chat\|full` | 单张截图，你用读图能力打开 png；list 图坐标 +(84,90) 才是窗口坐标 |
| `python "<skill-dir>/scripts/wxtool.py" scroll --dir up\|down --n 3` | 列表内滚动；优先用 sweep |
| `python "<skill-dir>/scripts/wxtool.py" click --x X --y Y` | 仅允许点会话列表区/左侧栏；聊天区/输入框禁止 |
| `python "<skill-dir>/scripts/wxtool.py" restore` | 恢复最小化窗口 |
| `python "<skill-dir>/scripts/wxtool.py" config --show` | 查看判读配置（重点人/群、忽略群、群策略） |
| `python "<skill-dir>/scripts/wxtool.py" config --add KEY "名字"` / `--remove ...` | 增删名单；键：`focus_people\|focus_groups\|at_groups\|ignore_groups` |
| `python "<skill-dir>/scripts/wxtool.py" config --policy at_only\|all\|none` | 设群默认策略 |
| `python "<skill-dir>/scripts/wxtool.py" sleep --min --max` | 随机等待 |
| 浏览器自动化工具 | 用于「首次初始化」登录云服务 + 「通知」点响铃按钮。**用什么工具由你自己决定**（见对应章节），不要假设是某个固定库 |

截图用 PrintWindow，被其他窗口遮挡也能截；**最小化截不到**。

## 值守循环（视觉，不用 OCR）
```
while active:
  st = status
  if not st.window 或 st.minimized: 连续2轮 → restore 一次；仍失败 → 记 kind=window 事件
  cfg = wxtool.py config --show            # 每次判读前读最新配置
  r = check
  if r.state == CHANGED:
      s = sweep --pages 4 --step 3        # 自动滑遍整列表, 返回每张截图路径
      逐张读 s.shots → 对每条有变化/未读的会话:
         先按 cfg 过滤群(见「判读配置」优先级):
           ignore_groups 命中→跳过; focus_people/焦点人→保留;
           focus_groups→保留(全记); at_groups→仅@我/@所有人时保留;
           其他群按 group_policy(none=跳过 / at_only=仅@ / all=全记);
         命中(有未读/红点/@) → 【必做】点开看内容(见「点开看内容」):
           click 该会话 → shot --region chat 读最近几条具体内容
           → 按【内容】而非仅预览判断重要性
           → "@所有人/@我但内容无关紧要" → 判 noise, 不记不提醒;
             真紧急才判 urgent/important
         分级 kind + 写 why(基于看到的内容) → 新的记事件; 不响铃
         读完点回无关会话(如"文件传输助手")再离开
  # UNCHANGED 时什么都不做, 不滑动不读图
```
- **看到哪些消息**：用 sweep 把整列表逐屏扫一遍再逐张读图；屏外会话靠 sweep 滑出来，不要只读第一屏。
- **坐标**：sweep/list 裁剪图里会话的 (x,y) → 点击用 (x+84, y+90) 窗口坐标。
- 只对**新出现**的变化记事件；表情、时间戳变化不算新消息。同一条不重复记。
- **判断必须基于内容**：列表预览会截断、会骗人（"@所有人"可能只是无关紧要的事），命中后要点开读几条再定级，不能只看预览。
- sweep/scroll/click 返回 `error`(限流/用户在用电脑) → 等 `retry_after` 或下一轮，**不要绕过**。

## 点开看内容（命中后的标准动作，只读）
1. **定位**：sweep 扫全列表后已滚回顶部。要点开的会话若在洗出的某张截图里，按该图序号估算滚动量 `scroll --dir down --n (序号×step)` 回到大致位置，再 `shot --region list` 确认坐标；或直接 `shot --region full` 找当前可见的目标。
2. **点开**：`click --x (图内x+84) --y (图内y+90)`（list 裁剪图坐标 + 偏移）。点开会把该会话未读清掉——这是必要的代价，判断完必须点回无关会话。
3. **读内容**：`shot --region chat` → 你读图，看最近几条**具体内容**（不是只看列表预览）。
4. **判断**：基于内容定级——
   - 内容确实针对用户/时间敏感/要行动 → urgent/important，记事件。
   - "@所有人/@我" 但内容无关紧要（通知、闲聊、红包、广告）→ **noise，不记不提醒**。
   - 纯表情/接龙/刷屏 → noise。
5. **离开**：读完点"文件传输助手"等无关会话，**不要停留在刚看的会话**（停留会导致后续新消息不产生红点）。
6. **护栏**：只读，不碰输入框、不输入文字、不发送。若弹出微信安全验证等需要键盘的界面 → 工具无键盘能力，**记 kind=window 事件告诉用户，不要尝试绕过**。
- 平台验证码/登录验证类弹窗同理：记 window 事件并停下等用户处理。

## 判读配置（用户随时会调整，每次判读前必读）
配置文件 `<skill-dir>/scripts/watch_config.json`：
```json
{"focus_people":[], "focus_groups":[], "ignore_groups":[], "at_groups":[], "group_policy":"at_only", "notes":""}
```
- `focus_people`【硬名单】：会话名在里面的，消息**一律记**（人/群都适用；等级仍按内容判断）。
- `focus_groups`【硬名单】：群名在里面的，**群消息一律记**（不要求 @）。
- `at_groups`【仅@关注群】：群名在里面的，**只在出现 `@我`/`@所有人` 时才记**，平时不记。用于"课题组/科研/项目群只在@时关注"。
- `ignore_groups`：群名在里面的，**一律忽略**（含 @），优先级最高。
- `group_policy`【未列入任何名单的群，默认策略】：
  - `none`：全忽略（含 @）。适合"闲聊群/班级群连@都不管"。
  - `at_only`：只记 `@我`/`@所有人`。
  - `all`：群消息全记。
- **判定优先级**：`ignore_groups`（全忽略） > `focus_people` > `focus_groups`（全记） > `at_groups`（仅@记） > `group_policy`（兜底）。

**配置的来源**：由首次初始化扫会话后、用户确认写入（见「首次初始化」第 3 步）。初始化前 `watch_config.json` 可能是空的或带默认占位值——**不要假设已配置好**,以 `config --show` 实际读到的为准。

**用户随时会说"把 X 加入重点人/重点群/仅@群/忽略群 / 群消息都记 / 群只看@"** → 用 `wxtool.py config` 命令即时改，改完回显确认：
- 加重点人：`config --add focus_people "名字"`
- 加重点群（全记）：`config --add focus_groups "名字"`
- 加仅@群：`config --add at_groups "名字"`
- 加忽略群：`config --add ignore_groups "名字"`
- 移除：把上面 `--add` 换成 `--remove`
- 群兜底策略：`config --policy none|at_only|all`
- 查看：`config --show`
- 名字要尽量写全（会话标题含括号/数字时原样复制）。改完记住以后按新配置判读。

## 分级 kind（给后续通知模块用，本版只记录）
由你按内容判断，从高到低：
- `urgent`：需要用户尽快知道（时间敏感/明确针对用户/紧急语气）。汇总排最前。
- `important`：值得知道但不紧急。
- `normal`：一般消息，仅记录。
- `noise`：明显无关/广告/刷屏/纯表情，可不记或记为 noise。
- `window`：微信窗口不可读等系统事件。
> 后续通知模块按 kind 决定：urgent→闹钟/电话，important→普通提醒，normal→仅汇总，noise→忽略。本版不碰通知，但 kind 要判准。

## 通知：浏览器自动化触发系统响铃
> 用于 urgent 事件叫醒用户。核心是**用浏览器自动化点厂商云服务"查找设备"页的响铃按钮**——走系统级响铃，静音也响约 2 分钟，这是免费方案里唯一能真正叫醒睡眠中用户的方式。

**前提**（初始化第 1 步已完成）：浏览器已登录云服务、能看到设备、登录态已保存。各品牌页见「首次初始化」表格。

**做法（由你用自己的工具实现，不写死）**：
1. 用你的浏览器自动化工具打开/复用已登录的查找页，定位到用户设备。
2. **用按钮的文本或语义定位**（如"响铃并闪烁"、"播放铃声"、"Play sound"），**不要用屏幕像素坐标**——页面改版后坐标会失效。
3. 点击响铃按钮。成功判据：页面出现"响铃中/已发送响铃指令"之类提示，或（若用户在旁）手机真的响了。
4. 可连点 2–3 次加强（每次间隔几秒）提高惊醒概率；注意有的品牌重复点会提示"正在响铃"而非重启。
5. **失败降级**：若登录态失效、找不到按钮、或无浏览器自动化能力 → 记一条 `kind=window` 事件说明"通知失败原因"，不要假装成功，也不要写死坐标去盲点。

**最通用的最小示例**（仅作参考，按你实际工具改写；这就是"便携示例"，不要求你装某个库）：
```python
# 伪代码：用你手头的浏览器自动化能力，语义定位按钮并点击
page = 打开已登录的查找页()
page.定位到设备(设备型号)          # 文本/无障碍树定位，非坐标
button = page.get_by_text("响铃并闪烁")   # 或 get_by_role("button", name="播放铃声")
button.click()
assert 页面出现("响铃") or 提示发送成功
```
- 如果你有 MCP 浏览器工具 / browser-use / Playwright / Selenium / computer-use，任选其一，逻辑同上。
- 若目前没有任何浏览器自动化能力：**明确告诉用户需要哪一种**，或用 `CronCreate`/响铃等替代方案让用户决定，不要硬写。

## 风控：随机、低频（重要）
固定高频探测是账号风控的主要来源。把"唤醒"和"检查"解耦：
- **cron 只是心跳**：每 2 分钟唤醒一次，心跳本身**不碰微信、不截图**。
- **随机门控**：真正检查由状态文件的 `next_due` 决定；心跳时若 `当前时间 < next_due`，本轮直接跳过（零截图、零鼠标操作）。
- **每次检查后重排**：`next_due = 当前epoch秒 + 随机整数(300, 480)`，实际检查间隔约 **5–8 分钟**（随机且低频）。
- **只在有变化才滑动**：`check.state == CHANGED` 才 sweep；`UNCHANGED` 不滑动不读图。持久未读红点不会让 hash 变化，不会反复触发 sweep。
- sweep 内部滑动间隔、每日上限(60)、空闲检测(>45s)由 `wxtool.py` 强制，不得绕过。
- 用户可调：嫌慢把心跳 `*/2` 改 `*/1`、随机区间改 `(90,180)`；但不要去掉随机门控。

## 护栏
- **微信侧只读**：绝不点击输入框、绝不输入文字/按键；wxtool 没有键盘功能，也拒绝点聊天区。
- **通知侧**：只通过浏览器点厂商云服务的响铃按钮；不发送微信/QQ消息、不拨打电话、不上传聊天内容到任何服务。
- 日志不记录聊天全文，只记摘要 + 判断理由。

## 已知限制
- 电脑不能睡眠/锁屏；微信不能最小化。
- 红点检测基于颜色/面积，免打扰灰点检测不到，靠读图补充。
- 列表预览只有最新一条且会截断：重要内容可能藏在更早的消息里，必要时点开看（会增加风险）。
- "@我"与"@所有人"需读预览文字区分，且都不直接等于"重要"，仍要按内容判断。

## 首次初始化（刚装上本 skill 时，agent 完整走一遍）
> 目标：让"通知"和"监控"都就绪。共三步，全部由你(agent)主动完成，不要让用户教你怎么操作。

**开场先问用户两件事**（若对话里已知就不重复问）：
1. **手机什么品牌/型号？**（决定用哪个云服务查找页；未知就问，不要猜。）
2. 电脑微信是否常登录、是否会锁屏睡眠（影响值守可靠性）。

### 第 1 步：登录手机厂商云服务（为通知做准备）
1. **先自检浏览器自动化能力**：检查你手上有哪些可用工具——可能有浏览器 MCP/server、browser-use、Playwright/Selenium（Python 或 Node）、或你自带的 computer-use 点击能力。**用哪个由你决定，不要假设必须装某个库**；若都没有，告诉用户"需要一种浏览器自动化能力"并停下。
2. 用你的浏览器工具打开用户手机的厂商云服务「查找设备」页（见下表），确认是否已登录：
   | 品牌 | 云服务查找页（参考，打开后仍需你自己确认页面结构） |
   |---|---|
   | OPPO/一加 | `https://cloud.oppo.com/pagemodule.html#/find` |
   | vivo | `https://yun.vivo.com.cn/` → 查找设备 |
   | 荣耀 | `https://cloud.honor.com/findmydevice/webFindOpenPage.html#/`（注意 `/findmydevice/` 会 404） |
   | 小米/Redmi | `https://i.mi.com` → 查找设备（页面会检测浏览器 UA，用正常浏览器打开） |
   | 华为 | `https://cloud.huawei.com` → 查找设备 |
   | Apple | `https://www.icloud.com/find` |
   - **这些是参考地址，不是保证**：品牌改版会导致链接变化。打开后若跳转/404/找不到，自己搜索"品牌名 云服务 查找设备 网页版"确认最新地址，不要用死链。
3. **未登录**：打开登录页让用户**手动登录一次**（可能要短信/邮箱验证码，你无法代劳）。登录态保存在浏览器 profile，之后复用。
4. **登录后由你(agent)自己找响铃入口，不要假设一定有**：
   - 在页面上找到用户设备 → 进入该设备 → 用文本/语义在页面里找类似"响铃""播放声音""响铃并闪烁""Play sound"的按钮或菜单项。
   - 每个品牌 UI 不同，按钮可能藏在设备详情、更多操作(⋯)、或"定位"之后才出现——你要自己探索页面结构去定位，而不是凭记忆。
   - **找到** → 记下：设备型号 + 按钮的**准确文案/语义描述**（供通知时文本定位）。
   - **找不到** → 如实告诉用户"该品牌云服务当前未找到响铃入口"，并说明可能原因：未开启"查找设备"开关 / 该账号下无设备 / 该品牌此页面不提供响铃。让用户确认或换方案，不要假装成功。
5. 这个"登录后自己找按钮"的验证，是初始化的必要一环——只有确认能找到响铃按钮，通知链路才算就绪。

**让"登录一次长期管用"的设计（重要）**：
- **持久化浏览器 profile**：用你的浏览器自动化工具时，把用户数据目录（cookies/localStorage）固定保存到一个持久路径（如 `<skill-dir>/scripts/browser_profile`），之后每次复用该 profile 打开查找页，登录态就能保留，不必每次扫码。若是 computer-use 直接用已登录的日常浏览器，则天然复用其登录态。
- **每次通知前做轻量校验**：打开查找页后，先确认"是否仍登录 + 能否看到设备 + 能否看到响铃按钮"。能看到 → 直接点；看到登录页/验证码 → 说明登录态失效，**记 `kind=window` 事件告诉用户"云服务登录过期，请重新登录"，并停下，不要盲点**。
- **过期不可避免**：各品牌登录态都有有效期（改密码、长时间不用、安全策略都会失效），所以"一直管用"是"尽量长 + 失效可检测"，不是永久。检测到失效就让用户重登一次即可。
- **保密**：不要把账号密码/验证码写进任何文件或日志；登录只由用户手动完成。

### 第 2 步：检查微信是否登录 + 测试截图
1. `python "<skill-dir>/scripts/wxtool.py" status` 确认微信窗口存在、非最小化；若最小化先 `python "<skill-dir>/scripts/wxtool.py" restore`。
2. **判断是否已登录**：
   - `python "<skill-dir>/scripts/wxtool.py" shot --region full` → 你读图。
   - **已登录**：能看到会话列表（有联系人/群聊）→ 继续下一步。
   - **未登录/登录过期**：画面是登录二维码页或"登录"按钮 → **让用户自己在电脑微信上扫码/登录**（登录涉及手机确认，你无法代劳）。等用户登录完成后再 `shot` 复核。
   - 注意：用户此刻可能在用手机跟你对话，扫码要他本人操作，不要反复催促；明确告诉他"请在电脑微信上登录，登好回我一声"。
3. 读图确认能看清会话列表文字；若内容被截断/错位，检查 DPI（wxtool.py 已内置 DPI aware，正常不该出现）。
4. 截图正常 → 继续；仍读不到 → 告诉用户排查（窗口不能最小化、电脑不能锁屏）。

### 第 3 步：扫会话列表，初始化重点目标
1. `python "<skill-dir>/scripts/wxtool.py" sweep --pages 4 --step 3 --force`（初始化时用户在场，跳过空闲护栏；扫完自动滚回顶）。
2. 逐张读图，按类型盘点：个人联系人 / 科研课题项目群 / 班级闲聊群 / 服务系统号。
3. 生成**候选配置**给用户确认（不要直接定死）：
   - 重点人 `focus_people`：用户明确关注的个人（如导师）。
   - 仅@群 `at_groups`：科研/课题/项目群，只在 @ 时记。
   - 忽略群 `ignore_groups`：公众号/服务号/机器人/外卖等服务号。
   - 其余群靠 `group_policy` 兜底（默认 none）。
4. 用户确认/修改后，用 `wxtool.py config --add/--remove/--policy` 写入，`config --show` 回显确认。
5. 三项都完成（云服务登录 + 微信已登录且截图可读 + 重点目标配置）→ 回告用户"初始化完成，可以说'开始监控'了"。

## 短时离开模式（午睡/打球，临时开、手动停）—— CronCreate
> agent 只在用户发消息时醒着，无法自己持续运行；用 cron 心跳唤醒、随机门控降频。
> **不设固定截止时间**，由用户回来手动喊停。

### 状态文件 <skill-dir>/scripts/watch_state.json
```json
{"active":true,"start":"2026-12-14T17:40:00","job_id":"<cron ID>","next_due":0,"events":[]}
```
- `next_due`：epoch 秒；0 或已过表示立刻检查。
- `events` 元素：`{"t":"时间","name":"会话名","kind":"urgent|important|normal|noise|window","why":"为何这么分级","summary":"一句话摘要"}`。
- 去重键 `(name, summary)`；同一条不重复记。

### 启动（用户："开始监控/盯一会儿"）
1. 用户不描述固定时长，也**不要追问时长**；直接开启，靠用户回来手动结束。
2. 写 `watch_state.json`：`active=true, start=当前时间, next_due=0, events=[]`，job_id 先留空。
3. `CronCreate`：recurring=true，cron=`*/2 * * * *`，durable=false（会话级，窗口关掉即失效），prompt 用下面「轮询 prompt」。
4. 拿到返回的 job id → 写回 `watch_state.json` 的 `job_id`。
5. 回告用户：已开启、job id、检查间隔约 5–8 分钟随机、"回来对我说'我回来了'我就停并给汇总"。

### 轮询 prompt（每次心跳唤醒照做）
```
微信值守轮询（短时离开，随机间隔，不设截止）。严格按序：
1. 读 <skill-dir>/scripts/watch_state.json。
   - 若 active=false：把 events 按 kind 分级整理成中文汇总（urgent 在最前，
     每条"时间 会话名[级别] 摘要（判断理由）"；无事件说"期间无需要关注的消息"），
     调用 CronDelete 删除 job_id 对应任务（工具未加载先 ToolSearch 加载），
     输出"值守结束"+汇总，停止，不再做别的。
   - 若 当前时间 < next_due：本轮跳过，不 check 不 sweep 不碰微信，
     输出"心跳，未到检查时间"，返回。
2. 到检查时间：cd "<skill-dir>" 先运行 python "<skill-dir>/scripts/wxtool.py" config --show 读最新判读配置，
   再运行 python "<skill-dir>/scripts/wxtool.py" check。
   - NO_WINDOW/MINIMIZED 连续两轮 → python "<skill-dir>/scripts/wxtool.py" restore；仍失败 → 记 kind=window 事件。
   - state==CHANGED → python "<skill-dir>/scripts/wxtool.py" sweep --pages 4 --step 3，用视觉逐张读截图：
       · 对每条有变化/未读的会话，先按配置过滤群消息(优先级见「判读配置」)：
           ignore_groups 命中→跳过；focus_people→保留；
           focus_groups→保留(全记)；at_groups→仅@我/@所有人时保留；
           其他群按 group_policy：none→跳过，at_only→仅@时保留，all→保留。
       · 过滤后剩下的，命中(未读/红点/@)的【必做】点开看内容再判断：
           click 该会话 → shot --region chat 读最近几条具体内容 →
           基于【内容】定级(urgent/important/normal/noise)并写明 why(判断理由)，
           不要只看预览；"@所有人/@我但无关紧要"→判 noise，不记不提醒；
           重要的人发闲聊判 noise，不重要的人发紧急事判 urgent。
         读完点"文件传输助手"等无关会话再离开(避免停留导致新消息不产生红点)。
       · 若弹出需要键盘的安全验证 → 记 kind=window 事件，不要尝试绕过。
       · 与 events 已有条目去重后追加（含 t/name/kind/why/summary）。
       · 表情、时间戳变化不算新消息。
       · 【通知】若本轮有 urgent 事件，用浏览器自动化点云服务"响铃"按钮
         （见手册「通知：浏览器自动化」，语义定位非坐标；失败记 window 事件）。
   - state==UNCHANGED → 不 sweep。
3. 无论有无变化，更新 next_due = 当前epoch秒 + 随机整数(300,480)，写回文件。
   （当前epoch秒可用 python -c "import time;print(int(time.time()))" 取）
4. 响应末尾注明：值守任务 <job_id> 运行中，下次检查约 5–8 分钟后（随机）。
```
- 电脑睡眠/锁屏则 cron 不触发；提醒用户离开时别让电脑睡眠。

### 手动结束（用户回来："我回来了/停/别盯了"）—— 主要结束方式
1. 读 watch_state.json 拿 job_id → CronDelete 删除（工具未加载先 ToolSearch）；已自删则忽略。
2. 置 `active=false`。
3. 按 kind 分级输出 events 中文汇总（urgent 在最前，每条含判断理由）；无事件则告知"期间没有需要关注的消息"。

### 接口边界
- 监控侧产出 = `watch_state.json` 的 `events` 数组（含 kind + why）。
- 通知侧消费：urgent → 浏览器点响铃；其余级别不主动叫醒，仅在汇总里体现。
- 因此 events 要记全：时间、会话名、kind、判断理由、一句话摘要。

### 注意
- cron 是**会话级**：本会话窗口关掉任务就没了；让用户保持窗口开着（这也是一种结束方式）。
- recurring 任务 3 天后自动过期兜底（短时使用无影响）。
- 每轮心跳几乎零成本，只有到点且 check 有变化才 sweep+读图。
