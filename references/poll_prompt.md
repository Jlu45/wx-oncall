# 微信值守轮询(短时离开, 随机间隔, 不设截止)

严格按序执行, 一轮做完后退出(由你用的调度机制再次唤醒)。

1. 读状态: `python "<skill-dir>/scripts/wxtool.py" state --show`
   - 若 `active=false`: 把 `events` 中涉及用户的消息(@我/私聊提问/需要回应)逐条列出"时间 会话名 原消息摘要"并附你构思的回复草稿(可给 1–2 个语气选项; 草稿只交给用户, 绝不自行发到微信; 无此类消息说"期间无需要回复的消息"), 用你自己的方式取消你建立的调度任务/定时器/进程(具体工具由你决定, 本 skill 不假设), 输出"值守结束"+上述回复草稿, 停止。
   - 检查 `last_beat`: 若距今 >900s, 在响应里注明"心跳曾中断, 可能漏看消息"。
   - 若 当前时间 < `next_due`: 本轮跳过, 不 check 不 sweep 不碰微信, 输出"心跳, 未到检查时间", 返回。

2. 到检查时间: 先 `python "<skill-dir>/scripts/wxtool.py" config --show` 读最新判读配置, 再 `python "<skill-dir>/scripts/wxtool.py" check`。
   - `check` 会在用户空闲且符合交互限制时恢复最小化窗口、切换前台并验证。若返回 `MINIMIZED`、`FOREGROUND_BLOCKED`、用户正在使用或其他恢复失败, 保留待处理标记, 稍后重试, 不要将本轮标记为已完成; 持续失败记 kind=window 事件。`NO_WINDOW` 表示找不到微信窗口, 不要假装恢复成功。
   - **后台预览**：若 `unread` 返回 `PREVIEW_ONLY`，先逐张读列表截图，记录与用户有关的可见线索，注明“预览，正文未核实”。此分支优先于后续点击和通知规则。禁止按预览点击、响铃或执行 ACK。跳到本轮清理与重排，解锁后再核实正文。`NO_SCROLL_PROOF` 表示未证实滚动，不能据此判断没有消息。 桌面状态变化、截图无效、窗口最小化或布局无法识别时停止交互，保留待处理状态。
   - `state==CHANGED` → 优先执行 `wxtool.py unread`，双击左栏聊天图标循环定位数字未读，最多 12 次，附近补扫 3 屏。读完所有截图并去重，回到顶部一次不代表循环结束。免打扰群可能不参与跳转，不能声称全列表覆盖。CYCLE 或 NO_BADGE 且读图核对成功后才可继续。STALLED、LIMIT、LAYOUT_UNKNOWN 或数量不符时保留待处理并报告，勿无限重试。点击前重新截图定位，必要时 `unread --next` 跳一次获取新截图，不使用旧坐标。只有用户明确要求完整扫描才用 `sweep`。
     · 对每条有变化/未读的会话, 先按配置过滤群(优先级见 SKILL.md「判读配置」): ignore_groups 命中→跳过; focus_people→保留; focus_groups→保留(全记); at_groups→仅@我/@所有人时保留; 其他群按 group_policy(none→跳过 / at_only→仅@ / all→保留)。
     · 过滤后剩下且命中(未读/红点/@)的【必做】点开看内容再判断: `click` → `shot --region chat` 读最近几条具体内容 → 基于【内容】定级(urgent/important/normal/noise)并写明 why, 不要只看预览; "@所有人/@我但无关紧要"判 noise 不记不提醒; 重要的人发闲聊判 noise, 不重要的人发紧急事判 urgent。读完点"文件传输助手"等无关会话再离开。
     · 若弹出需要键盘的安全验证 → 记 kind=window 事件, 不要尝试绕过。
     · 用 `wxtool.py state --add-event '<JSON>'` 追加事件(含 t/name/kind/why/summary), 命令自带 (name,summary) 去重; 表情、时间戳变化不算新消息。
     · 【通知】若本轮有 urgent 事件, 按 SKILL.md「通知」用浏览器自动化点云服务响铃按钮(语义定位非坐标)。「等待播放」只记录为待播放，不重复触发，不能报告已响铃。失败则依次降级: ①明确未提交时核对登录态再试一次②本地蜂鸣 `wxtool.py alarm --seconds 60`(仅用户在电脑旁时有效)③记 kind=window 事件说明"通知失败原因", 绝不假装成功。
   - `state==UNCHANGED` → 不 sweep。
   - 扫描与处理【全部成功】后: `wxtool.py check --ack <pending_token> --partial` 确认本轮(失败/提前结束都不要确认, 待处理标记会保留供下轮重试)。

3. 无论有无变化, 最后调用 `python "<skill-dir>/scripts/wxtool.py" release` 释放防重入锁与遗留标记(用 Python 删除, 不要用 shell rm, 会被审批策略拦截); 失败/提前结束也要调用。只有输出 `ok=true` 才算释放成功; 若 `ok=false`, 按 `failed` 重试并在本轮结果中如实说明。然后更新门控: `python "<skill-dir>/scripts/wxtool.py" state --next-due <当前epoch秒 + 随机整数(300,480)>`
   (当前 epoch 秒可用 `python -c "import time;print(int(time.time()))"` 取; 随机区间按用户偏好, 勿改密)。

4. 响应末尾注明: 值守任务运行中, 下次检查约 5–8 分钟后(随机)。一轮结束即退出, 不要自己 while 循环。
