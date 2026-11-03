# MemeScope 续作与回归记录（2026-11-03）

面向 White；本机时间为 Asia/Shanghai，浏览器证据目录以 UTC 命名。目标仍为原三页系统，原站 [http://127.0.0.1:8765](<http://127.0.0.1:8765>)；不改变采集和模型调用授权。

> 本记录接续[上一轮布局与读取交接](<LAYOUT_PERFORMANCE_20261103.md>)。以下是本轮实际重新运行的结果，不将历史成功当成本轮实测。完整回归与最终原站复验结果将在本轮结束前补齐。

## 1. 确认并修复的界面缺陷

保留已有 208px 侧栏、13px 导航字号、紧凑标签、冷白/铅灰/墨蓝方向，没有再次改版。

从真实截图发现词典「语料活跃趋势」纵轴首位被裁掉：12,000、15,000、18,000 显示为类似 2,000、5,000、8,000 的数值。原生 Canvas 的 `fillText`、`measureText` 和变换矩阵记录确认文字左界为 **−4.945px**，不是数据值真的变小。

- [词典图表配置](<../frontend/src/Catalog.tsx#L28>)采用 `containLabel: true` 并调整内部留白；不缩小 12px 刻度字体，不缩写或改变统计值。
- [样式](<../frontend/src/styles.css#L619>)与[手机网格](<../frontend/src/styles.css#L771>)改用 `minmax(0,1fr)`，防止 ECharts 固有画布宽度在视口缩小时撑开侧面板。
- [新增组件回归](<../frontend/tests/catalog-activation.test.mjs#L87-L103>)在真实/演示模式检查实际组件传出的图表配置和原始 12,000/18,000 数据；旧配置下失败，修复后通过。
- [原生画布浏览器检查](<../scripts/browser_catalog_axis.py>)仅允许原站 GET，不注入成功响应、不提交分析。依次实际缩放 1600/768/390/320px，检查刻度绘制边界与页面宽度。

[修复前完整四宽度报告](<../artifacts/continuation-20261103/axis-before-20261103T031010Z/report.json>)四组均捕获裁切；[修复后报告](<../artifacts/continuation-20261103/axis-after-20261103T031826Z/report.json>)四组均通过，文字左界 **12.129px**，页面宽度等于视口。保留[修复前截图](<../artifacts/continuation-20261103/axis-before-20261103T031010Z/trend-320.png>)和[修复后390px截图](<../artifacts/continuation-20261103/axis-after-20261103T031826Z/trend-390.png>)。最初一版观测脚本因等宽断点不触发重绘产生等待超时；随后修正检查器，未修改业务响应来使测试通过。

单代理复核；按需 Impeccable 检查返回空列表，未安装/启用自动钩子。扫描不是审美或 WCAG 认证。

## 2. Windows 遗留回归

本轮旧测试独立运行 **38通过、1失败**，准确失败点为 `test_real_aggregate_job_cap_and_roomy_control[128-43]`，不是单进程 MemoryError 用例。原始 `PeakJobMemoryUsed` 为 **151,093,248**，超过 128MiB 的 **134,217,728**；但分配已以 MemoryError/退出码43拒绝，有效限额、每进程限制和清理全部符合预期。宽限额对照退出99。

[Microsoft 限额定义](<https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_basic_limit_information>)规定超出 Job committed-memory 限制的提交失败；[峰值结构定义](<https://learn.microsoft.com/en-us/windows/win32/api/winnt/ns-winnt-jobobject_extended_limit_information>)没有给出「分配失败后的原生峰值计数必定小于等于限额」的保证。因此修正测试的判据，而不是提高限额或截断报告。

- [worker](<../scripts/windows_owned_worker.py#L138-L150>)只加说明注释；限额、flags、生命周期和原生报告值不变。
- [受控分配测试](<../tests/test_windows_owned_worker.py#L191-L306>)让子进程在分配前后驻留，枚举**本 Job**成员，用 `PROCESS_QUERY_LIMITED_INFORMATION` 查询 `PrivateUsage`，分别验证各进程≤128MiB及合计≤128/256MiB。
- 保留原 `bytearray` 的拒绝/成功对照、MemoryError、超时、挂起分配失败与零残留断言；新增直接 `VirtualAlloc` 严格/宽限额两例，严格组要求 NULL/WinError1455，宽限额组要求两份64MiB真实提交共存。
- 原生峰值仍原样输出，严格组本次仍观测到约154MB；不 clamp，不加容差，不 skip。

[修复后定向日志](<../artifacts/continuation-20261103/windows-targeted.log>)：**41通过，4.47秒**。严格组 `PrivateUsage` 分配前后相同；VirtualAlloc 返回1455，宽限额对照成功。

`PrivateUsage` 是[进程提交量](<https://learn.microsoft.com/en-us/windows/win32/api/psapi/ns-psapi-process_memory_counters_ex>)。此处是受控检查点合计，不是原子 Job 历史峰值，也不证明任意时间瞬时内存上界。关于内核是否「先临时记账后回滚」没有足够公开证据，本轮不宣称其为已确认机制。

## 3. 完整回归与前端构建

- [完整 Python 回归](<../artifacts/continuation-20261103/backend-full.log>)：**1588通过、1跳过、43个subtests通过，119.05秒，退出码0**；[JUnit结果](<../artifacts/continuation-20261103/backend-full.xml>)另存。唯一跳过为宿主无法创建临时符号链接（WinError1314），没有为通过测试修改宿主权限；保留一条Starlette/httpx弃用提醒。Windows资源测试没有跳过，已包含在全套中。测试套件范围有重叠，不把41与1588相加。

- [完整前端测试](<../artifacts/continuation-20261103/frontend-final-tests.log>)：**191通过、0失败**，比接手时190项增加1项图表回归。
- [TypeScript/生产构建](<../artifacts/continuation-20261103/frontend-final-build.log>)成功，2542 modules，24.85秒。3D包1,407.36kB仍触发1200kB警告，没有提高阈值隐藏警告。
- 默认宿主 pnpm 在执行测试前报 `packages field missing or empty`；使用 DSH 已有 bundled Node/pnpm 成功。没有安装依赖、修改全局包管理器或为旧宿主工具改项目配置。
- 工作目录不是 Git 仓库；没有创建仓库或虚构提交/diff。源码审查针对本轮明确修改点。

## 4. 原站验收的真实时间线

本轮开始时，在现有8765服务上重新运行的[27项原功能验收](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T025942.033242Z/report.json>)与[22项UI验收](<../artifacts/layout-performance-20261102/browser-110115/report.json>)均全部通过。

刻度修复并重新构建后，[第二次整站验收](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T031855.893715Z/report.json>)为 **24通过、3失败**：词典详情等待、年度响应等待和实网诊断。诊断显示两个年度请求约19.962/19.990秒被应用20秒期限取消；没有HTTP错误、页面JS异常或外部请求。**这不是画布回归失败，也不能用此前27/27覆盖或解释成无害的短时切页取消。** 串行命令在此退出，后面的22项UI当时没有执行。

[本轮六次HTTP有限观测](<../artifacts/layout-performance-20261102/http-continuation-20261103.json>)全部200：单详情5.552秒、单年度8.050秒；年度/详情双并发4.775/6.490秒；词典/overview双并发8.241/6.691秒。它们并不证明整站不会超时，也不是p95或压力保证。

完整单元套件结束、没有其它本代理压力任务并跑时，[第三次整站验收](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T033013.209424Z/report.json>)仍为 **25通过、2失败**：年度响应等待与实网诊断，一次年度请求19.996秒触及前端期限。随后独立执行的[修复后UI专项](<../artifacts/layout-performance-20261102/browser-113144/report.json>)为 **22通过、0失败**。词典桌面全页和320px刻度截图已直接目视复核。UI专项成功并不覆盖整站切页序列中的真实超时。

本轮已对现有年度计算做只读 cProfile；含剖析开销为10.544秒，约600万函数调用，主要在样本处理、候选定位和精确span识别。尚不把这份单次剖析当作超时的完整因果解释。未扩大20秒期限、增加自动重试或用演示数据掩盖问题。

[四读取调度对照](<../artifacts/continuation-20261103/read-contention-experiment.json>)在独立进程对年度/详情/词典/overview进行两组并发—串行比较，四种完整响应摘要均相同（年度仅剔除generated_at）。原调度总耗时15.115/14.629秒，整请求串行16.014/15.184秒；串行还将详情/词典等待延长到12–16秒。因此**没有将全局整请求锁方案加入生产代码**。它是被实测否定的候选，不冒称优化成果。

### 年度候选定位：已采用的局部优化

[只读候选实验](<../artifacts/continuation-20261103/candidate-experiment.json>)对同一68,964条输入交替运行旧/新算法两次，候选词条—帖子对均为89,637，完整候选集合、顺序和行对象一致。旧搜索2.2990/2.3043秒，联合字面搜索1.3273/1.3357秒；因此只采用这一局部变化，未采用整请求串行锁。

[候选实现](<../backend/annual.py#L204-L244>)把逐别名重扫大文本改为联合搜索流：最长字面量优先，在同一起点补回所有短前缀的归属；每次仅推进一个起点，以保留从匹配内部开始、延伸到匹配外部的重叠别名。所有字面量先 `re.escape`；Unicode保守回退、分隔符假阳性防护、原逐行guard与精确span规则原样保留。不是把候选搜索当成最终语义判断。

[回归测试](<../tests/test_annual_candidates.py>)补充同起点前缀、多归属、跨末尾重叠、正则元字符与casefold碰撞，并保留独立逐行oracle、固定种子对抗输入、原输入不变验证。[两个范围完整报告对照](<../artifacts/continuation-20261103/candidate-full-parity.json>)只剔除 `generated_at`，全部字段均相等：

- 全部范围旧/新6.507/6.509秒，摘要 `f2ee85ba…a8a15c`；这次完整报告耗时没有下降。
- 本任务范围旧/新6.617/5.932秒，摘要 `fef4319e…fb8c62`。

阶段计时不能外推为稳定的全接口加速。[变更后的完整Python回归](<../artifacts/continuation-20261103/backend-optimized-full.log>)为 **1589通过、1跳过、43subtests通过，111.05秒**，原有警告/宿主符号链接跳过保留；[JUnit结果](<../artifacts/continuation-20261103/backend-optimized-full.xml>)可核查。此前1588项是候选变化前的完整回归，不再作为最终后端版本结果。

部署时先核实原8765监听PID22632、命令及[进程快照](<../artifacts/continuation-20261103/original-service-before-reload.json>)。直接照CIM所显示的基解释器运行时出现 `No module named uvicorn`，该启动失败没有创建服务；随后使用项目文档规定的[虚拟环境入口](<../.venv/Scripts/python.exe>)确认项目prefix和uvicorn位置，原8765服务正常恢复为PID42952。未安装依赖、未启动Vite或更换端口。Windows进程中的基解释器路径不能单独证明其虚拟环境入口；后续应从项目虚拟环境启动。

### 部署后复验与截至本阶段的数据核对

部署候选优化后，[原站整站验收](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T035017.672631Z/report.json>)仍为 **24通过、3失败**：m074原资料响应等待、年度响应等待与实网请求诊断，一次年度请求19.992秒触及前端期限。因此候选优化**没有独立解决整站切页超时**，需继续减少真实读取开销；不以重启或旧成功覆盖此次失败。[同版本UI专项](<../artifacts/layout-performance-20261102/browser-115154/report.json>)仍为 **22通过、0失败**。

浏览器执行结束后，[原站完整年度响应核对](<../artifacts/continuation-20261103/live-annual-parity.json>)使用20秒期限且不重试：all/campaign均200，5.999/5.948秒，完整JSON摘要分别与本地新旧实现相同。这只证明这两次请求及响应内容，不构成任意并发稳定性证明。

[本阶段完整性报告](<../artifacts/layout-performance-20261102/continuation-after-20261103.json>)与[本轮开始基线](<../artifacts/layout-performance-20261102/continuation-before-20261103.json>)相比：71,057条records、112,585条hits的完整逻辑摘要不变；词表、研读、年度状态和三个冻结ZIP摘要不变；原站7个前端文件均逐字节匹配；150条词表/68,964真实帖子/3评论、LLM未配置、采集paused、in_flight为空、request_count=7711均不变。分析审计本轮为 **16→20（+4）**，与本轮四次浏览器规则验收对应；核验脚本输出的delta=7是相对更早的13条历史基线，不能混写为本轮增量。

服务恢复后、本代理新一轮浏览器或HTTP核验尚未开始前，日志已出现一次 `/api/annual?cohort=all` 200访问，说明存在本轮脚本之外的读取。其具体来源和页面可见性未经确认，未擅自关闭用户标签，也不把它直接宣称为全部超时的原因。

## 5. 研究边界

150条原表资料/139独名、68,964条真实年度微博、3条真实评论、150条AI研读、936条词条—语境判读/832个独立来源、20条接受关系的研究口径保持不变。年度窗口固定2025-10-26至2026-10-25；149/150有字面证据，m126仍为零；150天仅1–5帖、72.26%集中于月片段末日，不能解释成无偏流行度。

AI研读不是人工金标，未训练或更新在线LLM知识，也没有准确率/F1改善证据。采集应保持paused、无在途、请求计数7711；模型未配置，无外部LLM调用。本轮功能验收会提交本地rules分析审计，不能称全程零写入。最终本轮前后摘要与实际审计增量将在收口时列出。

## 6. 实施前方案（历史）：减少词典页的重复读取

**后续状态：** 此节记录的是实施前方案；接口与前端现已在原8765部署，完整投影保持一致，但混合负载仍有年度超时，见[共享快照实施与验收](<READ_COALESCING_20261103.md>)。下文“尚未实现”仅描述当时阶段，不是当前代码状态。

当前尚不能关闭整站超时问题。下一步优先验证单次请求里让词典与overview共用同一份statistics快照，而不是两次全量物化。[只读原型对照](<../artifacts/continuation-20261103/catalog-snapshot-experiment.json>)交替运行两组：分开读取3.1307/4.4848秒，共用本次快照2.4419/2.1132秒；物化次数2→1，两个完整响应逐字段及摘要均一致。原型仅在独立实验进程临时替换dataset，结束后恢复；**此合并接口尚未实现或部署**，不能写为已经消除超时。

拟保持旧接口兼容，为词典请求增加可选overview响应；后端在一个SQLite读事务取得records/hits后分别计算两份投影，筛选和排序仍只作用于词典列表，总览仍基于完整模式数据。前端[读取协调hook](<../frontend/src/useCatalogReads.ts>)可将原来成对发起的catalog/overview读取改成一次请求，沿用原有年度首读门控、模式/修订隔离、取消和20秒期限。不要通过跳过冻结期刷新、改成演示数据、跨请求缓存或无限重试来遮蔽现存问题。

实施前后需覆盖real/demo完整投影一致、仅一次dataset读取、共享事务与外部更新后的新请求可见性、列表筛选不改变总览、首读失败释放门控、作用域切换丢弃旧结果、年度轮询触发新读取等回归；再重建前端、从项目虚拟环境加载同一8765服务，并重新执行原站整站/UI验收和新的最终摘要核对。当前这份记录属于阶段交接，不能作为“整站已全绿”的证明。
