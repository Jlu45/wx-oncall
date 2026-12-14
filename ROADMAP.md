# 优化规划 (ROADMAP)

## 已发现的问题与处理

| # | 问题 | 严重度 | 状态 |
|---|---|---|---|
| 1 | README 声称"不上传任何服务"不准确 | 高 | 已修:如实说明读图会发给模型服务商 |
| 2 | 心跳周期与文档不一致 | 中 | 已修:周期唤醒 + next_due 门控,文档统一 |
| 3 | 强绑定具体 agent 的定时工具 | 中 | 已修:改为通用接口(状态文件+state 命令+轮询 prompt),调度方式由 agent 自选;`watch_daemon.py` 仅作可选辅助 |
| 4 | 单点通知:只有"手机响铃" | 中 | 已修:失败降级链(重试 → 本地蜂鸣 → window 事件告知) |
| 5 | 坐标写死(list_box 等) | 中 | 已修:`wxtool.py calibrate` 按比例+亮度梯度校准 |
| 6 | 无自检命令 | 中 | 已修:`wxtool.py doctor` 一键自检 |
| 7 | 状态/配置 JSON 非原子写入、无 schema | 低 | 已修:统一 atomic_dump + `state`/`config` 命令 |
| 8 | 截图不清理 | 低 | 已修:自动清理最近 40 张 / 24h + `purge` |
| 9 | 红点检测靠固定 RGB 阈值 | 低 | 已修:相对红通道差值,自适应明暗主题 |
| 10 | 无 LICENSE / requirements / 版本号 / 测试 | 低 | 已修:LICENSE、requirements、VERSION=1.1.0、9 个单测 |
| 11 | SKILL.md 26KB 过长 | 中 | 已修:主文件 6.6KB,细节拆到 6 个 reference 按需加载 |
| 12 | 没有日志与失败告警 | 中 | 已修:`last_beat` 看门狗 + `watch_daemon.log` |

## 阶段规划

### P0 (已完成)
- [x] README 重写(隐私说明、免责声明、流程图、限制)
- [x] 补 LICENSE、requirements.txt,忽略 wxtool_config.json
- [x] `wxtool.py doctor`:一键自检(Python/依赖/DPI/窗口/截图/红点/空闲/配置/目录)
- [x] 截图自动清理(最近 40 张 / 24h)+ `purge`
- [x] 状态文件原子写入(临时文件 + fsync + os.replace);新增 `state` 命令

### P1 (已完成)
- [x] SKILL.md 瘦身:主文件 6.6KB,初始化/通知/判读/调度拆到 references/ 按需加载
- [x] 通用调度方案:状态文件 + state 命令 + 轮询 prompt,调度方式由 agent 自选;`watch_daemon.py` 为不绑定 agent 的可选辅助(--cmd/--dry-run/--quiet)
- [x] 心跳看门狗:`last_beat` 每次循环刷新,>900s 提示可能漏看
- [x] 通知多通道兜底:云响铃失败 → 重试 → 本地蜂鸣 → window 事件告知(只发"失败原因"不带聊天内容)
- [x] 窗口布局自动校准 `wxtool.py calibrate`(比例 + 亮度梯度,生成 verify_shot)

### P2 (已完成)
- [x] 红点检测支持深色模式(相对红通道差值 + `red_ratio`/`red_min` 可调)
- [x] 本地预过滤:优先 `shot --region list/chat` 裁剪后再交模型,减少隐私暴露(已写入文档)
- [x] 免打扰时段:`watch_daemon.py --quiet HH:MM-HH:MM`
- [x] 单元测试(9 个:红点明暗主题/灰点、box、原子 IO、截图清理)
- [x] 英文 README + 示例配置 `watch_config.example.json`
- [x] Release 版本号(VERSION=1.1.0)

### 后续可做(未排期)
- [ ] 按联系人/群的分级规则 DSL(当前用 focus/at/ignore + group_policy 已够用)
- [x] GitHub Actions 跑编译检查 + unittest
- [ ] CHANGELOG / 正式 Release tag
- [ ] 通知兜底通道再扩展(Bark/ntfy/企业微信机器人)——需用户选定且注意后台保活

## 合规与风险
- 保持"只读 + 模拟人工"边界;任何自动回复/发消息功能应作为独立可选模块并明示风险。
- 不做数据库解密、密钥提取、进程 hook(腾讯 2026-01 DMCA 的主要打击面)。

