# 微信值守轮询(短时离开, 随机间隔, 不设截止)

严格按序执行, 一轮做完后退出(由你用的调度机制再次唤醒)。

1. 读状态: `python "<skill-dir>/scripts/wxtool.py" state --show`
   - 若 `active=false`: 把 `events` 中涉及用户的消息(@我/私聊提问/需要回应)逐条列出"时间 会话名 原消息摘要"并附你构思的回复草稿(可给 1–2 个语气选项; 草稿只交给用户, 绝不自行发到微信; 无此类消息说"期间无需要回复的消息"), 用你自己的方式取消你建立的调度任务/定时器/进程(具体工具由你决定, 本 skill 不假设), 输出"值守结束"+上述回复草稿, 停止。
   - 检查 `last_beat`: 若距今 >900s, 在响应里注明"心跳曾中断, 可能漏看消息"。
   - 若 当前时间 < `next_due`: 本轮跳过, 不 check 不 sweep 不碰微信, 输出"心跳, 未到检查时间", 返回。

2. 到检查时间: 先 `python "<skill-dir>/scripts/wxtool.py" config --show` 读最新判读配置, 再 `python "<skill-dir>/scripts/wxtool.py" check`。
   - `check` 会在用户空闲且符合交互限制时恢复最小化窗口、切换前台并验证。若返回 `MINIMIZED`、`FOREGROUND_BLOCKED`、用户正在使用或其他恢复失败, 保留待处理标记, 稍后重试, 不要将本轮标记为已完成; 持续失败记 kind=window 事件。`NO_WINDOW` 表示找不到微信窗口, 不要假装恢复成功。
   - `state==CHANGED` → `wxtool.py sweep --pages 60 --step 2`, 先逐张读完全部截图，再执行其他截图命令，以免清理掉较早的页面。若返回 INPUT_INTERRUPTED，停止本轮交互，保留待处理状态。**必须确认输出 `top_reached=true`、`returned_top=true`、`reached_bottom=true`**: 有未读的会话不会自动浮到顶部, 只滑几屏会漏掉列表深处的未读。若 `reached_bottom=false`, 增大 `--pages` 后再扫(原样重试仍从顶部开始, 无法跨过页数预算); 仍失败记 kind=window 事件。若 `returned_top=false`, 不要按截图坐标点击, 先用受护栏限制的 `scroll --dir up` 与 `shot --region list` 确认当前位置。
     · 对每条有变化/未读的会话, 先按配置过滤群(优先级见 SKILL.md「判读配置」): ignore_groups 命中→跳过; focus_people→保留; focus_groups→保留(全记); at_groups→仅@我/@所有人时保留; 其他群按 group_policy(none→跳过 / at_only→仅@ / all→保留)。
     · 过滤后剩下且命中(未读/红点/@)的【必做】点开看内容再判断: `click` → `shot --region chat` 读最近几条具体内容 → 基于【内容】定级(urgent/important/normal/noise)并写明 why, 不要只看预览; "@所有人/@我但无关紧要"判 noise 不记不提醒; 重要的人发闲聊判 noise, 不重要的人发紧急事判 urgent。读完点"文件传输助手"等无关会话再离开。
     · 若弹出需要键盘的安全验证 → 记 kind=window 事件, 不要尝试绕过。
     · 用 `wxtool.py state --add-event '<JSON>'` 追加事件(含 t/name/kind/why/summary), 命令自带 (name,summary) 去重; 表情、时间戳变化不算新消息。
     · 【通知】若本轮有 urgent 事件, 按 SKILL.md「通知」用浏览器自动化点云服务响铃按钮(语义定位非坐标)。失败则依次降级: ①再试一次(确认登录态)②本地蜂鸣 `wxtool.py alarm --seconds 60`(仅用户在电脑旁时有效)③记 kind=window 事件说明"通知失败原因", 绝不假装成功。
   - `state==UNCHANGED` → 不 sweep。
   - 扫描与处理【全部成功】后: `wxtool.py check --ack <pending_token>` 确认本轮(失败/提前结束都不要确认, 待处理标记会保留供下轮重试)。

3. 无论有无变化, 最后调用 `python "<skill-dir>/scripts/wxtool.py" release` 释放防重入锁与遗留标记(用 Python 删除, 不要用 shell rm, 会被审批策略拦截); 失败/提前结束也要调用。只有输出 `ok=true` 才算释放成功; 若 `ok=false`, 按 `failed` 重试并在本轮结果中如实说明。然后更新门控: `python "<skill-dir>/scripts/wxtool.py" state --next-due <当前epoch秒 + 随机整数(300,480)>`
   (当前 epoch 秒可用 `python -c "import time;print(int(time.time()))"` 取; 随机区间按用户偏好, 勿改密)。

4. 响应末尾注明: 值守任务运行中, 下次检查约 5–8 分钟后(随机)。一轮结束即退出, 不要自己 while 循环。
