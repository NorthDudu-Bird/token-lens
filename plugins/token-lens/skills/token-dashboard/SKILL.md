---
name: token-dashboard
description: 打开 Token Lens 的 Codex 用量仪表盘，或查询这台电脑的每日 Token、缓存命中率、最近吞吐量、单请求速度估算与首 Token 等待时间。适用于用户明确问 Codex 用量或速度的场景。
---

# Token Lens 用量

以当前 SKILL.md 所在目录为基准，把 `../../app/lens.py` 解析成绝对路径。通过命令行运行插件，勿把项目工作目录误作插件目录。Windows 上优先使用已装好依赖的 Python 3.11+，若已设置 `TOKEN_LENS_PYTHON`，请优先使用该环境变量指向的解释器。

- 用户要打开面板时，运行 `python -B "<绝对路径>/lens.py" open`。返回输出的本机链接。它会自动启动服务并打开浏览器，关闭页面约 5 分钟后退出。
- 用户只问数字时，运行 `python -B "<绝对路径>/lens.py" stats --days 2`，根据问题调整天数（1 到 366）。默认直接回答，不必打开浏览器。报告本机日期，有 skipped 或 bad 时说明覆盖范围。用量包含缓存和推理，不能直接兑换额度。无记录与零使用量无法完全区分。
- output_per_second_60s 是所有会话最近 60 秒入账输出的平均值。estimates 依据过去 7 天完成且输出至少 100 tokens 的单请求回合，列出每个模型的样本数 n、扣除首 token 等待后的估算速度中位数 speed、等待秒数中位数 ttft。没有样本时不要推断模型速度。
- 用户想查模型指纹时可用 `open --tab fingerprint`。查看统计不需要发起模型请求。
