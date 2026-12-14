# 部署说明

MemeScope由FastAPI提供接口和构建后的前端页面。常规安装使用主分支源码和 `v2026.12.07`数据包；包含当前业务数据库、知识文件和既有冻结原句查询资料。代码或数据更新不会自动启动采集。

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

[v2026.12.07 Release](<https://github.com/Unended-night/MemeScope/releases/tag/v2026.12.07>)提供以下附件。下载前登录具有仓库访问权限的GitHub账号。

| 附件 | 内容 |
|---|---|
| [数据包](<https://github.com/Unended-night/MemeScope/releases/download/v2026.12.07/MemeScope-data-v2026.12.07.zip>)（约291 MiB） | 完整当前业务数据库、知识JSON、工作表，以及原有冻结原句查询库和标注试点，共15个文件。 |
| [数据状态](<https://github.com/Unended-night/MemeScope/releases/download/v2026.12.07/data-summary.json>) | 平台与类型计数、上版增量、表行数、完整性校验和使用边界。 |
| [SHA256清单](<https://github.com/Unended-night/MemeScope/releases/download/v2026.12.07/SHA256SUMS.txt>) | 本次数据ZIP与数据状态JSON的SHA256。 |

一般成员只需源码和数据包，即可运行系统、展示语料，并对已保存的文本和上下文做筛选、清洗与标注。数据包解压到项目根目录后即可使用。

本次只更新运行数据包，不发布新的研究包或原始采集包。历史可选资料仍见[v2026.11.19.2 Release](<https://github.com/Unended-night/MemeScope/releases/tag/v2026.11.19.2>)：研究包用于追溯研读依据及完整测试输入，采集包保留此前微博、贴吧的归档。它们不包含本次新增知乎、小红书、快手记录的完整原始回执；主库metadata中的来源路径不等于这些文件已随本数据包分发。下载历史附件时使用其对应版本的SHA256清单。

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
py -3.12 -m zipfile -e .\MemeScope-data-v2026.12.07.zip .
```

本次逐文件SHA256清单位于`artifacts/releases/v2026.12.07/data/manifest.json`，同目录的`data-summary.json`保存统计口径。模型服务和采集登录保存在本机；数据包不包含浏览器profile、Cookie、原始调试抓包或自动启动采集配置。

业务主库包含253,714条语料、476,635行词形命中，五张表和索引完整保留。其中105,902条记录有词形命中，不能把总入库量视为已确认含梗量。相较上一正式数据包`v2026.11.19.2`，按记录ID新增30,035条、旧记录删除0条。

证据库十张表与试点仍为`ev1-6ddffd31cc434d30b0945af3fee4bf9c`，本次未重建，不覆盖新增平台的完整证据。它是旧版冻结派生数据，不应将其计数误称为当前主库计数。

## 安装依赖

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend run build
```

图谱和研究图表所需的 `data/research/` 已随源码提供，保留此目录即可，不需要安装或打开成员 HTML。原作归档 `research_originals/` 可从运行环境中省略，离线更新方法见[归档说明](<research_originals/README.md>)。

前端构建结果位于 `frontend/dist/`，由后端提供页面。

## 配置数据

所有路径均相对于项目根目录：

```text
data/
├─ research/                         随源码提供的图谱、研究 JSON 及清单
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

业务数据库的固定路径为 `data/memescope.sqlite3`。业务库五张表、原句查询库十张表及各自索引均包含在数据包中，表结构见[项目结构](<STRUCTURE.md>)。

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

语境分析需要配置模型服务。在「模型设置」中填写火山方舟 Responses API 地址、模型或推理接入点 ID 和 API 密钥，测试连接后保存。也可参考[环境模板](<.env.example>)。

采集工具采用独立环境，安装和操作见[MediaCrawler说明](<docs/MEDIACRAWLER.md>)、[微博采集说明](<docs/WEIBO_YEAR.md>)和[贴吧采集说明](<docs/TIEBA_YEAR.md>)。

## 检查运行结果

- 词典与图谱显示词条和关系。
- 数据状态与相应数据版本的记录数一致。
- 年度样本和原句可正常打开；安装采集包后可查看相应任务进度。

本版本业务主库数据状态应显示78,433条帖子／作品／回答／文章和175,281条评论与回复；原句查询的冻结版本计数另算。若显示空语料库，检查数据包是否解压到当前项目根目录，以及 `data/memescope.sqlite3`是否存在。

更新前端或依赖后，重新安装对应依赖、构建页面并重启后端。
