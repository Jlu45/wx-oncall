# 微信值守 · wx-oncall

> 人离开电脑(午睡 / 打球 / 开会)时,让 AI agent 替你盯 Windows 微信;有真正重要的消息,就让手机**系统级响铃**叫醒你。

![platform](https://img.shields.io/badge/platform-Windows-blue) ![python](https://img.shields.io/badge/python-3.10%2B-green) ![license](https://img.shields.io/badge/license-MIT-lightgrey) ![mode](https://img.shields.io/badge/mode-read--only-success) [English](README.en.md)

## 功能

- **通用 Skill**:不绑定任何 agent、CLI 或桌面端,调度方式由 agent 自行适配。
- **只读**:仅截图、滚动会话列表、点开会话查看,从不输入文字、不发送消息。
- **视觉判断**:不用 OCR,由 agent 读截图,按消息**内容**而非发送者身份判断重要性。
- **自动扫描**:变化预筛(无变化不打扰 agent),有变化时自动滑动并逐屏截图,覆盖屏外会话。
- **分级通知**:urgent 级通过手机厂商云服务"查找设备"响铃(静音也响);其余级别进入离开期间汇总。
- **低频与风控**:随机间隔检查、每日上限、用户使用电脑时自动让行、遇安全验证即停。
- **状态与自检**:原子读写的状态/配置、心跳看门狗、一键 `doctor` 自检、截图自动清理。
- **离开汇总**:用户回来后输出按级别排序的中文汇总。

## 环境要求

Windows 10/11、Windows 微信 4.x(保持登录)、Python 3.10+(`pip install -r requirements.txt`)、agent 具备浏览器自动化能力。

## 使用

1. 将本仓库放入 agent 的 skills 目录(或让 agent 读取 `SKILL.md`)。
2. 对 agent 说"初始化微信值守",完成云服务登录与微信截图测试。
3. 离开时说"开始监控",回来说"我回来了"。

详细流程、命令、配置与调度接口见 [SKILL.md](SKILL.md) 与 `references/`。

## 隐私与限制

- 截图仅存本地并自动清理;配置与状态文件不入库。
- ⚠️ agent 读图意味着截图内容会发送给其所用的大模型服务,敏感会话可在配置中屏蔽。
- 响铃只点击云服务按钮,不发送任何聊天内容;账号密码/验证码不落盘。
- 仅支持 Windows 微信 4.x;电脑睡眠/锁屏时无法值守;视觉判断可能误判,**不要作为关键事务的唯一保障**。

## 免责声明

仅用于个人对自己账号的辅助提醒,通过模拟人工查看窗口实现,不解密数据库、不提取密钥、不 hook 进程、不自动发送消息。请遵守微信服务条款及当地法律,风险自担。

## License

MIT