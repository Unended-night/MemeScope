# 开发说明

安装步骤见[部署说明](<../DEPLOYMENT.md>)，目录和数据结构见[项目结构](<../STRUCTURE.md>)。

## 测试

在项目根目录执行：

```powershell
.\.venv\Scripts\python.exe -m pytest tests -q
pnpm --dir frontend run check
pnpm --dir frontend test
pnpm --dir frontend run build
```

常规测试多数使用临时数据。事件回归使用 `artifacts/tieba-year/repair-api28-20261106/`中的输入，研究验证使用相应版本的数据和研读资料。完整资料通过[对应Release](<https://github.com/Unended-night/MemeScope/releases/tag/v2026.11.17>)的数据、研究和采集附件恢复，校验与解压见[部署说明](<../DEPLOYMENT.md#下载版本资料>)。

浏览器检查需要运行中的应用与Chrome，入口为[检查脚本](<../scripts/browser_smoke.py>)。

## 本地开发

后端按[部署说明](<../DEPLOYMENT.md#启动>)运行。在另一个终端启动前端开发服务器：

```powershell
pnpm --dir frontend dev
```

开发页面位于 `http://127.0.0.1:5173`，API请求转发至本机8765端口。正式运行使用构建后的页面。

## 专题资料

- [产品设计](<DESIGN.md>)：功能和研究思路。
- [微博采集](<WEIBO_YEAR.md>)、[贴吧采集](<TIEBA_YEAR.md>)：平台采集与任务管理。
- [语境研读](<SEMANTIC_REVIEW.md>)：词义材料与研读方法。
- [原句数据结构](<CORPUS_EVIDENCE_SNAPSHOT.md>)、[标注与评测](<EVIDENCE_PILOT.md>)：数据组织、标注及评测方法。

## 版本记录

提交使用简洁标题和中文分类详情，记录功能或数据变化及实际验证结果。[更新日志](<../CHANGELOG.md>)保存各版本摘要，专题文档记录具体方法与实施过程。
