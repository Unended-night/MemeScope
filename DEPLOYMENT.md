# 部署说明

MemeScope由FastAPI提供接口和构建后的前端页面。常规安装使用主分支源码和 `v2026.11.17`数据包；数据包内已配齐数据库、知识文件及原句查询资料。

## 环境

- Python 3.12
- Node.js 22或更新的LTS版本
- pnpm 11（可通过 `npm install --global pnpm@11`安装）
- Git

以下命令以Windows PowerShell为例，执行目录为项目根目录。

## 获取源码

```powershell
git clone https://github.com/Unended-night/MemeScope.git
Set-Location MemeScope
```

## 下载版本资料

[v2026.11.17 Release](<https://github.com/Unended-night/MemeScope/releases/tag/v2026.11.17>)提供以下附件。下载前登录具有仓库访问权限的GitHub账号。

| 附件 | 内容 |
|---|---|
| [数据包](<https://github.com/Unended-night/MemeScope/releases/download/v2026.11.17/MemeScope-data-v2026.11.17.zip>)（258 MiB） | 应用运行所需的完整业务数据库、原句查询数据库、知识JSON、原始工作表与标注材料。 |
| [研究包](<https://github.com/Unended-night/MemeScope/releases/download/v2026.11.17/MemeScope-research-v2026.11.17.zip>)（17 MiB） | 语境研读、判断与检查记录，以及完整回归测试所需的研究输入。 |
| [采集包](<https://github.com/Unended-night/MemeScope/releases/download/v2026.11.17/MemeScope-collection-v2026.11.17.zip>)（271 MiB） | 微博、贴吧及页面采集的任务进度、原始结果、响应、导入回执和覆盖报告。 |
| [SHA256清单](<https://github.com/Unended-night/MemeScope/releases/download/v2026.11.17/SHA256SUMS.txt>) | 三个ZIP的SHA256。 |

一般成员只需源码和数据包，即可运行系统、展示语料，并对已保存的文本和上下文做筛选、清洗与标注。数据包解压到项目根目录后即可使用。

研究包和采集包为可选资料：研究包用于追溯词义、关系判断的研读依据及运行完整测试；采集包用于核对原始响应、查看采集进度和继续采集。当前数据包作为固定版本提供，可随兼容的界面更新继续使用。

将所需ZIP和SHA256清单保存到项目根目录，核对已下载文件的校验值：

```powershell
foreach ($line in Get-Content -LiteralPath .\SHA256SUMS.txt) {
    $hash, $file = $line -split '\s+', 2
    if ((Test-Path -LiteralPath $file) -and
        (Get-FileHash -LiteralPath $file -Algorithm SHA256).Hash -ne $hash) {
        throw "校验失败：$file"
    }
}
```

ZIP内部已按项目相对路径组织。解压数据包至根目录：

```powershell
py -3.12 -m zipfile -e .\MemeScope-data-v2026.11.17.zip .
```

如已下载研究包或采集包，使用同样方式解压：

```powershell
py -3.12 -m zipfile -e .\MemeScope-research-v2026.11.17.zip .
py -3.12 -m zipfile -e .\MemeScope-collection-v2026.11.17.zip .
```

逐文件清单分别位于 `artifacts/releases/v2026.11.17/data/`、`artifacts/releases/v2026.11.17/research/`和 `artifacts/releases/v2026.11.17/collection/`。模型服务和采集登录在本机配置。

本版本业务主库含276,617条语料和185,756行词形命中，四张业务表及其索引完整保留。证据库完整保留十张表。证据与试点版本为 `ev1-6ddffd31cc434d30b0945af3fee4bf9c`，配套实现提交为 `9a6c603`。

## 安装依赖

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend run build
```

前端构建结果位于 `frontend/dist/`，由后端提供页面。

## 配置数据

所有路径均相对于项目根目录：

```text
data/
├─ memescope.sqlite3                 业务数据库，包含全部业务表
├─ catalog.json                      词条资料
├─ catalog_audit.json                词表导入检查
└─ semantic_review.json              逐义研读与关系

artifacts/
├─ evidence-snapshots/
│  ├─ CURRENT.json                   当前证据版本指针
│  └─ <版本ID>/
│     ├─ manifest.json                证据清单
│     └─ evidence.sqlite3             证据数据库，包含全部证据表
└─ evidence-pilot/
   └─ <相同版本ID>/
      ├─ manifest.json                试点清单
      ├─ cases.jsonl                  待复核案例
      ├─ reference_cases.json         研读参考
      ├─ review-template.json         标注模板
      └─ splits.json                  案例划分
```

业务数据库的固定路径为 `data/memescope.sqlite3`。业务库四张表、原句查询库十张表及各自索引均包含在数据包中，表结构见[项目结构](<STRUCTURE.md>)。

原句查询的数据版本由 `artifacts/evidence-snapshots/CURRENT.json`指定，与标注材料使用同一版本ID。知识JSON的原始字节参与SHA校验，应使用同一版本的配套文件。

数据库替换在应用和相关采集进程停止后进行，使用写入已完成的独立SQLite文件。WAL与SHM由SQLite运行时管理，不与另一版主库混用。

## 启动

```powershell
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8765
```

- 应用页面：http://127.0.0.1:8765
- 接口文档：http://127.0.0.1:8765/docs
- 停止服务：终端中按 `Ctrl+C`

## 配置模型与采集

本地规则模式可直接使用。模型分析通过页面设置配置服务地址、模型名称和API密钥，也可参考[环境模板](<.env.example>)。

采集工具采用独立环境，安装和操作见[MediaCrawler说明](<docs/MEDIACRAWLER.md>)、[微博采集说明](<docs/WEIBO_YEAR.md>)和[贴吧采集说明](<docs/TIEBA_YEAR.md>)。

## 检查运行结果

- 词典与图谱显示词条和关系。
- 数据状态与相应数据版本的记录数一致。
- 年度样本和原句可正常打开；安装采集包后可查看相应任务进度。

本版本数据状态应显示80,491条帖子和196,126条评论与回复。若显示空语料库，检查数据包是否解压到当前项目根目录，以及 `data/memescope.sqlite3`是否存在。

更新前端或依赖后，重新安装对应依赖、构建页面并重启后端。
