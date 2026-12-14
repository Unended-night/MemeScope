# MemeScope 项目结构与提交范围

本文件供维护者核对开发目录和课程提交范围。面向使用者的两份系统文档是 [项目说明](README.md) 和 [部署与启动](DEPLOYMENT.md)。成员原作中的说明和配套文件独立保留。

## 课程提交范围

以下是选取文件的约定，不代表开发目录已经清理。范围按项目根目录计算，不对成员归档递归套用同名目录或扩展名过滤规则。

| 路径 | 取舍 |
|---|---|
| `backend/` | 保留后端源码，排除 Python 缓存 |
| `frontend/` | 保留 `src/`、`public/`、`tests/`、`index.html`、`package.json`、`pnpm-lock.yaml`、`pnpm-workspace.yaml`、`tsconfig*.json` 和 `vite.config.ts`。不带 `node_modules/`、`dist/` 或 `*.tsbuildinfo` |
| `requirements.txt`、`.env.example` | 保留 Python 依赖清单和不含真实密钥的配置模板 |
| `data/` | 只选下文所列的运行数据，不复制采集任务、浏览器配置、网页响应或采集工具状态 |
| `artifacts/` | 只选 `evidence-snapshots/` 和同版本 `evidence-pilot/` 的指定文件，不带历史发布包、缓存、日志和验收截图 |
| `research_originals/` | 完整保留两个成员目录和归档索引，维持原相对路径。不要删掉独立网页依赖的脚本、字体和图片 |
| `scripts/` | 按用途选取自编的数据处理、采集和验证脚本，保留其导入的本地模块及所需输入。逐项核实后再确定名单 |
| `tests/` | 保留后端测试及随源码提供的测试输入，排除缓存。裁剪脚本前检查测试的导入依赖 |
| `150个梗.xlsx` | 原始词表，`scripts/build_catalog.py` 按此根目录路径读取。重建词表时需要，日常启动使用 JSON |
| 根目录说明 | 课程提交包保留 `README.md` 和 `DEPLOYMENT.md`。`STRUCTURE.md` 和 `docs/` 仅供开发维护使用 |

不带 `.git/`、`.venv/`、`external/`、真实 `.env`、浏览器登录资料、`__pycache__/`、`.pytest_cache/`、日志及本机恢复文件。第三方采集工具无需随包安装。首次运行由接收方安装依赖并构建前端。

## 运行数据与依赖

```text
data/
├─ memescope.sqlite3             业务主库
├─ catalog.json                  启动必需的词表
├─ semantic_review.json          词义研读及原句库校验依据
├─ research/                     研究快照：六份 JSON 和 manifest.json
└─ weibo_year/
   └─ state.json                 仅微博年度任务筛选和检索覆盖需要

artifacts/
├─ evidence-snapshots/
│  ├─ CURRENT.json
│  └─ <版本ID>/
│     ├─ manifest.json
│     └─ evidence.sqlite3
└─ evidence-pilot/
   └─ <相同版本ID>/
      ├─ manifest.json
      ├─ cases.jsonl
      ├─ reference_cases.json
      ├─ review-template.json
      └─ splits.json
```

- `backend/store.py` 从主库读取语料和词形索引。`records` 保存正文、上下文和标记，`hits` 保存命中位置，`analysis_runs` 保存输入哈希和分析摘要统计，另外两张表记录导入与排除情况。分发时优先使用已核验的独立数据库快照，不直接复制正在写入的数据库。
- `backend/main.py` 在启动时检查 `catalog.json`。`backend/evidence.py` 按 `CURRENT.json` 找到证据库，并核对词表、研读 JSON 和数据库的校验值。仅保留主库不能运行完整系统；请勿单独重排 JSON 或改写换行符。
- `backend/community.py` 读取 `community-graph.json`、`meme-features.json`；`backend/research.py` 的独立研究接口读取其余四份 JSON。两者都校验 `data/research/manifest.json`。
- `backend/annual.py` 和 `backend/zhihu_annual.py` 使用主库。保留微博「仅本任务已观察样本」时，须审核 `state.json` 所需任务字段；缺少该文件时仍可查看全部年度样本。贴吧年度对比、原句和同文共现依赖证据库。
- `backend/reviewed_examples.py` 使用标注试点资料。`backend/semantics.py` 在普通语境分析中使用词库候选和配置的模型，不自动发送标注试点案例。

## 源码入口

| 功能 | 前端 `frontend/src/` | 后端 `backend/` |
|---|---|---|
| 路由、页面与接口 | `App.tsx`、`navigation.ts`、`api.ts` | `main.py` |
| 词条及研读 | `Catalog.tsx`、`SemanticReview.tsx` | `store.py`、`semantic_review.py` |
| 年度对比 | `Annual.tsx`、`TiebaAnnual.tsx`、`ZhihuAnnual.tsx` | `annual.py`、`evidence.py`、`zhihu_annual.py` |
| 原句检索与数据标注 | `CorpusEvidence.tsx`、`AnnotationPage.tsx` | `evidence.py`、`annotation_stats.py` |
| 关系图谱 | `CommunityAtlas.tsx`、`CommunityCanvas.tsx` | `community.py`、`research.py` |
| 语境分析与模型设置 | `Analysis.tsx`、`Dialogs.tsx` | `semantics.py` |

研究快照的提取方式见[成员成果索引](research_originals/README.md)。重建快照需要 `scripts/extract_research_data.py` 和原作目录，正常运行无需执行提取脚本。
