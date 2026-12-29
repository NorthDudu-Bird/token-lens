# ![Token Lens](docs/images/token-lens.svg)

<p align="center"><strong>在本机查看 Codex 每日用量、缓存命中率和输出速度，用三份回复比对模型指纹。</strong></p>

<p align="center">
  <a href="https://github.com/NorthDudu-Bird/token-lens/archive/refs/heads/main.zip"><strong>下载 ZIP</strong></a>
  · <a href="#快速安装">安装</a>
  · <a href="#用量仪表盘">仪表盘</a>
  · <a href="#模型指纹">模型指纹</a>
  · <a href="#常见问题">帮助</a>
</p>

![Token Lens 用量概览，展示今日总量、缓存命中率、七天趋势、吞吐量和单请求速度估算](docs/images/dashboard.png)

<p align="center"><sub>用量仪表盘 · 演示数据 · 每 5 秒刷新</sub></p>

## 快速安装

准备好 **Windows** 和 **Python 3.11 或更高版本**。想在 Codex 对话里调用插件，还需要支持 `codex plugin` 的 Codex 桌面版或原生 CLI。只想在浏览器里看本机日志，可以先单独运行面板。

### 1. 获取项目

[下载 ZIP](https://github.com/NorthDudu-Bird/token-lens/archive/refs/heads/main.zip) 并完整解压，保留 `.agents` 目录。在包含 `manage.py` 和 `requirements.txt` 的文件夹内打开 PowerShell。

<details>
<summary>也可以用 Git 克隆</summary>

```powershell
git clone https://github.com/NorthDudu-Bird/token-lens.git
Set-Location token-lens
```

</details>

### 2. 安装依赖并自检

```powershell
python --version
python -m pip install -r requirements.txt
python -B plugins/token-lens/app/lens.py doctor
```

自检中，`references` 为 `90` 表示已载入指纹库，`ui_files` 和 `compressed_logs` 应为 `true`。如果 `codex_cli` 为 `false`，仍可打开面板、查看已有日志和手动评分。

### 3. 选择启动方式

双击 `打开仪表盘.cmd` 或 `打开模型指纹.cmd` 即可**单独使用面板**。页面会在默认浏览器中打开，无需注册插件。

要**在 Codex 对话里调用**，请双击 `安装插件.cmd`，或在 PowerShell 中运行以下命令。

```powershell
python -B manage.py install
python -B manage.py check
```

安装器会先备份已有的 Codex 配置，再注册本地市场。**安装后请保留项目目录**。运行 `check` 时，`installed` 和 `enabled` 都为 `true` 即表示安装成功。新建一个 Codex 对话，试试下面的用法。

| 想做什么 | 可以直接对 Codex 说 |
| --- | --- |
| 打开图表 | 打开 Token Lens 的用量仪表盘。 |
| 直接查数字 | 用 Token Lens 比较今天和昨天的用量与缓存命中率。 |
| 查看上次结果 | 用 Token Lens 查看最近一次指纹检测的前三名。 |

<details>
<summary>命令行用法 · 启动面板、查看近 7 天统计和检测历史</summary>

```powershell
# 打开用量页
python -B plugins/token-lens/app/lens.py open

# 打开指纹页，等待确认后才取样
python -B plugins/token-lens/app/lens.py open --tab fingerprint

# 直接输出 JSON，无需打开浏览器
python -B plugins/token-lens/app/lens.py stats --days 7
python -B plugins/token-lens/app/lens.py history
```

</details>

## 用量仪表盘

在「每日趋势」里切换 **7 / 30 / 90 天**，用下拉菜单选择总量、未缓存输入、推理输出或命中率。「每日明细」里的 **导出全部 CSV** 会导出所有有记录的日期。

| 读数 | 怎样理解 |
| --- | --- |
| 总 Tokens | 输入加输出。缓存已计入输入，推理已计入输出，无需再加一次。 |
| 输入缓存命中率 | 缓存输入 ÷ 全部输入。看实际新增输入时，选择「未缓存输入」。 |
| 整体吞吐量 | 全部会话最近 60 秒记入日志的输出 ÷ 60。等待工具执行也会影响这个数字。 |
| 单请求速度估算 | 输出量 ÷（回合总时长 − 首个 Token 等待时间），按模型取近 7 天的中位数。 |
| 首个 Token 等待时间 | 从发出请求到收到首个 Token 的耗时。 |

上图的 **48.75 tok/s** 来自多个活跃会话，**41.62 tok/s** 则是所选模型近期的单请求中位数。后者只统计成功完成、计时有效且输出至少 100 tokens 的单请求回合。

## 模型指纹

![模型指纹页，左侧选择模型和推理强度，右侧显示三份回复的候选排名与库内置信度](docs/images/fingerprint.png)

<p align="center"><sub>左侧为自动取样入口，右侧为使用 Dubias 公开样本在本机算出的示例结果。</sub></p>

### 用 Codex 自动取样

1. 先用 ChatGPT 账号登录本机 Codex。在「模型指纹」中选择 **Codex 取样**。
2. 选好请求模型和推理强度，点击 **开始 3 次取样**，核对弹窗后确认。
3. 等待三题完成。右侧显示前四个候选及预期模型的排名，可保存 JSON 或回看检测历史。

> [!IMPORTANT]
> 确认取样后，插件会依次启动最多 3 个独立的 Codex 临时会话，消耗订阅额度。中途请点 **停止取样**，仅关闭页面不会取消任务。打开页面、查看历史和本机评分都不会触发取样。

### 手动粘贴回复

切到 **手动粘贴**，把三道题分别发给三个新对话。让模型直接写数字，避免调用代码或随机数工具。按题号粘贴原始回复，保留顺序和重复值，点击 **本机分析**。

<details>
<summary>展开查看手动粘贴的操作界面与有效样本要求</summary>

![手动模式下的三组目标个数、数字回复输入框和评分结果](docs/images/manual.png)

已有 Dubias 回复时，将每题的「目标个数」改成原题要求的数量。每份回复至少要有目标数量的 55%。一至两份有效回复可查看排名，三份有效回复才能计算库内置信度。

</details>

**如何理解结果？** [Dubias](https://lm.ikale.io/docs/principles/ranking/) 比较数字的出现频率、位置与顺序。示例里的 99.09% 是这组三份回复在 90 个候选中的相对匹配结果。相邻版本可能混淆，库外模型也可能得到高分。它不能证明旧对话使用了哪个后端，也不能判断推理能力是否下降。

## 常见问题

<details>
<summary>装好了，Codex 里为什么找不到插件？</summary>

在原项目目录运行 `python -B manage.py check`，确认 `token-lens@token-lens-local` 的 `installed` 和 `enabled` 都为 `true`。新建对话后可使用 `token-lens:token-dashboard` 和 `token-lens:model-fingerprint`。

如果提示找不到 Python 包，请核对安装依赖和运行插件时是否使用了同一个 Python。启动脚本依次查找 `TOKEN_LENS_PYTHON` 指定的解释器、项目内的 `.venv\Scripts\python.exe` 和 PATH 中的 `python.exe`。

</details>

<details>
<summary>为什么仪表盘没有数据，或数字和订阅额度对不上？</summary>

默认读取 `%USERPROFILE%\.codex` 下的 `sessions` 和 `archived_sessions`。如果设置了 `CODEX_HOME`，请确认它指向实际日志目录。其他设备、已删除日志和未落盘的临时会话可能缺失。Token 总量包含缓存，不能直接换算成订阅额度或费用。

</details>

<details>
<summary>数据存在哪里？关闭页面后服务会继续运行吗？</summary>

页面仅监听 `127.0.0.1`。指纹评分使用内置的 2026-12-27 参考库，不需要把回复或密钥交给 Dubias。最近 100 次完整检测摘要保存在 `%LOCALAPPDATA%\TokenLens\history.sqlite3`，不保存原始回答。没有正在运行的取样时，关闭所有页面约 5 分钟后服务会退出。

</details>

<details>
<summary>如何卸载或移动目录？</summary>

双击 `卸载插件.cmd` 并确认，或在原项目目录运行 `python -B manage.py remove`。卸载会移除插件和本地市场，保留 Codex 会话和检测摘要。如需清空摘要，请先在指纹页点击「清空历史」。移动目录时先卸载，移动后再安装。

</details>

---

[完整使用说明](使用说明.md) · [Dubias 开源项目](https://github.com/Ikaleio/dubias) · [第三方组件许可](plugins/token-lens/THIRD-PARTY-NOTICES.md) · [反馈问题](https://github.com/NorthDudu-Bird/token-lens/issues)
