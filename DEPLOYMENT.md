# MemeScope 部署与启动

以下步骤适用于 Windows PowerShell。先将项目完整解压到可写目录，例如 `D:\MemeScope`。在包含 `backend`、`frontend` 和 `requirements.txt` 的目录打开 PowerShell。成员成果中有较深的子目录，建议使用较短的解压路径。

## 首次运行

安装 [Python 3.12](https://www.python.org/downloads/windows/) 和 [Node.js](https://nodejs.org/zh-cn/download)（22.13 或以上的 LTS 版本，含 npm、npx）。首次安装依赖需要联网。下面的命令通过 npx 使用项目验证过的 pnpm 11.28.5，无需全局安装 pnpm。

### 1. 检查环境和数据

```powershell
py -3.12 --version
node --version
npx.cmd --version
Test-Path .\data\memescope.sqlite3
Test-Path .\data\catalog.json
Test-Path .\data\semantic_review.json
Test-Path .\data\research\manifest.json
Test-Path .\artifacts\evidence-snapshots\CURRENT.json
```

五项路径检查都应为 `True`。若有 `False`，先核对当前目录及下方的[运行数据](#运行数据)。缺少主库时启动服务可能创建空库，导致页面能打开却没有语料。

### 2. 安装依赖并构建前端

在项目根目录逐行执行。某一步报错时先解决该错误，再继续下一步。

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
npx.cmd --yes pnpm@11.28.5 --dir frontend install --frozen-lockfile
npx.cmd --yes pnpm@11.28.5 --dir frontend run build
```

这些命令会在本机生成 `.venv/`、`frontend/node_modules/` 和 `frontend/dist/`。构建成功后应有 `frontend/dist/index.html`。直接使用虚拟环境中的 Python，无需激活环境或调整 PowerShell 执行策略。

## 启动

首次构建成功后，以及日后重新运行时，在项目根目录执行这一条命令即可。

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

看到 `Application startup complete` 后，保持终端打开，用浏览器访问 [MemeScope 首页](http://127.0.0.1:8765/)。FastAPI 同时提供页面和接口，无需再启动前端开发服务器。按 `Ctrl+C` 停止服务。

## 检查运行结果

| 入口 | 预期结果 |
|---|---|
| [系统状态](http://127.0.0.1:8765/api/status) | 使用 `v2026.12.07` 数据时，`catalog_count` 为 150，`real_posts` 为 78433，`real_comments` 为 175281 |
| [词条浏览](http://127.0.0.1:8765/#catalog) | 可搜索“牛马”，查看词义与用法 |
| [年度对比](http://127.0.0.1:8765/#catalog/annual/wb) | 可切换微博、贴吧、知乎并查看曲线和明细 |
| [原句检索](http://127.0.0.1:8765/#catalog/evidence) | 可查看原句、上下文和同文共现 |
| [图谱与研究](http://127.0.0.1:8765/#atlas) | 默认显示 183 个节点和 471 条关系，可通过下方的成因社区筛选 |
| [语境分析](http://127.0.0.1:8765/#analysis) | 未配置模型时提示先配置，其他页面仍可使用 |

## 配置语境分析（可选）

1. 点击「模型设置」，填写火山方舟 [Responses API](https://www.volcengine.com/docs/82379/1569618) 地址 `https://ark.cn-beijing.volces.com/api/v3/responses`。
2. 填写账户已开通的模型或推理接入点 ID，以及自己的 API 密钥。模型 ID 示例为 `deepseek-v4-1-flash-261017`。
3. 点击「测试连接」。测试会发送固定例句，不会保存设置。成功后点击「保存配置」，关闭设置窗口。
4. 在「语境分析」输入“对面是人机吗？”，补充“这是游戏训练局，对手由电脑控制。”，点击「识别句子含义」查看结果。

连接测试和识别会调用外部模型服务，可能产生费用。请勿提交敏感文本。配置保存在本机项目根目录的 `.env` 中，请勿分享该文件。手动配置时可参考 [.env.example](.env.example)。

## 运行数据

带数据的源码包可直接使用包内数据，无需重新采集或生成词表。仅取得 Git 仓库源码时，数据库和证据资料需另行补齐。

| 相对路径 | 用途 |
|---|---|
| `data/memescope.sqlite3` | 主库，保存语料、词形命中、标记和统计所需数据 |
| `data/catalog.json` | 后端启动和词条匹配所需的词表 |
| `data/semantic_review.json` | 逐义研读与关系资料，原句查询会校验其版本 |
| `data/research/` | 六份研究 JSON 和 `manifest.json`，图谱和研究接口按清单校验 |
| `data/weibo_year/state.json` | 微博年度任务范围和覆盖统计。缺失时请选择「全部年度真实样本」 |
| `artifacts/evidence-snapshots/` | `CURRENT.json` 指向的版本目录内应有 `manifest.json` 和 `evidence.sqlite3` |
| `artifacts/evidence-pilot/` | 同一版本目录下的 `manifest.json`、`cases.jsonl`、`reference_cases.json`、`review-template.json`、`splits.json` |

### 下载版本资料

**仅在缺少运行数据时使用。** 有仓库访问权限的用户可从 [v2026.12.07 发布页](https://github.com/Unended-night/MemeScope/releases/tag/v2026.12.07) 获取 `MemeScope-data-v2026.12.07.zip` 和 `SHA256SUMS.txt`。用 `Get-FileHash .\MemeScope-data-v2026.12.07.zip -Algorithm SHA256` 核对清单中的对应值。停止服务后，将数据包解压到单独的空目录，再按上表相对路径补齐所需文件。已有数据请先备份。

该数据包提供主库、词表、研读、证据库和标注试点。`data/research/` 来自项目源码。微博年度任务文件未包含在该数据包中。无需安装第三方采集工具来浏览已保存的样本。

## 常见问题

| 现象 | 处理方法 |
|---|---|
| 找不到 `py` | 若 `python --version` 显示 3.12，可把命令中的 `py -3.12` 替换为 `python` |
| 虚拟环境提示 `No module named pip` | 执行 `.\.venv\Scripts\python.exe -m ensurepip --upgrade`，再安装 Python 依赖 |
| pnpm 报 `packages field missing or empty` | 确认 Node.js 版本满足要求，使用上面的 `npx.cmd` 命令指定 pnpm 版本 |
| 首页提示「前端尚未构建」 | 在项目根目录完成前端安装和构建，确认 `frontend/dist/index.html` 存在后刷新页面 |
| 原句检索提示版本不一致 | 按同一版本恢复词表、研读 JSON 和证据快照。重新格式化 JSON 或转换换行符也会改变文件校验值 |
| 图谱无法加载 | 检查 `data/research/` 中的 `manifest.json`、`community-graph.json` 和 `meme-features.json` 是否配套 |
| 服务提示 8765 端口已占用 | 先检查首页是否已有实例在运行，避免重复启动 |

## 修改源码后

修改前端代码后重新执行 `npx.cmd --yes pnpm@11.28.5 --dir frontend run build` 并刷新浏览器。修改后端代码后重启服务。依赖清单有变化时先重新安装相应依赖。

需要检查源码时，可在根目录运行以下测试。部分采集回归测试依赖历史采集材料，缺失时可能跳过或无法执行。运行系统无需先执行测试。

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
npx.cmd --yes pnpm@11.28.5 --dir frontend run test
```
