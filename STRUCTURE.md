# 项目结构

项目由后端、前端、数据处理工具和研究资料组成。下面列出主要目录与文件；`<版本ID>`、`<任务ID>`表示按版本或任务划分的子目录。

## 目录

```text
MemeScope/
├─ backend/                          后端接口与数据处理
│  ├─ main.py                        FastAPI入口与前端页面服务
│  ├─ store.py                       业务库、导入、查询与词形匹配
│  ├─ annual.py                      年度统计和例帖查询
│  ├─ evidence.py                    固定版本证据查询
│  ├─ reviewed_examples.py           标注试点和研读参考
│  ├─ semantics.py                   规则与模型分析
│  ├─ community.py、research.py       读取图谱和研究 JSON，核对版本清单
│  ├─ annotation_stats.py            库内标记统计
│  ├─ semantic_review.py             词条研读和关系读取
│  ├─ crawler.py                     页面采集任务管理
│  ├─ collection_plan.py             采集计划
│  ├─ collector_safety.py            请求节奏与停止条件
│  ├─ mediacrawler_guard.py           第三方采集工具接入
│  ├─ window_sampling.py             时间窗样本统计
│  ├─ weibo_aliases.py                微博检索别名
│  └─ read_cache.py                   读取结果缓存
├─ frontend/                         React与TypeScript工程
│  ├─ src/                           页面、组件、接口类型与样式
│  │  ├─ App.tsx、main.tsx            应用入口
│  │  ├─ Catalog.tsx                 梗词典
│  │  ├─ CommunityAtlas.tsx          社区关系图谱
│  │  ├─ CommunityCanvas.tsx         图谱绘制与节点交互
│  │  ├─ Analysis.tsx                文本分析
│  │  ├─ Annual*.tsx                 年度统计与月度证据
│  │  ├─ CorpusEvidence.tsx          原句与共现浏览
│  │  ├─ SemanticReview*.tsx         研读和标注界面
│  │  └─ Dialogs.tsx、api.ts等        设置、导入、采集与接口调用
│  ├─ tests/                         前端行为测试
│  ├─ public/                        图标等静态资源
│  ├─ package.json、pnpm-lock.yaml    依赖与版本锁定
│  └─ vite.config.ts、tsconfig*.json  构建与类型检查
├─ scripts/                          正式运行与数据工具
│  ├─ start.ps1                      启动应用
│  ├─ setup_mediacrawler.ps1          安装采集工具
│  ├─ extract_research_data.py       从归档离线提取或核对展示数据
│  ├─ build_catalog.py               从工作表构建词表
│  ├─ compile_semantic_review.py      编译研读结果
│  ├─ build_evidence_snapshot.py      构建证据数据库
│  ├─ prepare_evidence_pilot.py       准备标注试点
│  ├─ run_weibo*.py、run_tieba*.py     平台采集
│  ├─ supervise_tieba_campaign.py     任务监督与恢复
│  ├─ import_*.py                    标准化与导入
│  ├─ export_*.py、package_*.py        导出与打包
│  └─ audit_*、verify_*、browser_*等  来源核对与验证
├─ tests/                            后端、数据库和数据处理测试
├─ docs/                             设计、研究方法与实施记录
├─ research_originals/               成员交付原件，不在应用运行时读取
│  ├─ zuoyihan/                      result、lifecycle_analysis、complete_data
│  └─ liyingbao/                     独立图谱及其资源、特征工作簿
├─ data/                             业务数据和采集记录
│  ├─ research/                      展示用六份 JSON 和 SHA256 清单（随源码提供）
│  ├─ memescope.sqlite3              业务主库
│  ├─ catalog.json                   原始词表
│  ├─ catalog_audit.json              词表导入检查
│  ├─ semantic_review.json            逐义研读与关系知识
│  ├─ weibo_year/                    检索进度、页记录和响应抽取
│  ├─ tieba_year/                    任务进度、回执、响应与报告
│  └─ crawler/<任务ID>/               页面采集任务资料
├─ artifacts/                        研究资料与回归输入
│  ├─ evidence-snapshots/             证据清单、版本指针与数据库
│  ├─ evidence-pilot/                 标注案例、参考、模板与划分
│  ├─ semantic-review-20261029/        研读材料、判断和索引
│  ├─ tieba-year/repair-api28-20261106/ 事件回归输入
│  ├─ weibo-year-probe.json            采集探针
│  └─ releases/<版本号>/              版本附件的文件清单与说明
├─ external/                         独立安装的第三方采集工具
├─ .env.example                      模型服务配置模板
├─ .gitignore、.gitattributes          文件筛选与字节规则
├─ requirements.txt                  Python依赖
├─ 150个梗.xlsx                       原始词条工作表
├─ README.md                         项目介绍
├─ DEPLOYMENT.md                     部署说明
├─ STRUCTURE.md                      项目结构
└─ CHANGELOG.md                      更新日志
```

虚拟环境、依赖目录、缓存和前端构建结果在安装或运行时生成。

当前版本数据由[GitHub Releases](<https://github.com/Unended-night/MemeScope/releases/tag/v2026.12.07>)提供。数据包恢复当前业务库、知识及原有冻结证据与试点；历史研究包、采集包仍见部署说明，不包含本次新增平台的完整原始归档。包内使用上述相对路径，下载、校验和解压步骤见[部署说明](<DEPLOYMENT.md#下载版本资料>)。

## 业务数据库

业务主库位于 `data/memescope.sqlite3`，一个SQLite文件包含以下五张表：

| 表 | 用途 |
|---|---|
| `records` | 平台语料、正文、上下文、来源、日期和采集信息。 |
| `hits` | 与语料关联的词形命中及字符位置。 |
| `analysis_runs` | 文本分析的输入SHA、模型与结果统计等审计信息。 |
| `weibo_year_import_attempts` | 微博年度采集的导入尝试与记录。 |
| `caption_policy_exclusions` | 小红书、快手正文策略的排除身份、文本SHA及规则版本，防止已排除记录重新导入。 |

平台通过 `platform` 字段区分。词形命中通过记录ID与语料关联。以上表及其索引都保存在主库中。

## 证据数据库

`artifacts/evidence-snapshots/`保存供原句查询使用的固定版本数据库。当前版本由该目录下的 `CURRENT.json`指定，各版本目录包含清单与数据库。

| 表 | 用途 |
|---|---|
| `definitions` | 固定版本的词条定义。 |
| `contents`、`evidence_records`、`evidence_hits` | 原文内容、证据记录和校验后的命中。 |
| `item_cube`、`summary_cube`、`pair_cube` | 词条、总体和词条对的切片统计。 |
| `example_pool`、`pair_example_pool` | 原句与共现候选池。 |
| `meta` | 版本与统计元信息。 |

原句查询数据与 `artifacts/evidence-pilot/`下的标注材料使用相同版本ID，清单绑定知识文件和数据库SHA。

## 知识与采集资料

[词表](<data/catalog.json>)保留原始定义，[导入检查](<data/catalog_audit.json>)记录工作表读取结果，[研读数据](<data/semantic_review.json>)保存逐义判断与关系。

`data/weibo_year/`保存检索进度、页记录和页面抽取结果；`data/tieba_year/`保存任务状态、导入回执、响应结构和检查报告。标准化语料导入业务主库。

安装与数据相对路径见[部署说明](<DEPLOYMENT.md>)，测试命令见[开发说明](<docs/REPOSITORY.md>)。
