# MemeScope布局、性能与接手收口（2026-11-03）

面向White；时间为Asia/Shanghai，浏览器报告目录以UTC命名。原应用：[http://127.0.0.1:8765](<http://127.0.0.1:8765>)。

**本轮已完成：接续已有导航/标签比例与读取优化，补齐原站实机验收并更新交接。原功能27项通过，UI专项22项通过；原数据、20条关系及采集暂停不变。** 这不是模型训练或识别准确率提升的交付。

## 1. 接手的是哪件事

从同项目历史会话恢复的目标仍是三个可用页面：梗词典、证据关系图谱、语境识别。最近一次反馈是左导航字号偏大、标签偏宽、整体质感不足，并已授权继续完成。本轮没有再换视觉方向、增加页面、扩大采集或调用外部模型。

上一轮的应用代码已经落盘，文档尚停在旧16通过/11失败。此次没有重复改写应用后端或前端源码；主要完成：

1. 核对已实现的比例与读取优化，复验原站；重新运行定向后端、前端测试及生产构建。
2. 修正[原功能验收脚本](<../scripts/browser_semantic_review.py>)两处检查器问题：先以真实点击展开外层“研读范围、统计口径与冻结来源”，再检查内层校验标识；截图等待有限CSS过渡结束，避免截到移动导航关闭一半的画面。没有强点隐藏元素、改应用响应、减掉功能断言或放宽超时。
3. 增加[最终完整性核验脚本](<../artifacts/layout-performance-20261102/verify_takeover.py>)，更新本页、[入口](<../README.md>)、[验证时间线](<VERIFICATION.md>)、[旧交接入口](<HANDOFF_20261102.md>)和[接口/界面契约](<IMPLEMENTATION_CONTRACT.md>)。
4. 11月3日清晨复查发现旧8765已无监听，退出原因未确认。恢复同一项目、同一端口的标准Uvicorn服务，再跑27项并核对全部构建文件；不是另起一个替代站点。

## 2. 已落地的界面与性能修改

### 界面比例

保留冷白、铅灰与少量墨蓝；中文可见导航、明确的语义状态色及证据说明不变。在1440px记录中：

| 项目 | 修改前 | 当前 |
|---|---:|---:|
| 侧栏宽 | 236px | 208px |
| 导航项尺寸 | 195×65px | 175×42px |
| 页面主标题 | 32px | 26px |
| 真实/演示按钮 | 92×32px | 86×30px |
| 识别工作台高度 | 868.75px | 752.55px |

数据来自[修改前布局](<../artifacts/layout-performance-20261102/baseline-layout.json>)及[修改后布局](<../artifacts/layout-performance-20261102/after-layout.json>)；1600px旧侧栏为252px，不混用不同视口作对比。当前导航字号13px；手机保留触达与焦点，不将所有控件一起压小。

人工查看过[1440px识别页](<../artifacts/layout-performance-20261102/after-analysis-1440.png>)、[1600px词典](<../artifacts/layout-performance-20261102/browser-232925/09-catalog-desktop.png>)、[390px词典与年度数据](<../artifacts/layout-performance-20261102/browser-232925/11-catalog-mobile.png>)及[320px图谱](<../artifacts/semantic-review-20261029/browser-acceptance/20261102T153914.598880Z/03-mobile-atlas.png>)。文档无横向溢出；年度宽表保留局部横向滚动。[按需设计检查](<../artifacts/layout-performance-20261102/takeover-design-detect.json>)返回空列表，不当作审美或WCAG认证；未启用自动钩子。

### 已有读取优化

- [数据读取](<../backend/store.py#L351-L409>)用共享RLock限定SQLite物化阶段，统计仅读7列；详情仍统计全量，但最多物化12条完整例帖和必要父文，均在同一事务快照。没有跨请求缓存，下一请求仍能看到更新。
- [年度计算](<../backend/annual.py#L243-L290>)对资格、上海日期及任务归属复用一次metadata解码，之后恢复原metadata表示，控制内存。保留保守候选与精确span判定；未接入未验证的实验算法。
- 年度/月度例帖使用现有JSONResponse；前端年度首读优先，完成后每15秒轮询。年度请求不是因折叠而停用，150条年度表默认展开。
- [GET期限](<../frontend/src/api.ts#L6-L9>)仍为20,000ms；没有靠扩大期限、自动重试或伪造演示数据隐藏失败。

准确归属见[前轮后端报告](<../artifacts/backend-read-20261102/REPORT.md>)：锁、统计投影、BEGIN及JSONResponse在该后端轮次开始前已存在；该轮新增详情正文窄投影与metadata复用。其[12组完整输出等价](<../artifacts/backend-read-20261102/comparison-final.json>)只在年度/月度排除顶层generated_at；这属于继承证据，不冒充本轮重新完成的12组对比。

## 3. 实际验收

| 验收 | 实际结果与范围 | 证据 |
|---|---|---|
| 原功能套件 | **27通过、0失败**；真实词典、研读与证据、实际3D/2D、规则预览、demo隔离、320px、键盘弹窗，以及独立故障注入恢复 | [11月3日原站恢复后报告](<../artifacts/semantic-review-20261029/browser-acceptance/20261102T221920.081360Z/report.json>) |
| UI专项 | **22通过、0失败**；1600/768/390px、150条词典及年度行、三页布局、对话框、可见文字审计，全部真实GET | [11月2日晚间报告](<../artifacts/layout-performance-20261102/browser-232925/report.json>) |
| 定向后端 | **337通过**，11.87秒，覆盖快照、投影、模式隔离、导入、年度与语义发布；1条Starlette弃用提醒 | [测试日志](<../artifacts/layout-performance-20261102/takeover-backend-tests-utf8.log>) |
| 前端 | **190通过、0失败** | [测试日志](<../artifacts/layout-performance-20261102/takeover-frontend-tests-utf8.log#L1150-L1157>) |
| TypeScript及生产构建 | 成功；保留3D分包超过1200kB的提醒 | [构建日志](<../artifacts/layout-performance-20261102/takeover-frontend-build-utf8.log>) |
| 原站部署 | 构建目录7个文件与原8765响应逐字节一致 | [最终完整性/部署报告](<../artifacts/layout-performance-20261102/takeover-final-integrity-20261103.json>) |

套件有重叠，不能相加为“总测试数”。原功能套件包含发布前检查、真实流程和独立故障注入，不全是线上真实场景。未注入成功业务响应；故障注入明确分开。实际场景无HTTP错误或JS异常，但切页有短时ERR_ABORTED，不宣称所有请求零取消。

保留[旧脚本因外层折叠中止的13项报告](<../artifacts/semantic-review-20261029/browser-acceptance/20261102T153032.181306Z/report.json>)和后续[第一次27项通过](<../artifacts/semantic-review-20261029/browser-acceptance/20261102T153413.402546Z/report.json>)、[构建后27项通过](<../artifacts/semantic-review-20261029/browser-acceptance/20261102T153914.598880Z/report.json>)。这次定位器问题不抹掉更早真实存在的后端读取超时；历史16/11和20/2也都保留。

### 有限性能观测

[11月2日同一旧进程计时](<../artifacts/layout-performance-20261102/http-takeover-before.json>)：单详情1.587秒、单年度3.996秒；年度与详情双并发为5.065/1.260秒；词典与overview双并发为1.150/2.147秒，全部200。

[11月3日恢复后的计时](<../artifacts/layout-performance-20261102/http-takeover-20261103.json>)：单详情1.680秒、单年度4.574秒；年度与详情双并发为5.291/1.222秒；词典与overview双并发为1.154/2.147秒，也均为200。浏览器完整流程中的词典步骤8.029秒、年度步骤9.021秒包含导航和DOM断言，不等同于接口耗时。

这些是本机单次有限负载观测，不是p95、固定提速倍数或多用户承诺。该计时脚本的socket观测上限是90秒，不是20秒硬门槛测试；实际浏览器应用仍使用原20秒期限。不同负载及进程之间不作因果性能对比，年度原始响应hash含生成时间也不能用来判定内容漂移。

## 4. 数据与权限边界

[接手前摘要](<../artifacts/layout-performance-20261102/data-takeover-before.json>)对比[11月3日最终摘要](<../artifacts/layout-performance-20261102/takeover-final-integrity-20261103.json>)确认：

- 原词表、150条AI研读、年度任务状态和三个冻结ZIP的SHA256相同；records/hits全表按rowid序列化的逻辑摘要相同，包含真实及演示分区。
- 仍150条原始资料/139独名、68,964真实帖子、3真实评论、112,585条命中记录；概览109,917为去重提及口径，不和raw hits混用。
- 图谱仍150节点、20接受关系、115未连边；m126仍无字面证据。AI研读936条词条—语境判读、832个唯一来源，不等于936篇独立帖或人工金标。
- 固定上海窗口2025-10-26—2026-10-25；采集状态paused、无在途，主采集任务请求计数仍7711。没有续采或访问微博原帖。
- 三次成功的原功能验收分别提交一次本地rules分析，analysis_runs **13→16**。没有更改冻结语料或使用LLM，但整轮不称“零写入”；服务启动及status也可能处理本地任务元数据。

## 5. 剩余问题与下一步

1. 历史完整Python回归为1547通过、1失败、1跳过，另43 subtests；Windows 128MiB资源峰值断言尚未复测或解决。本轮337定向通过不覆盖它。
2. 未做长期压力/任意多标签验收；同步后端请求在浏览器取消后仍可能继续计算。现有投影、物化锁与前端首读次序缓解了当前失败，不等于消除了所有资源竞争。
3. 研读已用于词典与图谱，仍未注入在线LLM，也未训练模型。没有独立人工金标、盲测或F1；不能声称“识别更准”。下一步研究应先建立可追溯的人工复核诊断集，再经确认设计规则/LLM/上下文/研读知识的对照实验，而不是继续堆采集量。
4. 365日有样本不等于采全或随机代表性；149/150字面阳性不等于梗义阳性。20条边中12条同词形资料关联、8条限定语义/构式关系，不为视觉密度补边。

## 6. 打开与复验

直接打开[词典](<http://127.0.0.1:8765/#catalog>)、[图谱](<http://127.0.0.1:8765/#atlas>)、[识别](<http://127.0.0.1:8765/#analysis>)。已有标签页刷新即可，不启动Vite或修改DeepSeek Harness。服务为当前会话管理的本地进程，并非安装了开机自启；若进程停止，按[入口启动说明](<../README.md#启动>)恢复原8765。

```powershell
# 原功能27项：含1次本地规则分析审计，不是严格只读；无外部LLM
.\.venv\Scripts\python.exe -B scripts/browser_semantic_review.py

# UI22项：真实GET，不提交分析或采集
.\.venv\Scripts\python.exe -B artifacts/layout-performance-20261102/browser_ui.py

# 最终摘要：传新的文件名，禁止覆盖已有证据
.\.venv\Scripts\python.exe -B artifacts/layout-performance-20261102/verify_takeover.py takeover-integrity-new.json
```

前端命令在[包脚本](<../frontend/package.json>)，337项文件清单在[后端报告](<../artifacts/backend-read-20261102/REPORT.md>)。不把旧源文件基线、未经集成的CPU实验或历史失败截图当成当前已部署功能。
