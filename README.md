# Token Lens

Windows 本地 Codex 插件，集中查看每日 Token 用量、缓存命中率、输出速度和模型行为指纹。

| 功能 | 内容 |
| --- | --- |
| 用量概览 | 今日输入、输出、缓存、推理和会话数，7 天、30 天和 90 天趋势，CSV 导出 |
| 速度分析 | 近 60 秒整体吞吐量、最近 15 分钟曲线、7 天内单请求估算速度与首 Token 等待中位数 |
| 模型指纹 | 手动粘贴或用 Codex CLI 获取三份回复，通过本机 Dubias 参考库进行匹配 |
| 检测历史 | 保存最近 100 份完整摘要，查看前四名、预期型号的排名和库内置信度，支持导出 JSON |

## 安装

需要 Windows、Python 3.11 及以上版本、支持本地插件市场的 Codex 桌面版或原生 CLI。下载或克隆完整仓库后，在项目根目录运行以下命令。

```powershell
python -m pip install -r requirements.txt
python -B plugins/token-lens/app/lens.py doctor
python -B manage.py install
```

安装器注册本地市场 `token-lens-local` 并启用 `token-lens`，已有的 Codex 配置会先备份。请保留仓库目录。使用虚拟环境时，可以将环境变量 `TOKEN_LENS_PYTHON` 设为该环境中 Python 可执行文件的绝对路径。

## 使用

在 Codex 新会话中说「打开 Token Lens 用量仪表盘」「查看今天的缓存命中率」或「打开模型指纹检测」。也可以双击 `打开仪表盘.cmd` 和 `打开模型指纹.cmd`，或单独启动本机面板。

```powershell
python -B plugins/token-lens/app/lens.py open
python -B plugins/token-lens/app/lens.py open --tab fingerprint
python -B plugins/token-lens/app/lens.py stats --days 7
```

## 数据和限制

- 页面只监听 `127.0.0.1`，图表每 5 秒刷新。用量来自本机的 Codex 会话和归档日志，无法覆盖其他设备或未记录的临时请求。缓存输入已包含在输入中，推理输出已包含在输出中。
- 只有在指纹页确认自动取样后，才会使用本机的 ChatGPT 登录发起最多三次独立 Codex CLI 请求，消耗订阅额度。手动粘贴和指纹评分在本机完成。检测历史不保存原始回答。
- 内置 [Dubias](https://github.com/Ikaleio/dubias) 的 2026-12-27 参考库。置信度仅反映库内候选的相对匹配情况，无法认证后端身份、判断推理预算或衡量能力变化。

卸载可运行 `python -B manage.py remove`。更多信息见[使用说明](使用说明.md)和[第三方组件许可](plugins/token-lens/THIRD-PARTY-NOTICES.md)。
