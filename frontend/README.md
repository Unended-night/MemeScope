# MemeScope 前端

前端使用React、TypeScript和Vite，提供梗词典、关系图谱和语境识别三个页面。词条、语料统计和分析结果通过后端API读取。

完整安装与数据下载见[部署说明](<../DEPLOYMENT.md>)。

## 开发与构建

准备Node.js 22或更新的LTS版本和pnpm 11，在项目根目录执行：

```powershell
pnpm --dir frontend install --frozen-lockfile
pnpm --dir frontend dev
```

开发页面位于 `http://127.0.0.1:5173`，Vite将 `/api`请求转发至 `http://127.0.0.1:8765`，后端需同时运行。

```powershell
pnpm --dir frontend test
pnpm --dir frontend run check
pnpm --dir frontend run build
```

`test`运行前端行为测试，`check`执行TypeScript类型检查，`build`生成 `frontend/dist/`，由FastAPI提供正式页面。

## 页面与组件

| 文件 | 用途 |
|---|---|
| `src/App.tsx` | 主导航、页面切换和共享状态。 |
| `src/Catalog.tsx` | 词条搜索、筛选、详情与样本统计。 |
| `src/Atlas.tsx` | 三维和二维关系图谱。 |
| `src/Analysis.tsx` | 文本、上下文输入和分析结果。 |
| `src/Annual.tsx`、`src/AnnualMonthlyEvidence.tsx` | 年度样本和月度原句。 |
| `src/CorpusEvidence.tsx` | 按平台、类型和月份浏览原文与共现。 |
| `src/SemanticReview*.tsx` | 语境研读、标注材料和分析参考。 |
| `src/Dialogs.tsx` | 模型设置、语料导入和采集管理。 |
| `src/api.ts` | API请求、读取状态和JSON导出。 |

三个主页面通过 `#catalog`、`#atlas`和 `#analysis`导航。原句与上下文可以从词典或图谱带入分析，分析结果中的词条可以返回词典查看。

## 交互

词典支持搜索、类别筛选与排序，图谱支持缩放、节点选择和二维切换。页面提供移动端导航、键盘操作、对话框焦点管理与减少动画设置。图谱模块按需加载。

模型服务可通过设置对话框配置，接口定义见[后端入口](<../backend/main.py>)，业务数据结构见[项目结构](<../STRUCTURE.md>)。
