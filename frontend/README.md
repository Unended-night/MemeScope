# MemeScope 前端

仅包含前端实现；数据、梗词表和 API 由后端提供。

## 运行与构建

从本目录执行（使用项目指定的 bundled Node 与 pnpm）：

```powershell
$env:PATH = 'C:\Users\Weiyang\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin;' + $env:PATH
$node = 'C:\Users\Weiyang\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\node\bin\node.exe'
$pnpm = 'C:\Users\Weiyang\.dsh\dsh-runtimes\dsh-primary-runtime\dependencies\pnpm\bin\pnpm.mjs'
& $node $pnpm install
& $node $pnpm run check
& $node $pnpm run test
& $node $pnpm run build
# 开发时：
& $node $pnpm run dev
```

Vite 将 `/api` 代理至 `http://127.0.0.1:8765`。生产构建输出 `dist/`，由后端提供静态文件。没有启动或替换 DSH GUI 服务。pnpm v11 的 `allowBuilds` 只允许 esbuild 执行安装脚本。

## 三页

- `#catalog`：后端词表搜索、别名/类别筛选、排序、分页、定义与使用边界、来源行号、真实样例、语料趋势及排行。
- `#atlas`：react-force-graph-3d / Three.js 发光语义节点、旋转与缩放、关系类型筛选、分类/搜索、键盘节点选择、选中节点解释与关联；ECharts 可交互 2D 回退及类别/平台统计。
- `#analysis`：句子与上下文、auto/LLM/保守规则引擎、四类可观察使用结果、词条线索、依据和本次会话历史。可以从词典/图谱/样例进入分析，也可以从分析返回词条。

设置和数据管理是对话框，不是额外主导航页。支持 OpenAI 兼容配置、JSON/JSONL/CSV 文本导入、真实采集启动/停止、日志和已有任务。任务自动刷新采用最多 24 次的有限退避（上限 10 秒），达到上限后可手动继续；关窗停止前端刷新，不擅自停止后端采集。

## 数据与安全原则

- 默认真实数据；切换演示数据会明确标注。没有内置伪造梗目录、平台指标或前端分析结果。
- 缺失热度显示“未采集”/`—`，不会伪装为零热度。图谱与统计仅代表已导入数据集，来源词表关系不等于传播共现。
- 所有统计、词条、图谱、分析与采集均来自 `/api`。API 错误与非 JSON 响应明确展示为失败。
- 规则结果始终标记“规则示例 · 非 LLM”；无害用梗与粗俗/贬低/攻击表达严格区分。不推断用户真实意图。
- 密钥仅保留在输入框并提交后端，不写入浏览器存储，成功保存即清空输入；GET 配置只接收 has_key。
- 所有导入内容和日志都以 React 文本节点展示；不使用 dangerouslySetInnerHTML。来源链接校验 HTTP(S)，导出使用本地 Blob。
- 本地上传限制 10 MB；提示 UTF-8，不传任意本地路径。
- 对话框焦点约束、Escape 关闭与焦点恢复、响应式移动导航、跳至主内容、`/` 搜索快捷键、Ctrl/⌘+Enter 分析、减少动画偏好支持。

## 验证范围

`test` 使用 Node 内建测试运行器与 TypeScript 的 transpileModule，覆盖 API 协议、错误完整性、非 JSON 响应、取消与安全链接（测试模拟不进入应用数据）。`check` 严格 TypeScript；`build` 执行 TypeScript + Vite。

3D 图谱供应商代码较大，作为延迟加载 chunk，仅打开图谱时加载。无需外部图片、字体或 CDN 资产。浏览器实际 WebGL 能力不可用或图谱渲染异常时切换 2D；仍可通过选择框访问所有当前节点。
