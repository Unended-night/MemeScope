# 百度贴吧年度语料接入（2026-11-10）

## 正式年度任务：未完成，完整原计划继续

### 11月10日23:16新会话接手成功，唯一无限无窗口采集已恢复

[本次独立保全与审批](<../artifacts/tieba-year/handover-20261110T2255/approval.json>)绑定新的 finished `20261110T010742-1e2129f1` / PID39408 / token`3d3bd4432a6a4b9283c7fcf546248bd7` / API36564 fetch_failed 停止，不重跑旧已消费案。当前停机一致备份 quick_check=ok；249439旧记录、180132旧字面关系、23分析全部列值/类型/主键/schema保全，36197旧登记回执SHA与条目、响应前缀、旧run字段、历史门禁、来源禁取和人工暂缓全部保留。原 reservation `be50aac1ac63acac-0000036490` / q0087「氪金」/ m090 / thread7441772103 / page2 没有清空。

单次有界原队列 headless run`20261110T150546-34ab79a5`自然 exit0、8个API总请求后正常budget pause；八份完整HTTP200正文SHA均绑定run，原任务确实导入，**+7真实ACK、+75合格年度记录、+15原字面关系**。诊断只附加纯被动原生事件观察，不替换原JS/options/结果/错误，不增加并发、超时或重试，不用resume-after-manual。127项隔离回归实际exit0、14.11s；生产runner/supervisor/adapter/importer/catalog/Weibo源码及数据锚没有修改。

前置本机捕获曾因Windows PowerShell按错误编码解释新脚本中文路径常量而在scope检查处拒绝；当时claim未创建、浏览器与API均未启动，不冒称消费第二次网络探针。新捕获源码改为全ASCII并从实际PSScriptRoot解析工作区；新版[封印](<../artifacts/tieba-year/handover-20261110T2255/seal-v2.json>)保留旧错误证据。巡检初次把带profile的Chrome子进程误算为多个根，已仅在本机巡检排除`--type=`，保留失败证据，不动生产采集或杀进程。

23:14:39恢复唯一原无限监督job`pwsh-544e7fad4ca44c23`：sup48196（venv转发39384同一树）/ child43032 / run`20261110T151439-dd0c293d` / launch`98371ae0683e42bcbf78de7bb8ba2e61`。原max0/interval3/20单页/持久专用profile/headless不变，自动恢复名单仍只限owned finished TargetClosedError，不扩成generic fetch重试。[23:16真实核验](<../artifacts/tieba-year/handover-20261110T2255/monitor-first.json>)8项通过；[23:16:50实际进程核验](<../artifacts/tieba-year/handover-20261110T2255/processes-verified.json>)5项通过，Chrome48976主窗口句柄0、真实--headless，driver46548归child43032，无额外采集树。相对新案停止基线**累计+108年度记录/+20原字面关系/+10真实ACK**（含有界75/15/7；无限启动后另+33/5/3）。正式campaign178460记录/67558字面关系，real/tieba178490，全库249547/180152/23，ACK36134/API36577；这是非原子checkpoint/supervisor/SQL快照，不把心跳36133的小滞后称为丢ACK或推算固定分钟速度。

原150定义/139名称/143查询、上海2025-10-26—2026-10-25窗口与全部保护保持，年度与公开楼中楼仍未完成。旧fetch低层原因无原生失败证据，不能声称已追溯根因或永不再失败；本次证明当前原任务成功与唯一恢复后增长。原30分钟提醒保留原目的会话和频率，没有新增服务或调度任务，继续原队列。

### 11月10日11:49父会话107项隔离回归终态完成；11:50原无窗口采集继续

[新父会话回归证明](<../artifacts/tieba-year/package-validation-round5-20261110T034909105901Z/validation.json>)记录一次**全新受控执行**：UTC03:49:09.114814开始、03:49:33.431688观察到测试进程自然返回，实际**exit0、107 passed in 23.02s**（新打包57＋原导出26/报告7＋原跨度17）。stdout直接写新独占UTF8文件且fsync，父会话等待真实子进程返回后记录；7项被测源码/测试前后SHA相同，8项冻结Core/exporter/report锚前后与原值相同。仅tmp/fresh fake及tmp/内存SQL，不读生产库、断点、profile、原下载工件，不重导/重建ZIP或操控采集/浏览器；没有修改打包器、导出器、原报告器或生产Core。

[旧回归原日志恢复证明](<../artifacts/tieba-year/package-log-recovery-20261110T033508721414Z/recovery.json>)确认旧26726字节stdout实际带UTF16LE BOM，无损转换并复核原SHA未变；[UTF8原日志副本](<../artifacts/tieba-year/package-log-recovery-20261110T033508721414Z/stdout.utf8.txt>)独立逐项核实旧107 PASSED/18.99s。旧job两侧均unknown、旧validation未生成，旧自然退出与前后SHA仍未知；上述新执行不冒充恢复这些旧值。实际旧命令使用Set-Content -Encoding utf8，不是utf8NoBOM，不能把旧终态丢失归因为前一轮已知编码错误。新执行与转换仍实际携带既有danger-full-access字段，无审批或权限模式改变，**不声称字面省略sandbox_permissions**；新证明保留此实情。

[11:50:50实际监测](<../artifacts/tieba-year/monitor-round5-20261110T035047176Z/checks.json>)26/26通过，原sup26776/child39408/run`20261110T010742-1e2129f1`/launch绑定不变，max0/headless/同一专用profile、实际Chrome无主窗口，无当前平台门禁。对比11:22实际样本**+94真实ACK、+427年度campaign记录、+155原字面关系，分析23不变**；约28分钟的非原子健康/SQL/进程差值，不固定冒称30分钟速度。当前real/tieba175,358、campaign175,328/campaignHits66,513，ACK35,315/API ledger35,747；supervisor ACK35,313是另时采样，不是丢失ACK证明。当前已发现详情线程pending14,307、done14,207、error355、limited102；pending不是剩余API请求数，done不证明楼中楼完整。health未知streak的null不授权修改断点。原队列继续，不重启/新探针/打开窗口/重开保护来源，既有174,042原下载快照和ZIP未改，年度与公开楼中楼仍未完成。

固定快照逐月定义/查询侧车正在独立实现与隔离验证，尚不称已完成：窗口跨13个calendar buckets（2025-10及2026-10各只包含原年度内部分日期），不是扩大成13个月；定义计数是原字面候选，查询计数是原记录归属下界，均非语义频次/ACK/全网完整性。

### 11月10日10:54原始命中跨度质量复核完成；11:01无窗口原队列继续

[新增原跨度质量报告](<../artifacts/tieba-year/stored-span-quality-20261110T025358047Z/stored-span-quality.json>)只读取10:08已交付快照的两个JSONL，并绑定原manifest SHA `5222f16862a6bd6eced3875336fd0cec35f2f092f53d21b7ec0aaed982647113`。UTC02:53:58.460787—02:54:08.101550实际exit0：174,042原记录、36,491原命中所有者及66,125原字面关系全部核对，原Python Unicode codepoint范围（start含、end不含）和原正文切片/原term的casefold一致，**本快照存储跨度异常0**。两个JSONL实际流式SHA/字节/行数与原manifest一致；问题JSONL为空，原数据、命中、跨度、旧值/类型未改，不从这个结果推出语义确认、全网频次或年度/楼中楼完整性；也不是对当前全库/回执的新审计或第二次生产数据导出。

[17项跨度报告tmp/fake隔离回归](<../tests/test_tieba_export_spans.py>)实际exit0、17 passed in 0.34s，覆盖原始错误跨度只报告不修复、Unicode码点/casefold、错误类型/边界/空term、原hits字节不变、pin manifest和流式原文件变更拒绝、已有输出目录先拒绝；Path读限tmp且禁止SQLite/store/socket。[测试与实际工件记录](<../artifacts/tieba-year/span-test-validation-20261110T025900837309Z/validation.json>)区分后补记录时间与测试完成时刻，并保留一次PowerShell不支持utf8NoBOM、未写JSON的元数据命令失败。前置九项冻结source/catalog/Weibo/exporter/report锚校验已通过，未据编码失败修改任何生产源或数据。

[11:01:18新实际监测](<../artifacts/tieba-year/monitor-round4-20261110T030109572Z/checks.json>)26/26通过，原sup26776/child39408/run`20261110T010742-1e2129f1`/launch不变、max0/headless/同一专用profile、实际Chrome无主窗口，无当前门禁或未知失败连续停机保护。相对10:20实际样本**+132真实ACK、+471年度campaign记录、+127原字面关系，分析23不变**；这是约40分钟的两个非原子健康/SQL/进程采样差值，不能冒称30分钟速度或替换下载包的174,042固定快照人口。11:01监测real/tieba174,668、campaign174,638/campaignHits66,290；原队列持续，未重启/探针/打开窗口/重开保护来源。

[本轮完整深复制快路径源审查](<../artifacts/tieba-year/performance-round4-fullcopy-20261110T025029830Z/REVIEW-STATUS.md>)未做实测counterexample或54MB benchmark。融合dict/list复制改变递归帧预算是源推导风险，不能写为已确认反例；所有新性能候选仍不部署，不声称提速。该目录两个permission文本是失败探针，其中“Only this call has no...”与实际参数矛盾，已明确标注，不能作为省略或合规证明。本轮父/子调用仍携带既有danger-full-access字段，没有审批/权限模式变化，但**不声称字面省略了sandbox_permissions**。

### 11月10日10:08年度数据快照已经交付；10:20原无窗口采集继续

[年度原始数据下载包（242,049,451 bytes）](<../artifacts/tieba-year/annual-data-delivery-20261110T021846595Z/tieba-year-20251026-20261025-snapshot.zip>) · [150定义覆盖](<../artifacts/tieba-year/annual-data-snapshot-20261110T020832701Z/definitions.csv>) · [143查询](<../artifacts/tieba-year/annual-data-snapshot-20261110T020832701Z/queries.csv>) · [分层来源缺口](<../artifacts/tieba-year/annual-data-snapshot-20261110T020832701Z/source-gaps.csv>) · [读取说明与查询概览](<../artifacts/tieba-year/annual-data-snapshot-20261110T020832701Z/README.md>)。

固定150定义/139名称/143原查询及上海inclusive年度2025-10-26—2026-10-25不变。唯一实际query-only SQL内存backup以128页/步完成，UTC开始02:08:33.638812、完成02:08:38.244166；catalog/断点另捕获，明确非SQL原子。快照含**174,042条自身原发表证据合格real/tieba记录：11,310帖子、162,732评论**；其中本campaign174,012条、非本campaign原年度旧记录30条。**36,491条记录有原已保存字面hits，137,551条没有；66,125是原字面关系数，不是独立记录数、语义确认、平台频次或总搜索量。**语料包含相关上下文，不能把全部174,042条都称为关键词正文命中；各定义/查询计数不可直接相加。365个日期被观察不等于全年完整。

[导出器隔离回归](<../artifacts/tieba-year/data-export-development-validation-20261110T020028455825Z/validation.json>)实际33/33（26新+7原报告，4.83秒），仅tmp/fake；[工件验收](<../artifacts/tieba-year/annual-data-delivery-20261110T021846595Z/validation.json>)另只读取已完成导出，不读生产库/断点/profile或发API：逐条原SQLite字段/typeof/BLOB编码/自身原发表证据、CSV/JSONL数量与ID、原hits归属、逐定义字面人口、同一SQL快照覆盖总数、16文件SHA全部通过。ZIP的17成员（原16工件加工件验收）逐一完整解压SHA及CRC通过；[打包证明](<../artifacts/tieba-year/annual-data-delivery-20261110T021846595Z/package-manifest.json>)与[外部校验码](<../artifacts/tieba-year/annual-data-delivery-20261110T021846595Z/tieba-year-20251026-20261025-snapshot.zip.sha256>)保留。CSV是可逆安全阅读视图：所有字符串加恰好一个前置单引号；原JSONL保留metadata原字符串、原列值和存储类型。464条分层缺口不是464个独立帖子；来源URL是原保存地址，未当前复测。window_complete/nested_replies_complete/semantic_confirmation始终false。

实际导出前第一份启动命令因摘要复制的Weibo锚SHA多了两个字符而被启动前校验拦截，CLI未执行、未创建导出目录。读取原密封基线64位值`5ccb4271ce051230f389bac4b63701304f5af50df83e3ced77943c796f503cfb`确认原文件未变后，才执行上述唯一实际SQL快照；没有修改Weibo状态或删除保护校验。

[10:20:47实际原生监测](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/monitor-after-data-export-20261110T022043746Z.json>)**26/26通过**：原sup26776/child39408/run`20261110T010742-1e2129f1`，headless/max0/同一专用profile、实际Chrome无主窗口、无当前平台门禁或未知失败streak，launches1/no-progress closes0。该监测的更新SQL人口174,197与上述10:08固定快照174,042分别陈述，不能混合为同一原子口径。导出/打包没有停止或重启采集、改变原分页/间隔/请求限额、增加API、制造ACK或重开保护来源；原可访问详情/公开楼中楼队列及最终年度覆盖仍未完成。

[真实09:07—09:35间隔证据](<../artifacts/tieba-year/intervals-round3-20261110T013537547539Z/evidence.json>)核对96完整HTTP200正文SHA事件与92已导入回执，新增年度423条/字面关系150；start到完整正文中位1.6417335秒含预请求检查点，不是纯网络延迟；正文结束到下一ledger start中位15.429603秒含本地处理/导入/存档/调度/原3秒间隔，不是CPU profile。[全新54.6MB合成审查](<../artifacts/tieba-year/performance-round3-source/SOURCE_REVIEW.md>)最大项是必须保留的完整copy和编码；Path/preview候选无稳定当前收益。GC候选虽有synthetic信号，但存在原_check接受的同类型字段7→8实测反例，因此**未应用任何生产性能改造，未声称已提速**。所有大合成worker已正常退出并收集；原source冻结SHA未改。

### 11月10日08:19新原生fetch停止：独立保全与一次有限诊断

原无限job实际exit2，run`20261110T001457-18f9246b`/PID28984于上海08:19:45.809660结束，原API attempt35197是detail POST `/c/f/pb/page_pc`：08:19:21.218836—08:19:41.510227报`Error/fetch_failed`，没有HTTP状态/完整正文SHA/ACK。约20.291秒并不能证明30秒AbortSignal超时，也没有留下具体Chrome净码。原sup6296/launch`4b4f26085713434cae4229c05b0237cc`正确停止为`runner_stopped_without_recoverable_browser_close`，未把generic Error扩展成TargetClosedError自动重启；08:07报告中的“后台继续”只是当时事实，不能作为本停止后的存活证明。

[独立新案约束](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/CASE.md>)不复用任何旧重启/导航claim、批准或恢复。08:21:41的真实健康为paused_local_error、API35197/ACK34772、无当前平台门禁/未知失败streak；08:21:42真实原生四组均为空。原非空持有任务`be50aac1ac63acac-0000035126`/q0143/m150/“你是我的神”/thread10831551721/第1页完整保留，没有清预约、推进页或重开保护来源。

[08:30:30新只读基线](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/baseline.json>)独占成功：34,845份旧回执实际SHA核验、query-only原库一致备份quick_check=ok、244,272旧records/178,440旧hits/23旧analyses；原断点SHA`781fca64120a5f2eb7bd8fce5beb18e1b8408a595df999537a6adaeb87e131f0`、完整旧run/监督token及生产七项源码/catalog/Weibo冻结锚均保全。补充只读任务曾把POSIX路径直接与原Windows引用比较，造成无必要重复哈希，已取消该无网络作业并保留已封存门禁；仅修正规范化比较的[补充器](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/supplement_fixed.py>)确认[6份旧门禁](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/historical-gates.before.json>)及[原任务三类侧车均不存在、未引用回执0](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/durable-sidecars.before.json>)，原人工/维护决定原样封存；未发API或写生产断点/库。

独立只读子审查确认[新纯被动观察器](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/pure_fetch.py>)可严格以原origin/method/route、GET原query或POST原encoded body和请求对象关联；encoded/tbs仅内存比较，记录只含安全数字字段/观测HTTP状态/固定42项净码，不输出URL/query/header/cookie/body/raw错误。完整委托原Transport一次，原JS、原fields对象、30秒共享fetch+text信号、3秒间隔、返回/Stop/Error/CancelledError身份不变，逐调用finally只移除自己的listeners。逐调用移除可能漏迟到requestfailed，未见码仍是unknown；HTTP headers/finished/failed日志均不算正文SHA、ACK或根因证明。这里只修诊断证据缺口，没有声称已修复某个DNS/代理/TLS/Chrome故障，也没改生产runner/监督规则。

首次[纯夹具报告](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/isolated-validation.json>)13测试/18失败子例，原因是新观察器工厂漏返回wrapper，在任何真实诊断前已发现并修复，旧失败报告不覆盖。[修复版本](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/isolated-validation-fixed.json>)13/13通过（0.706秒）；最终实际采用源版本的[独占预启动报告](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/isolated-validation-prelaunch.json>)13/13通过（0.904秒），涵盖真实安装SDK映射的fake事件、隐私、原异常身份、可选准备/记录/注册/清理失败不替换原操作、严格四空列表/UTC freshness/scope、独占fence，以及删改claim/测试/审计/result/响应拒绝恢复。夹具生产state/DB/profile读取0/API0，不是生产保全或原生成功证明。

[08:56:38新鲜原生CIM缺席](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/native-before-probe-20261110T005638265Z.json>)之后，[新claim](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/resume-claimed.json>)唯一消费本独立停止的原队列headless/max8/interval3诊断，管理job`pwsh-ac10731c3299428b`。本段写入时有限诊断尚未收集最终退出/原生结果，**不宣称8个完整正文、原任务ACK、全列值/存储类型后审、最终批准或原无限恢复已通过**。只有原task的真实HTTP/SHA ACK或精确允许耐久resolution、正常预算暂停、全部旧SQL/回执/各层来源/人工历史/旧门禁保全及最终当前checkpoint/responses/claim/测试/基线快照SHA链全通过，再采新鲜原生缺席，才一次启动原max0无窗口监督。性能改造暂停；150定义/139名称/143查询及2025-10-26—2026-10-25 Asia/Shanghai原冻结年度不变，最终公开可访问详情/楼中楼与数据验收仍未完成。

**08:59:35实际有限结果已收集**：[probe-result](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/probe-result.json>)exit0，run`20261110T005643-62148782`/PID24660/headless/max8，08:56:43.488906—08:59:08.409977正常paused/batch_request_budget；完整旧持有task先由原runner处理，stdout随后按原队列输出task35127—35132，API总计35205。不得据stdout单独宣布ACK。[28行纯被动观测](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/native-diagnostic.jsonl>)显示原ORIGIN goto返回、35198 sync和35199—35205原detail请求对象均见HTTP200 header/finished；原thread10831551721/第1页在35199返回，未见requestfailed只表示本次未捕获失败码，不证明08:19根因。8完整正文/SHA/原任务耐久ACK与全部旧SQL列值+存储类型/旧回执SHA/保护历史及最终批准由只读job`pwsh-ea475b028e0f45e9`复核中，尚未消费无限restore。

**09:02:52最终批准通过**：[全值后审](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/audit-final.json>)确认旧244,272 records/178,440 hits/23 analyses各列值和SQLite存储类型全部0缺失/0改变，34,845旧回执实际SHA、全部旧run/冻结/各层来源保护/原人工维护决定/6旧门禁/旧响应前缀均保留；新增17条自身发表证据合格年度记录、5条字面hits，分析未增加。[最终批准](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/final-approval.json>)9项全true：连续35198—35205全8完整HTTP正文SHA、全部新增7真实ACK耐久回执绑定新run/native正文、非空原task35126真实resolution、同当前checkpoint、PID/claim/result/最终源与诊断时全部基线快照链不变。sync不是ACK，0插入的真实ACK仍可合法计入7；这些结果不是headers/stdout推断，也没有把任何旧source_deleted自动升格API28。

**09:07:40一次原无限恢复已消费**：[restore-launched](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/restore-launched.json>)绑定新鲜原生缺席与当前批准/审计/result/checkpoint/responses/claim/夹具/基线SHA链，原max0/interval3/headless监督job`pwsh-89ed969619c84075`实际启动。**09:10:20交接26/26通过**：[原生交接结果](<../artifacts/tieba-year/fetch-stop-20261110T081945-18f9246b/handover-20261110T011006168Z.json>)、[真实健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-fetch-case-restored-20261110T011006168Z-20261110T011006216Z.json>)及[真实进程](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-fetch-case-restored-20261110T011006168Z-20261110T011006216Z.json>)确认sup26776/run`20261110T010742-1e2129f1`/child39408/launch`3d3bd4432a6a4b9283c7fcf546248bd7`实际running、唯一原采集器/专用Chrome根、实际headless参数且MainWindowHandle=0、原profile、owner PID/token绑定、无当前平台门禁/未知失败streak、正真实ACK/年度记录增长和原脚本/catalog/Weibo锚不变。原预算自然下一task35133/“红温”/第1页已由无限原runner先处理，未清预约；随后依原公平队列继续。无限输出曾记录task35137/source_deleted缺口，这只是原来源类别，未检正文不得称API28或重开该保护。

这次健康和SQL/进程分别取样、并非原子：健康相对08:21的ACK+13/API+17/records+84/hits+36包含有限诊断的7 ACK/17记录/5 hits，不能全部称为无限恢复后的增量或稳定速度。当前健康库244,356 records/178,476 hits/23 analyses，real/tieba173,299、本campaign173,269、本campaign字面hits65,882；它们不是新一次全库发表证据/逐正文SHA审计。新案恢复和原生交接完成，具体08:19Chrome网络根因仍未知，没有DNS/代理/TLS/timeout/并发或泛Error自动重启改动、没有测速提升证明；完整150定义原冻结年度可访问队列/公开楼中楼与最终数据交付仍未完成，goal继续，安全性能测量另待执行。

### 11月10日08:07—08:10：分层来源保护、局部口径与未读尾部导出补全

独立只读子审查`4dde3965-0673-4dd5-92ee-72f832b235c5`已完成，仅read/grep状态机、auditor、runner及报告器四个源码，没有读取生产state/DB/profile、运行测试/网络/API/浏览器/恢复或修改goal/文件。确认原报告将详情done和全局来源保护分开正确；指出仅source_blocks不等于全部来源级保护、局部日期分布已筛成年候选、尾部关系原先只在JSON而未完整进入缺口CSV。父没有把这些导出风险扩大为采集故障，没有改Transport、原runner/监督/断点/档案/队列/门禁或source protections，没有重新调用任何已消费恢复入口。

父用既有[07:51原人工决定快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-routine-after-coverage-20261109T235155290Z.json#L386-L413>)及旧缺口CSV核对：thread11157899702/task2847、thread10471278277/task4542两条原人工暂缓**已经在07:43缺口CSV内**，不能宣称曾漏行；但是第一条不在plan.source_blocks中，仅线程reason和runtime独立人工保护仍有效。只扩展[报告器](<../scripts/report_tieba_campaign.py>)：保留source_protections=原plan登记，另外原样输出runtime人工决定及按原_blocked_source/ensure_source_allowed同源规则去重的effective_source_protections；CSV保留protection_sources、完整runtime_manual_deferrals，不把来源级去重数称平台门禁/全局暂停全集。逐词/逐定义增加annual_eligible_literal_candidates_only人口标记，局部unknown/outside为0只是筛选结果；全局发表分布仍复核所有real/tieba原发表证据。已观察未读尾部按原summary导出preview_task_id/page/next_page/receipt到CSV，不重新验证SHA、不猜页、不重开任务；automatic_retry_allowed=false明确为当前自动策略，不能扩写为非保护来源永远不可另经授权审查。

[追加后的纯临时回归](<../tests/test_tieba_campaign_report.py>)**7/7通过，0.66秒**，[JUnit](<../artifacts/tieba-year/coverage-clarified-tests-20261110T000653780Z.xml>)错误/失败/跳过均0；新增夹具覆盖独立runtime人工保护、仅线程理由保护、未发现线程的人工保护、局部日期筛选标记及假尾部的CSV原关系。夹具只读写tmp目录/SQLite并禁全局store helpers，假尾部仅测试导出DTO，不是生产新页证据。

[08:07新版说明与入口](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/README.md>)及[143查询](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/queries.csv>)、[150定义](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/definitions.csv>)、[459分层缺口条目](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/source-gaps.csv>)、[完整JSON](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/report.json>)均独占新目录，旧两版快照原样保留。[08:10产物验证](<../artifacts/tieba-year/coverage-clarified-20261110T000751974Z/validation.json>)**14项全通过**，包括143/150唯一ID、日期合计、当前禁重试、原人工决定与07:51保存证据完全相同、有效保护去重、两个done详情只记来源保护、局部人口标记和尾部CSV/JSON关联。

断点08:07:50、只读SQL备份08:07:55（上海，非原子）：**173,085条自身发表证据合格real/tieba年度记录**（含原30条非本campaign但同年度记录）、0未知/不一致、0窗外；**339 plan全局登记、2 runtime人工决定、340有效来源级保护去重数**，不能把339+2直接相加。搜索136 done/7 limited；已发现线程14,554 pending/13,975 done/350 error/92 limited，预览1408 done/8 error；当前已观察未读尾部0，不能从0推断楼中楼完整。仍是150定义/139名称/143原查询及原冻结年度，window_complete/nested_replies_complete均false；后台原无限无窗口任务继续，完整原队列/公开楼中楼与最终数据验收尚未完成。

### 11月10日07:18—07:45：逐关键词覆盖与来源缺口只读快照

新增独立[只读覆盖导出器](<../scripts/report_tieba_campaign.py>)，不导入Transport、不发API、不初始化/改写SQLite、不修改断点、原队列、生产采集源码或来源保护。仅使用既有auditor的128页query-only内存备份及自身原始发表字段复核，断点和SQL分别取样；元数据中的query观察是append-only插入时保存的下界，不据其计真实ACK，不把hits.term字面词形认定为语义。

[首次07:38快照](<../artifacts/tieba-year/coverage-20261109T233817679Z/README.md>)独占保留。产物检查发现两条已完成父详情但仍有source_deleted全局保护的来源，最终版本将其明确列为source_block/protected并保留detail_status=done，不据保护字段捏造详情缺页。仅修新报告分类和追加纯临时fixture；[五项隔离回归](<../tests/test_tieba_campaign_report.py>)5/5通过，命令墙钟2.23秒，[独占JUnit](<../artifacts/tieba-year/coverage-tests-20261109T234303633Z.xml>)failures/errors/skips均0，测试只用临时SQLite/目录/假目录定义，不读取生产state、DB、profile或调用API。首次输出不覆写。

[最终07:43进行中报告](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/README.md>)范围确为**150定义/139名称/143查询、2025-10-26—2026-10-25、Asia/Shanghai**，原catalog SHA不变。[143查询CSV](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/queries.csv>)、[150定义CSV](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/definitions.csv>)和[454来源缺口条目CSV](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/source-gaps.csv>)与[完整JSON](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/report.json>)一致；[07:45产物核验](<../artifacts/tieba-year/coverage-reviewed-20261109T234303633Z/validation.json>)九项全部通过，包括行数/原范围、日期分布合计、禁重试、两条仅保护来源正确分类及没有完成声明。该输出是已核验的进行中快照，不是最终全量交付，也不是又一次全值保全审计。

快照断点07:43:05、SQL备份07:43:10（上海）：**172,192条real/tieba自身发表证据合格年度记录**，0未知/不一致、0年度外；既有30条非本campaign批次也经原始发表字段复核合格，不能仅凭batch把它们说成年度外。搜索136 done/7 limited：玉玉症、科技与狠活、凤凰男、换我我也宫斗因repeated_page；伞兵、郭楠、奥力给因empty_parse，均未重开。当前发现28,971线程：**14,635 pending、13,899 done、347 error、90 limited**；预览1408 done/8 error、0 pending。337全局来源保护，454缺口条目按detail/search/preview/source_block分层，同一来源可重复列示，不能相加为独立帖子数；365日期均有记录也不证明全年穷尽或完整楼中楼，window_complete/nested_replies_complete仍false。

[07:40真实健康交接](<../artifacts/tieba-year/nav-stop-20261110T062651/coverage-monitor-20261109T234038452Z.json>)26项全通过，原sup6296/collector30832/run20261109T230002-c6c6ad50/token保持同一树、max0/headless/单档案、无门禁/未知失败streak、生产runner/监督/catalog/Weibo原SHA不变。实际07:18:20—07:40:37约22分17秒：**+176真实ACK/+657年度campaign记录/+203字面候选**，并非完整30分钟区间，未实施或冒称新的吞吐优化。后台原无限任务继续，旧停止及已消费probe/restore不再执行，目标未完成。

### 11月10日06:15—07:05：重启断点保全及唯一无限无窗口恢复完成

White明确表示“恢复任务进程，我重启了电脑”。真实Win32_OperatingSystem启动时间为上海**05:55:59**，原采集/监督进程与专用Chrome均不在真实进程列表；原管理job `pwsh-91558e7847244094`已收到killed通知，新管理会话读取返回unknown job，不能宣称取得退出日志。旧监督文件最后更新时间05:40:18的`running`是历史状态，不是新鲜存活证明；不伪造旧run原生finished时间，不把电脑中断冒称新的fetch失败或浏览器崩溃。本次新建独立重启目录，不重执行11月9日22:53旧案的claim/probe/approve/restore。

[本次重启基线](<../artifacts/tieba-year/reboot-20261110T061516/baseline.json>)实际06:24:53建立：**241,784旧记录、177,767旧命中、23旧分析**，一致SQLite备份quick_check=ok，**34,292旧回执文件SHA**全部核验，旧断点SHA`243cabd42b9a34625116447c0e2ab221c4e0f8a90fe5811b907012d6ebf428c9`及旧响应/源码/监督文件独占保留。原run`20261109T161320-1fcaf780`/PID7092/原sup39580/token`9e5cf8ea51624514a1d73a9b86bcb21c`没有原生finished字段，原`in_flight=null`。真实3项[临时假页面重启回归](<../tests/test_tieba_reboot.py>)全部通过（1.40秒），测试不访问生产数据/API；保全过程生产DB写0/API0。再次新鲜原生四类缺席后，拟只使用[新案控制器](<../artifacts/tieba-year/reboot-20261110T061516/reboot_control.py>)调用**未改的原runner**一次max8/headless恢复；既有runner只追加旧run的`interrupted_before_resume`注释，不编造finished时间。只有真实正文SHA/ACK、正常预算暂停、全值及SQL存储类型保全通过，才唯一启动未改的原无限监督器并核验增长。此段只记录已完成保全，**尚不宣称有限恢复、全值后审或无限交接通过**。

#### 06:26零API首页错误及06:40—06:50真实有限恢复

[首次重启恢复结果](<../artifacts/tieba-year/reboot-20261110T061516/probe-result.json>)exit2：独占run`20261109T222620-777bb7fa`/PID30644/headless/max8于06:26:51原goto877结束为`Error/network_error_other`，API仍34634、真实ACK仍34219；没有新API或新来源失败，不循环重跑该已消费claim。[失败后全值审计](<../artifacts/tieba-year/reboot-20261110T061516/audit-failed-resume.json>)真通过：241784记录/177767命中/23分析每列值及存储类型零改变、零缺失，34292旧回执SHA全保留。只读[系统网络状态](<../artifacts/tieba-year/reboot-20261110T061516/network-after-reboot.json>)显示ProxyEnable=false、已有sing-box本机10808监听及原TUN/WLAN存在；[一次同域DNS/TLS](<../artifacts/tieba-year/reboot-20261110T061516/tls-after-reboot.json>)严格验证成功、HTTP/API0，不修改代理/档案/信任，不绕TLS。原导航具体net码仍未证实，不能把后来成功反推成已修复某个低层原因。

为这个已结束并精确绑定的新导航停止建立独立[引用基线](<../artifacts/tieba-year/nav-stop-20261110T062651/baseline.json>)，生成前严格核对30644/精确ID/finished/Error/network_error_other/原goto877及当前末run完整相等；仅用已密封旧观察器的纯首次ORIGIN导航42码函数，不运行旧案入口或修改Transport。新增8项假环境测试首轮因fake observation缺少pause_target而1错误，[首次报告](<../artifacts/tieba-year/nav-stop-20261110T062651/validation.json>)保留；只修假对象并独占[最终测试](<../artifacts/tieba-year/nav-stop-20261110T062651/validation-repaired.json>)8/8通过、0.091秒、生产state/SQL/档案读取0/API0。

新鲜原生缺席后消费新案唯一claim，[实际有限结果](<../artifacts/tieba-year/nav-stop-20261110T062651/probe-result.json>)exit0：run`20261109T224059-74665f73`/PID17660/max8/headless，06:40:59—06:42:04正常batch_request_budget；[被动导航日志](<../artifacts/tieba-year/nav-stop-20261110T062651/navigation-diagnostic.jsonl>)06:41首次原ORIGIN goto仅0.414秒成功，观察日志本身不算ACK。[完整原生证明](<../artifacts/tieba-year/nav-stop-20261110T062651/native-proof.json>)9项全true：连续attempt34635—34642均完整HTTP200/正文SHA，新增**7真实ACK、46自身年度记录、11字面命中**，原新停止finish及所有旧字段保留。[全值后审](<../artifacts/tieba-year/nav-stop-20261110T062651/audit-preservation.json>)241784旧记录/177767旧命中/23旧分析各列值与SQLite存储类型全部0缺失/0改变，34292旧回执SHA、冻结/暂缓/禁取/旧响应前缀完整保留。[06:50:33只读健康](<../artifacts/tieba-year/nav-stop-20261110T062651/health-after-probe.json>)真实ACK34226/API34642、年度170743/字面65184，全库241830/177778/23，仍正常预算暂停；旧监督文件的running/PID39580仍是重启前历史，不冒称真实无限进程。新预约task34575/q0017“老六”/第2页/thread10731130290留给原无限runner按断点处理。

只读子审查没有发现新有限入口改变原Transport、预算或错跳旧恢复；指出旧restore只引用先前审计、未自己重审，以及一次性navigation_entry的assert门受-O条件性削弱。此次实际max8及HTTP/SHA/ACK已有原生证明，已消费的有限入口不再执行；不追认已证明此前未设置PYTHONOPTIMIZE。为最终无限交接，父新增独占[末端只读审批](<../artifacts/tieba-year/nav-stop-20261110T062651/final_approval.py>)，再次全量typed SQL/旧回执复审并重新核验8新正文/新增ACK，随后[本Root及同档案原生缺席捕获](<../artifacts/tieba-year/nav-stop-20261110T062651/capture_scoped_absence.ps1>)显式覆盖7092/39580/30644/17660和新入口名，再绑定新鲜四空调用唯一原max0监督恢复。管理job`pwsh-6b9a2ad46e924eaa`先完成[07:00前末端审批](<../artifacts/tieba-year/nav-stop-20261110T062651/final-approval.json>)8项全true（旧库全值/存储类型、旧回执SHA、新8正文/7ACK再次真实校验）；[06:59:56本Root/同档案原生缺席](<../artifacts/tieba-year/nav-stop-20261110T062651/processes.restore-20261109T225956260Z.json>)四数组全空，经workspace/profile/PIDs绑定及<60秒时效后于07:00:00消费[唯一无限恢复claim](<../artifacts/tieba-year/nav-stop-20261110T062651/restore-launched.json>)并实际启动[监督PID6296](<../artifacts/tieba-year/nav-stop-20261110T062651/supervisor-started.json>)。不安装服务/自启任务，不改变生产源码或通用TargetClosedError恢复规则。

#### 07:00—07:05：原无限后台采集真正恢复，26项交接全通过

真实新run`20261109T230002-c6c6ad50`/collector30832/supervisor6296/launch token`b4501e249b254f0f9b6c4d4c542d30b1`于07:00:02启动，原`--skip-failed-pages --max-api-requests 0 --interval 3`，20条单页、同原档案和原150定义/139名称/143查询冻结一年不改。第一原预约task34575/q0017“老六”/第2页实际继续，不重置队列。[07:05:51交接](<../artifacts/tieba-year/nav-stop-20261110T062651/handover-20261109T230552086Z.json>)**26/26全true**：当前原生supervisor/child/run/token/parent/独占树绑定、单Chrome/root/driver归属、真实headless参数及MainWindowHandle0、真正max0、冻结SHA/目录/catalog/Weibo完整、无门禁或未知失败streak、真实ACK与自身年度增长。该supervisor PID6296与本案启动文件相等，非重启前历史状态。

[07:05:51只读健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-reboot-recovered-20261109T230547478Z.json>)对比06:50:33有限结束后样本：**又+41真实ACK/+44原生API/+201自身年度记录/+46字面候选**；当前ACK34267/API34686、年度170944/字面65230，全库242031记录/177824命中/23分析，Tieba170974（其中既有30条非本campaign批次；批次不等于年度外，07:43只读自身发表证据复核显示它们也在原年度窗口）。[原生进程证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-reboot-recovered-20261109T230547478Z.json>)真实无窗口单采集器；SQL/checkpoint/监督非原子，监督稍早ACK34266与健康34267的一条差正常，不伪造补齐。自重启基线总+247年度/+57字面，其中有限46/11与无限201/46分开，不把有限预算冒称无限。

无限进程仍由上述管理job在后台继续，`visible_work_done/window_complete`未完成；不声称原150范围/公开楼中楼已全覆盖、不把65230字面候选当语义确认。此次没有实现或测量合成性能优化，速度后续必须按真实JSON at区间测量，不能用上述包含暂停复审的比较区间外推长期吞吐。原06:26导航具体低层根因依旧未证实，只能说后来的原生导航/HTTP/SHA/ACK已恢复正常。不承诺电脑重启或关闭执行环境后自动存活。

本轮工具调用仍实际携带当前已有`danger-full-access`同值字段，未提升权限或触发审批，**不能说实际省略了权限字段**。未安装服务/开机任务、未改变身份/档案/超时/并发，原150定义/139名称/143查询及上海2025-10-26—2026-10-25年度范围不变。

### 11月9日22:53—11月10日00:02：新fetch停止、70项隔离验证与唯一8请求通过

White明确要求常规问题自行处理、不重复询问，并纠正目标为**原150定义近一年**；不创建五年范围，150定义/139名称/143查询、上海2025-10-26—2026-10-25窗口和全部来源保护不变。本案仅使用已有权限的同值接口字段，不提升权限，不改生产源码或通用自动恢复规则。

原无限run`20261109T114258-a0a309ed`/collector28248/sup27208/token`aeca872a8b844095b15dec70a23e8916`在22:53:54.962290完成`paused_local_error`，监督器22:54:50退出2。原task31937/q0078“上岸”/m080/第1页/thread11126600898未ACK；[原生attempt32001](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L32001>)详情POST仅记录`Error/fetch_failed`，22:52:46.814021—22:53:08.752483（21.938462秒），无HTTP状态/完整正文SHA。不能推定30秒信号超时、网络低层原因或浏览器崩溃，也不能扩大TargetClosedError恢复。[23:39只读健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-stopped-review-20261109T153925369Z.json>)仍原checkpoint、ACK31620/API32001；[原生四类归属进程](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-stopped-review-20261109T153925369Z.json>)为空，无门禁或未知失败保护触发，历史缺席不能用于之后启动。

独立新案的[有限码观察器](<../artifacts/tieba-year/stop-20261109T225354/observed_runner.py#L71-L78>)仅将API.requestfailed脱敏也收窄到既有42枚举；保留fixed wraps、首次精确ORIGIN goto、原异常身份、同一个30秒fetch/text信号，不增加API/导航/正文读取，不改分类。首轮70项测试发生新增测试设施误拦Windows asyncio自管道、Popen executable=None、URL断言及CP936解码问题，[首次失败](<../artifacts/tieba-year/stop-20261109T225354/validation-initial-failed.json>)和原日志完整保留；仅本案局部修正并独占追加新入口/manifest，不重跑旧案。[最终隔离验证](<../artifacts/tieba-year/stop-20261109T225354/validation-final.json>)真实70项/1.201秒全部通过，10 JS/4 goto/3实际SDK fake mapping/6 enum；5 SDK及4生产源码SHA、[修订manifest](<../artifacts/tieba-year/stop-20261109T225354/generation-revised.json>)与所有采用文件密封。测试只临时文件/SQL/假页面，无生产checkpoint/DB访问、无浏览器/API；成功日志是[validation-repaired.log](<../artifacts/tieba-year/stop-20261109T225354/validation-repaired.log>)，不是首失败日志。

父代理经新鲜真实缺席后建立[23:59基线](<../artifacts/tieba-year/stop-20261109T225354/baseline.json>)：228430records/173414hits/23analyses、quick_check ok、31693旧回执SHA，原库写0/API0。再次新鲜缺席后消费本案唯一claim，[实际8请求结果](<../artifacts/tieba-year/stop-20261109T225354/probe-result.json>)exit0：run`20261109T160021-61172c1c`/PID23332/headless/max8，00:00:21.655188—00:01:49.919622正常`batch_request_budget`；[attempt32002—32009](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L32002-L32009>)全部原生HTTP200/完整正文SHA。[全值审计](<../artifacts/tieba-year/stop-20261109T225354/audit-preservation.json>)exit0、16项全true，原task31937真正解决，新增7真实ACK/2自身年度记录/1字面命中。全部228430旧记录/173414旧命中/23旧分析的每列值及SQLite存储类型零缺失、零改变，31693旧回执条目/SHA、旧run/响应前缀/冻结/人工暂缓/来源禁取保留；诊断后全库228432/173415/23。部分请求处理重复或自身窗口外日期，ACK不等于年度新增行，8请求不是吞吐恢复证明。

本案生成、修订、隔离验证、唯一8请求与恢复启动均已消费，禁止重执行。[00:06:45恢复前复审](<../artifacts/tieba-year/stop-20261109T225354/restore-approved.json>)全量通过、末端原生缺席与checkpoint SHA绑定；再次捕获新鲜缺席后于00:13:18独占启动原无限监督器。运行中的管理job为`pwsh-91558e7847244094`，不是服务或重启自启。[00:14交接检查](<../artifacts/tieba-year/stop-20261109T225354/handover-checks-20261109T161432991Z.json>)26项全true：sup39580/collector7092，run`20261109T161320-1fcaf780`/token`9e5cf8ea51624514a1d73a9b86bcb21c`真实归属，唯一专用Chrome实际headless/窗口句柄0，max_api_requests=0、冻结SHA与门禁保护保持。全库228460/173427/23、年度157373/字面60833；相对诊断后228432/173415/23，**无限恢复自身新增7真实ACK、28自身年度记录、12字面命中**（不是把诊断新增混作恢复增长）。本次停止起累计+14ACK/+30年度/+13字面命中。监督ACK31633对健康31634的1条差属分开采样，不把心跳当独立SQL证明。仍未证明网络低层根因、长期稳定或1000条/30分钟，也未宣称年度/完整楼中楼完成。

最新运行上下文要求不设置权限字段后，恢复启动和第一次交接调用仍携带当前同值字段，属于调用参数违例；实际未升权限、未触发新审批，不能称已遵守无字段要求。该两次操作不重跑；后续接口字段冲突按真实调用披露，不追认实际省略。该无限任务随后收到killed且已随电脑重启失去原进程，当前状态以本日新重启段落为准。

### 11月9日17:14—19:54：零API导航失败保全、明确追加诊断与原无限无窗口恢复

16:51事件的[17:11当前一致基线](<../artifacts/tieba-year/stop-20261109T165111/baseline.json>)保全225,427records/172,410hits/23analyses、quick_check ok、31,022旧回执SHA，生产DB写0/网络0。17:13消费[唯一claim](<../data/tieba_year/campaign-20251026-20261025/operator-recovery-claims/20261109T084722-f6de3ed5.json>)后，[实际诊断结果](<../artifacts/tieba-year/stop-20261109T165111/probe-result.json>)exit2：有限headless run`20261109T091340-ff6f530e`/PID10028/max8，17:13:40.969169—17:14:11.515603，`Error/network_error_other`在[原首页goto](<../scripts/run_tieba_campaign.py#L874-L877>)停止，尚未构造Transport或产生任何新API，原task31255/q0106“奥利给”第1页仍未ACK。API31,316/ACK30,949及全库/年度数不变；[仪器日志](<../artifacts/tieba-year/stop-20261109T165111/browser-diagnostic.jsonl>)仅started/finished，不把缺少marker当成超时/崩溃证据。该claim已消费，不能原样重跑。

[失败后全值审计](<../artifacts/tieba-year/stop-20261109T165111/audit-preservation.json>)实际exit1、整体passed=false，因为原页未解决/未正常budget pause/未完成8API或8正文/无ACK增长，不能误称16项通过；11/16保护检查与三表全部旧列值、SQLite存储类型通过，225,427/172,410/23原行缺失0/变化0/新增0，旧31,022回执条目及SHA/旧run/响应前缀/冻结/来源禁取/人工暂缓保持。[17:22脱敏本机网络状态](<../artifacts/tieba-year/stop-20261109T165111/network-local-state-20261109T092233965Z.json>)当时系统代理禁用、遗留10808端口仍有监听，不能据此认定代理服务故障，不改代理/身份/挑战/协议。[17:57真实健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-nav-fixup-20261109T095655966Z.json>)仍同一有限导航停止，checkpoint`cfc2b7ded2c36eadf1b0faebd9bcbcd57f3ce56b9b9477f077880eae3babc468`、API/ACK/DB delta0，[四类真实进程](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-monitor-nav-fixup-20261109T095655966Z.json>)空。sup6280/child49232/run084722/tokenf5435ba9525d4a27b13c660021fffb3a只是原16:47监督历史绑定，不伪装成finite10028的监督ownership；任何历史空缺都不作为未来启动许可。

White通过明确选择“授权一次加强取证（推荐）”，另外批准一次经隔离验证的≤8原队列headless修正诊断；这是新增人类授权，不是拿失败finite自动制造恢复许可或回滚旧claim。新[导航取证生成器](<../artifacts/tieba-year/nav-fixup-20261109T171411/generate_case.py>)只修补Transport构造前的首次精确ORIGIN goto记录，RAM-only方法替换且finally还原、同原参数/45,000ms导航/same Response/error identity、不多读Response.status、固定42个net-error枚举脱敏；已有fixed wraps/JS共享单30,000ms signal+fetch/text完全保持，不冒称网络根因已解决。此前工具接口必填sandbox_permissions导致字段违例，生成器仅写出但未执行/验证，不能称64项已通过；19:18 White另选“允许现有模式字段（推荐）”，**仅本次已授权流程允许当前已有danger-full-access同值字段以兼容接口，不升权限、不授权其他操作、不追认之前违例**。父执行一次生成+隔离验证job`pwsh-0d12d42dbf6f4bb1`真实exit0；[19:19最终验证](<../artifacts/tieba-year/nav-fixup-20261109T171411/validation-final.json>)64tests/0.927s、10离线JS场景、4个goto与3个真实SDK mapping回归通过，日志及15案文件/5个SDK源码SHA绑定，生产源码改动0/生产DB写0/实际API0；单独实际原停止只读预检仍同一`cfc2...c468`、无新claim，不冒称生产断点/DB回归。父已读新helper/goto安装还原/四fake日志，核对全部案SHA、SDK SHA、log SHA后启动保全job`pwsh-9edecc1ba21a477d`，即时原生空缺在19:25:12捕获并在≤60秒检查；完整新当前基线在[19:27保全记录](<../artifacts/tieba-year/nav-fixup-20261109T171411/baseline.json>)真实完成：225,427/172,410/23、quick_check ok、31,022回执SHA，DB备份与17:11基线同一SHA，生产DB写0/网络0。重新核对15当前案文件/5 SDK/log SHA并在19:28:21取新原生缺席后，19:28:23消费[本次明确追加的唯一claim](<../data/tieba_year/campaign-20251026-20261025/operator-recovery-claims/20261109T091340-ff6f530e.json>)，启动job`pwsh-4938943381824d25`；19:31 [唯一追加诊断结果](<../artifacts/tieba-year/nav-fixup-20261109T171411/probe-result.json>)真实exit0，run`20261109T112831-cde437d6`/PID48512/headless/max8，19:28:31—19:31:00正常`batch_request_budget`。首次ORIGIN goto在19:28:42.041655—19:28:42.476468返回，8个[原生API31317—31324](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L31317-L31324>)全部HTTP200/完整正文SHA；实际未重现首页错误，不推定历史低层故障根因或永久修复。[新16项审计](<../artifacts/tieba-year/nav-fixup-20261109T171411/audit-preservation.json>)真实exit0/passed=true：原task31255已ACK、新7真实ACK/15自身年度发表合格记录/11字面命中，全部225,427旧记录/172,410旧命中/23旧分析逐值及SQLite存储类型缺失0/改变0，31,022旧回执/旧run/响应前缀/冻结/来源禁取/人工暂缓保持，诊断后全库225,442/172,421/23、年度154,355/字面59,827、ACK30,956/API31,324。[19:39:26诊断后增长基点](<../artifacts/tieba-year/manual-reset-20261108T091758/health-nav-fixup-post-budget-20261109T113912813Z.json>)仍预算暂停、checkpoint`d6a4f27037eaad46e2e8824a9d840143223f247cc317fd0f905849f2db283e46`、ACK30,956/API31,324。条件批准job`pwsh-fd4363a5c3f84499`真实exit0，完整再次复审后19:41:47.7158858即时原生四类缺席，[唯一恢复批准](<../artifacts/tieba-year/nav-fixup-20261109T171411/restore-approved.json>)19:41:47.868055生成，原监督未改/headless/max0。父已重新取启动即时原生缺席，提交本次唯一restore job`pwsh-e95b97cd279c4b62`；提交/批准/围栏不算正式交接；随后[19:44首次26项交接](<../artifacts/tieba-year/nav-fixup-20261109T171411/handover-20261109T114425383Z.json>)、[19:46第二次26项复核](<../artifacts/tieba-year/nav-fixup-20261109T171411/followup-20261109T114642601Z.json>)与[19:54本轮末次26项监测](<../artifacts/tieba-year/nav-fixup-20261109T171411/monitor-20261109T115404991Z.json>)全部真实exit0/passed=true：同一sup27208/collector28248/run`20261109T114258-a0a309ed`/token`aeca872a8b844095b15dec70a23e8916`、真实唯一父子树、原专用Chrome/Profile/headless参数/MainWindowHandle=0/driver归属、max0/无门禁/streak/冻结及4源码SHA/真ACK与年度增长全部通过。正式恢复19:42:58至[19:54:03健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-nav-fixup-final-20261109T115400130Z.json>)累计相对诊断后基点+46真实ACK/+267年度记录/+66字面命中，年度154,622/字面59,893，全库225,709/命中172,487/分析23，ACK31,002/API31,372（API累计保留4次历史模拟，当前含活动请求；sup心跳ACK31,001为分开采样小滞后，不冒充同刻）。本次从16:51停止基点累计+53真ACK/+282年度/+77字面；旧数据全值保护在诊断后/批准时已完整验证，生产运行继续insert-only，不在live写入中重跑生产不变回归。[当前原生证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-monitor-nav-fixup-final-20261109T115400130Z.json>)同步归档。无限job`pwsh-e95b97cd279c4b62`保持运行，launches1/无进度关闭0，不再调用该case诊断或启动器。本轮19:49监测时点在持续交接工作内19:54完成，不冒称精确准点；30分钟频率和原目的会话保持，已只读核对active未修改，旧提醒提示中的11月8日PID/数值只是历史。历史网络低因/长期稳定与速度恢复尚无证明，年度与完整楼中楼仍未完成。

独立只读性能代码审查已完成（仅脚本/测试，生产state/DB未读、命令/profile未运行）：普通成功页面从[next_task](<../scripts/tieba_campaign_state.py#L375-L395>)、[receipt_saved与ACK](<../scripts/run_tieba_campaign.py#L927-L964>)通常有3轮全plan deepcopy/3轮`_check`/4轮完整checkpoint编码；第一次detail另需sync则多一次编码，preview多一轮复制/检查但共用末次保存，不能说“每个HTTP都复制三次”。还有[v2绑定历史页扫描](<../scripts/tieba_campaign_state.py#L231-L261>)、[preview候选扫描排序](<../scripts/tieba_campaign_state.py#L344-L361>)和[每页累积旧receipt导入](<../scripts/run_tieba_campaign.py#L680-L699>)成本。以上是实际调用链和复杂度风险，不是函数耗时占比实测，也不是首页/原生fetch故障根因证明；[输入不变和失败回滚契约](<../scripts/tieba_campaign_state.py#L694-L708>)及全部耐久边界保持，不以浅拷贝/跳校验/裁剪证据/推迟ACK冒充提速。纯临时合成1k/10k/30k合法fixture的独立函数级cProfile尚未执行，未声称恢复“30分钟1000条”。

### 11月9日16:51—17:07历史准备：无限恢复快速复发，原失败页针对性查修

[16:45恢复批准](<../artifacts/tieba-year/stop-20261109T160803/restore-approved.json>)经过再次全值审计与即时无残留后，16:47:20消费[唯一启动围栏](<../artifacts/tieba-year/stop-20261109T160803/restore-launched.json>)；后台job`pwsh-5eaef76d406b4af8`已真实exit2，**不是稳定恢复或已通过正式交接**。[16:51:43健康实测](<../artifacts/tieba-year/manual-reset-20261108T091758/health-timeout-restored-handover-20261109T085141067Z.json>)绑定新无限headless run`20261109T084722-f6de3ed5`/collector49232/sup6280/token`f5435ba9525d4a27b13c660021fffb3a`，16:47:22—16:51:11真实finished为`paused_local_error/Error/fetch_failed`；原监督仍仅允许已绑定finished TargetClosedError，故按原限定停止，没有generic自动循环。恢复后+9真实ACK/+22年度/+9字面，年度154,340/字面59,816、ACK30,949/API31,316、全库225,427/172,410/23；这些进展不证明交接完成。

新task31255/q0106“奥利给”/m109+m130/第1页/thread11157706711在[原生POST attempt31316](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L31316>)16:50:46.225152—16:51:07.673584、21.448432秒无HTTP状态/完整正文SHA/回执/ACK，仅记录fetch_failed，不是前案timeout_marker_observed，也不能据时长断定超时信号或头/正文阶段。[16:51:45四类进程空缺](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-timeout-restored-handover-20261109T085141067Z.json>)发生在原context清理/finished之后，不反推浏览器先崩溃，也不作为未来启动许可。无门禁/人工暂停/未知失败streak，冻结仍核验通过。

针对这次快速复发，不能直接再启动外层循环：先在新独立案修补已经被实际SDK源码和真实wrap_handler纯fake实证的bound callback名称缓存冲突，仅加`functools.wraps`保留四个事件方法名称，并在新案加真实SDK映射/正确事件路由/失败logger隔离回归。已消费16:08及12:08、11:43观察器/claim/批准/诊断/恢复保持原样，不改SHA、不重复旧API。此修补针对诊断路由，不冒称解决原生fetch_failed根因；后续只能在新案原任务/新一致全值基线/即时真实缺席及最终隔离验证全部通过后执行该新事件一次≤8原队列无窗口诊断，再依真实响应与保全结果决定，不因budget pause再生成事件。当前尚未消费这个新finished-stop的诊断claim、未执行新诊断。[新案观察器](<../artifacts/tieba-year/stop-20261109T165111/observed_runner.py#L14-L21>)已经落实`functools.wraps`两行最小修补；[17:07最终隔离验证](<../artifacts/tieba-year/stop-20261109T165111/validation-final.json>)60tests/0.903s全部通过、10离线JS场景、3项真实已安装SDK mapping回归（四boundnames/wrapper独立、正确start/headers/finished/failed且pending0、5次logger抛错仍隔离）。完整正文/同一30,000ms单信号/单fetch+text/原status顺序/同一JS异常/原strict-origin+kz及门禁均不改；[新严格绑定](<../artifacts/tieba-year/stop-20261109T165111/stop_once.py#L22-L29>)仅fetch_failed，其他timeout_marker在runtime/last_run/event均被拒绝。生成与最终验证均独占一次，真实API0、生产DB写0、生产源码改动0；另单独只读原finished-stop预检不是生产断点/数据库回归。父已读当前验证/stop-review/原guard并启动无网络prepare job`pwsh-ae6ba1e650354c17`，它先核对13当前SHA+SDK源码SHA再取即时真实四类空缺和当前225,427/172,410/23原值基线，尚未宣称保全完成。历史原观察器仍维持已消费SHA。本轮[17:02真实健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-local-fix-20261109T090215845Z.json>)同一checkpoint/ACK30,949/API31,316，[真实进程](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-monitor-local-fix-20261109T090215845Z.json>)四类空；该历史快照不用于未来启动。30分钟监测已查仍active，17:19:21上海为下次计划；频率/目的会话未修改，年度与完整楼中楼仍未完成。

### 11月9日16:08历史事件：唯一诊断与保全通过，16:47恢复于16:51复发

[16:10健康实测](<../artifacts/tieba-year/manual-reset-20261108T091758/health-stop-notice-20261109T081000641Z.json>)、[实际进程空缺](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-stop-notice-20261109T081000641Z.json>)及[本次独占停止审查](<../artifacts/tieba-year/stop-20261109T160803/stop-review.json>)确认原无限run`20261109T044325-c6cb6823`/collector12676/sup44332/token`751f9ce972d44a998eec5c965a3089e5`于16:08:03真实finished为`paused_local_error/Error/timeout_marker_observed`；生产job`pwsh-8bcb37cc548c4137`已exit2，原树连续约3小时25分钟后结束，不再当作运行中。原task31239/q0090“老八”/m093/第1页/thread11137732298的[POST attempt31297](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L31297>)记录16:06:36.916609—16:07:10.821848、33.905239秒，无HTTP状态、完整正文SHA、回执或ACK。该时段含请求前断点保存；分类仅证明保存过超时标记，不证明同一30秒signal已触发或fetch/body的历史失败阶段。外层finished在响应事件后52.538238秒，[原context清理](<../scripts/run_tieba_campaign.py#L970-L998>)仍先于outer finished，之后Chrome/driver空不能反推先前浏览器崩溃。没有门禁、人工暂停或未知失败streak；16:10快照年度154,297/字面59,801、ACK30,933/API31,297，全库225,384/172,395/23。较15:53还新增41真ACK/175年度/54字面，但不包括失败原页的ACK。

仅为新案修补[有限诊断观察器](<../artifacts/tieba-year/stop-20261109T160803/observed_runner.py>)的已证实仪器缺口：网络callback及注册失败best-effort隔离，沿用生产严格同源判断，补记真实严格数值`kz`；只在源SHA固定的精确Transport表达式上临时代理，记录JS等待fetch/body、实际同一signal状态/有限reason及错误名称、错误身份比较与有限相对时长。仍唯一`AbortSignal.timeout(30000)`、单fetch/text、原options/字段/status先于text求值顺序/成功返回/原JS与Python异常，监听finally卸载；不记录URL、body、tbs或错误消息，标记不是ACK、缺标记不是未超时证明。不修改生产或旧案，未扩大TargetClosedError自动恢复、不增并发/时限、不重开来源保护。[最终隔离验证](<../artifacts/tieba-year/stop-20261109T160803/validation-final.json>)57项假对象/临时测试通过0.518秒、另含8种离线假fetch/Response/AbortSignal场景；首轮唯一失败是离线CJS测试的Python式注释SyntaxError，修正测试注释后通过，未触及浏览器/API。此为诊断仪器修补，**不是已证明的生产根因修复或性能优化**。

[一次只读基线](<../artifacts/tieba-year/stop-20261109T160803/baseline.json>)prepare job`pwsh-949eff5933c44a20`已exit0，16:28:54保存225,384原records/172,395原hits/23原analyses、31,006旧回执SHA、断点/响应前缀/监督及一致SQLite备份，quick_check=ok，生产数据库写入/API均0。独立实际源码复审另指出可选初始时钟读取未隔离、name getter读两次可能穿透白名单；只在新观察器最小修正并加入两种离线用例，[当前修正版验证](<../artifacts/tieba-year/stop-20261109T160803/validation-final-v2.json>)16:34:57、57项通过0.762秒/10种离线JS场景，原57/8验证封存保留但不冒称覆盖修正版。16:36:30新的真实四类无残留通过后，[本案唯一claim](<../data/tieba_year/campaign-20251026-20261025/operator-recovery-claims/20261109T044325-c6cb6823.json>)16:36:32在子进程前独占消费，绑定当前observer SHA`c62bdb0965d1000e539a1a457b491dacbae419377b29d37077c0d040f3b784ce`；唯一max8/headless/interval3原队列probe job`pwsh-e05be03dfcb84732`已exit0，[诊断结果](<../artifacts/tieba-year/stop-20261109T160803/probe-result.json>)run`20261109T083639-e6051b49`/PID8276、16:36:39—16:38:53正常`paused/batch_request_budget`；[16:42全值保全审计](<../artifacts/tieba-year/stop-20261109T160803/audit-preservation.json#L22983-L23014>)job`pwsh-d9a3cea5945740a0`exit0、16项全部true，原task31239真实ACK、连续八次真实完整HTTP200/正文SHA31298—31305、+7ACK/+21自身年度证据合格/+6字面；全部225,384旧records、172,395旧hits、23旧analyses逐值和SQL存储类型零缺失/变化，旧run/回执/原响应前缀/冻结/手选保护/来源禁取均保留。[16:40健康实测](<../artifacts/tieba-year/manual-reset-20261108T091758/health-after-timeout-probe-20261109T084038919Z.json>)年度154,318/字面59,807、ACK30,940/API31,305；[实际进程空缺](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-after-timeout-probe-20261109T084038919Z.json>)仅用于当时状态，不作之后恢复即时批准。恢复前全量复审/新即时缺席job`pwsh-9e9d532479444a65`进行中，尚未启动或宣称无限恢复。**实际运行另发现仪器互操作缺陷**：[Playwright SDK](<../.venv/Lib/site-packages/playwright/_impl/_impl_to_api_mapping.py#L144-L153>)按同实例bound handler名称缓存，新`@passive`四方法未保留名字而全部叫`callback`，故四网络事件复用started wrapper，产生两次started、丢失头/finished/failed观察。这不是额外API调用，不能按这些事件缺失推断无头/无网络失败；JS有限阶段八次body_done及原生ledger/正文SHA/回执/ACK独立有效，未复现超时。独立仅RAM/纯fake真实SDK mapping核验已复现冲突，并验证`functools.wraps`后四wrapper独立及正确start/headers/finished/failed；为保留本案已消费claim的真实SHA，**没有修改冻结观察器、没有重跑本案网络诊断**，该最小修补仅在RAM验证，未冒称已落入生产。11:43与12:08旧诊断/生成/审批/恢复均已消费，绝不重跑；16:10旧空缺没有用于本次启动。原30分钟监测已查询仍active、目的会话和RRULE不变，年度与完整楼中楼仍未完成。

### 11月9日12:52历史双次交接通过（该run已于16:08停止）

[本次停止审查](<../artifacts/tieba-year/stop-20261109T114333/stop-review.json>)绑定run`20261108T214822-125bb1ed`/collector35400/sup23704/token`dd4df6bf3c0f4d52b1c3e34e5f0d56dc`于11:43:33真实finished为`paused_local_error/Error/fetch_failed`，后台job`pwsh-b9cd9c8f2aa843df`已实际exit2，不再当作运行中。task30501（q0062“直升机”、thread11167607625、第1页）attempt30553记录时段11:43:08.526736—11:43:29.015891，共20.489155秒，无完整HTTP正文/SHA/ACK；该时段包含请求前断点保存，不是隔离的纯网络延迟。无门禁、人工暂停、未知失败streak或残留采集/专用浏览器/driver；原低层错误及头/正文阶段未知，不排除潜在网络层超时，不改30秒共同时限或自动恢复资格。

[本次独占基线](<../artifacts/tieba-year/stop-20261109T114333/baseline.json>)于11:54:28保全221,803旧records/171,153旧hits/23旧analyses，一致SQLite备份quick_check=ok，30,273旧回执SHA核验通过，生产库写入和网络均0。[本次实际隔离验证](<../artifacts/tieba-year/stop-20261109T114333/validation.json>)29项假/temp-only测试通过，0.883秒、exit0，page1的错误页fixture为2；没有在生产库/断点上跑回归。旧案件及生产源码保持不变。

[本次唯一诊断](<../artifacts/tieba-year/stop-20261109T114333/probe-result.json>)run`20261109T035526-f6f59ebd`/PID16492于11:55:26—11:57:28真实正常finished为`paused/batch_request_budget`、exit0、headless、max8。原task30501取得[真实详情POST/HTTP200/API4/正文SHA缺口证据](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000030501.json>)，原生保留`unattended_inconsistent_detail_api`来源禁取，**不是该页正文ACK、不是API28、不能标记为完整**。[诊断后真实快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-after-probe-20261109T035905016Z.json>)较停止时+6真实ACK/+28年度记录/+4字面命中，年度150,744/字面58,563；年度与楼中楼完整性仍未证明。

[本次16项全量保全审计](<../artifacts/tieba-year/stop-20261109T114333/audit-preservation.json>)已全部通过：221,803旧records/171,153旧hits/23旧analyses逐值及SQLite存储类型零变化、零丢失，30,273旧回执/响应前缀/旧run/冻结/来源禁取/人工暂缓全部保留，连续8完整HTTP200/正文SHA、原任务严格原生缺口、6真实ACK和28条新增自身年度发表证据均核验通过。12:05再次全量复审、同一审计断点及本机PowerShell5.1即时无残留后，取得[本次独立恢复批准](<../artifacts/tieba-year/stop-20261109T114333/restore-approved.json>)；唯一恢复已提交后台job`pwsh-9c3b94509a5146b7`，仍须真实PID/run/token、专用Chrome无窗口及长跑ACK/库增长交接才算恢复完成。原30分钟提醒保留，不重跑本次诊断，不扩大generic-error自动重启，不绕过门禁。

### 12:08新停止原页ACK、双基线保全完成；12:43唯一无限无窗口恢复，12:52双次交接通过

[新停止实测](<../artifacts/tieba-year/manual-reset-20261108T091758/health-stop-after-handover-20261109T041006424Z.json>)及[04:10:10真实进程缺席](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-stop-after-handover-20261109T041006424Z.json>)确认新run`20261109T040647-44ea2f22`/collector21592/sup39388/token`fe60c62fc220474095df669c9946eec8`在12:08:32真实`paused_local_error/Error/fetch_failed` finished，唯一恢复job`pwsh-9c3b94509a5146b7`exit2。[此前非原子交接快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-restored-handover-20261109T040744750Z.json>)和[晚于finished的实际进程快照](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-restored-handover-20261109T040744750Z.json>)不能拼成稳定运行：仅+2真实ACK/+14年度/+6字面命中后再次停下，专用浏览器根进程检查未通过，正式交接没有完成。当前年度150,758/字面58,569，年度仍未完成。

[本次新停止绑定审查](<../artifacts/tieba-year/stop-20261109T120832/stop-review.json>)锁定task30510/q0071“寄”/第1页/thread11166516334，attempt30565详情POST从12:07:56.247770到12:08:26.838114、30.590344秒，无完整HTTP正文/SHA/ACK，低层原因及头/正文阶段未知。30秒共同deadline配置存在，但记录时段包含前置断点保存，不能据耗时确证deadline触发。[原清理源码](<../scripts/run_tieba_campaign.py#L970-L998>)会在外层finished前关闭context；12:08:39的Chrome/driver空与错误后的正常清理相容，不能反推浏览器先崩溃。独立子代理只读源码审查支持上述限制，未独立执行网络/测试/生产库操作。

针对这次新的finished-stop，原队列唯一max8/headless/interval3诊断已执行；旧11:43生成/prepare/probe/approve/restore均已消费，不重复。[生成阶段37项纯假/temp测试及原SHA](<../artifacts/tieba-year/stop-20261109T120832/validation.json>)保留原样。独立静态审查指出新增关闭回调可选记录失败尚未隔离；已在claim消费前最小修正可选记录/事件注册/getter、忽略事件owner而不写出，追加[最终实际41项假emitter/临时测试](<../artifacts/tieba-year/stop-20261109T120832/validation-final.json>)exit0/0.668秒，并经独立只读复审未发现新阻塞。[原被动观察说明](<../artifacts/tieba-year/stop-20261109T120832/observer-review.json>)及37测试哈希为修正前阶段证据，由最终41测试说明追加最终代码SHA；不改原生产Transport/fetch/body30秒时限、字段、来源保护或身份。不可用元数据仍为unknown，`active_api_call`仅表示Transport调用范围，不是已发出网络请求或deadline触发证明。

job`pwsh-a3b4ed5f56d4427f`prepare已exit0：221,845记录/171,163命中/23分析、quick_check正常，30,281旧回执SHA通过；未重跑prepare或改变任何旧archive。即时缺席12:28:05通过后唯一claim`5d80ce451702b6e9a54a572ede3e43d9359a4033fdc2a203419ca550dbb23968`在子进程前独占消费；[唯一诊断结果](<../artifacts/tieba-year/stop-20261109T120832/probe-result.json>)run`20261109T042813-352c2acd`/PID42656，12:28:13–12:30:31，正常`paused/batch_request_budget`exit0，job`pwsh-bddef7a74a89481f`完成。[保全复审](<../artifacts/tieba-year/stop-20261109T120832/audit-preservation.json>)job`pwsh-46c0040dd1834bf5`exit0、16检查全部true：原页30510取得真实导入ACK，八个连续完整真HTTP200/正文SHA30566–30573，+7真ACK/+17自身发表证据合格年度/+22字面；221,845旧记录、171,163旧命中、23旧分析所有SQL值和存储类型不缺不改，全部旧run、回执、门禁、手选保护、来源缺口、响应前缀与冻结计划保留。12:30:31诊断预算暂停时年度150,775/字面58,591、ACK30,215/API30,573。[被动记录](<../artifacts/tieba-year/stop-20261109T120832/browser-diagnostic.jsonl>)本次七个详情网络开始至finished约0.19–0.39秒、相邻请求开始仍约15–17秒，未复现fetch_failed；不能据本次成功倒推先前根因或宣称永久修复。页面/context/browser关闭均在Transport调用范围之外、正常预算停下时发生。

[原始用户退出基线累计只读RAM快照审计](<../artifacts/tieba-year/stop-20261109T120832/audit-earliest-20261109T043341583344Z.json>)job`pwsh-09cbe772c1864e99`exit0：原198,856记录/162,134命中/23分析逐SQL值和存储类型不缺不改；累计+23,006真贴吧记录自身年度发表证据合格、+9,051字面。新库221,862记录/171,185命中/23分析；采样不原子，年度仍未完成。job`pwsh-759543f8560d4cfe`重复完整复审exit0，[restore-approved.json](<../artifacts/tieba-year/stop-20261109T120832/restore-approved.json>)12:40:58绑定同一审计/claim/最终代码SHA、预算暂停断点与12:40:57真实缺席。首次恢复命令误把`NoClobber`作为脚本参数而失败：脚本只声明OutPath/AdditionalOwnedPid，实际Out-File内部已用NoClobber；当时fence不存在且启动未执行。读实际脚本后仅移除调用的无效参数，不改已绑定代码，重新取得12:43:15真实缺席，[唯一恢复fence](<../artifacts/tieba-year/stop-20261109T120832/restore-launched.json>)通过并启动原监督，job`pwsh-8bcb37cc548c4137`持续运行。

正式run`20261109T044325-c6cb6823`12:43:25启动、PID12676，sup44332（venv23688同一树）、launch/token`751f9ce972d44a998eec5c965a3089e5`、max0/headless；原CLI/20条页尺寸/已读偏移/专用档案/全部保护不变，未放宽TargetClosedError自动恢复白名单、未增API并发或时限。12:47第一份采样+10真ACK/+22年度/+4字面，26检查全true；[12:52第二份交接](<../artifacts/tieba-year/stop-20261109T120832/handover-final-20261109T045317068Z.json>)再次26全true，同一run/PID/token/监督launches1、无门禁/未知streak，超过先前105秒失败时段并连续超过八分钟。相比诊断预算暂停，正式+28真ACK/+134自身年度记录/+80字面（API+29含同步），年度150,909/字面58,671，全库221,996/171,265/23；ACK30,243/API30,602。监督ACK30,242滞后1是分开快照，不合并为同一时刻。[实际进程](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-second-final-handover-20261109T045146441Z.json>)唯一Chrome44040，真实`--headless`/MainWindowHandle0、原档案；driver34592归collector12676再归sup44332。不是仅凭saved/running/launch-fence宣布恢复。[12:52只读RAM累计审计](<../artifacts/tieba-year/stop-20261109T120832/audit-earliest-20261109T045249596510Z.json>)原198,856/162,134/23逐值和SQL类型全部保留，累计+23,140真贴吧自身年度证据合格、+9,131字面。

[完成诊断的时间/年度产出分析](<../artifacts/tieba-year/stop-20261109T120832/timing-yield-20261109T044701703103Z.json>)：七个详情从实际观察请求开始至完整响应marker中位0.255秒，预请求断点阶段中位1.174秒；完整响应至下次ledger-start中位13.916秒、相邻观察开始中位15.332秒。慢主要落在请求之间的本地处理/持久化/调度阶段，仍未函数级归因，marker也在ledger fsync之前，不当作纯网络/磁盘耗时。原失败页30510自身两条发表日期均11月4日，晚于冻结窗口10月25日结束，因此真实ACK但年度新增0；不能借别条日期补入。该批7ACK仅17年内新增、页间开销与年内产出差异都影响速度。尚未宣称fetch_failed根因已证实、已永久修复或恢复旧速度；年度及完整楼中楼仍未完成。原30分钟监测task已实际查询为active、RRULE/目的会话不变；无新增服务、开机/后台GUI或身份切换。

13:02，[通用只读RAM审计](<../artifacts/tieba-year/stop-20261109T053502/audit-live-20261109T050238046565Z.json>)仅复用已读通用定义、显式传本次12:08数据库基线，不执行旧case恢复操作；job`pwsh-af618aebf50f4534`exit0。221,845旧记录/171,163旧命中/23分析全部SQL值和存储类型0缺失/0变更；新库222,171/171,293/23。比12:08基线累计+326自身年度证据合格记录/+130字面（含诊断17/22，故正式部分+309年度/+108字面），仍`window_complete=false`。该数据库快照与05:01:34断点非原子；不能把较晚checkpoint与这份数据库数值视为同一瞬间。无限监督job继续running、launches1；未再消费任何诊断或恢复许可。

13:10，[最终当前交接](<../artifacts/tieba-year/stop-20261109T120832/handover-current-20261109T050924165Z.json>)第三次26项全true，仍同一run`20261109T044325-c6cb6823`/collector12676/sup44332/token`751f9ce972d44a998eec5c965a3089e5`、launches1、原专用Chrome真实headless且主窗口0、无限总请求，无门禁/未知streak。正式已连续约27分钟，比诊断后+86真ACK/+88API/+510年度/+184字面；年度151,285/字面58,775，全库222,372/171,369/23。采样各项非原子，时间戳为13:10快照，不冒称随后每个瞬间的数值；8bcb生产job保留后台运行。速度优化、原fetch_failed低层根因及年度/楼中楼完整性均未宣称完成。

### 11月9日05:35：新详情fetch失败停止；原页真实ACK，唯一无限无窗口采集已恢复

[本次实际停止快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-new-stop-20261108T213554166Z.json>)及[实际四类进程空缺](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-new-stop-20261108T213554166Z.json>)确认run`20261108T191312-29080003`/collector9296/sup19508/token`42217fdbfc8247ffb3fe2463a90bc165`在05:35:02真实finished为`paused_local_error/Error`，监督按原限定exit2，未泛化自动恢复。无平台门禁、未知失败streak或残留采集/专用浏览器/driver。

[新停止绑定审查](<../artifacts/tieba-year/stop-20261109T053502/stop-review.json>)确认task27608：q0009“偷感”、thread9736488659、第2页；attempt27657真实详情POST于05:34:41.171317—05:35:00.876898（19.705581秒）报`fetch_failed`，无完整HTTP正文/SHA/receipt/ACK。这是保存的`Failed to fetch`标记，不是已记录的PlaywrightTimeoutError或TargetClosedError；[测试/诊断限定](<../artifacts/tieba-year/stop-20261109T053502/validation.json>)明确原低层网络原因（包括潜在网络层超时）及头/正文阶段仍未知，不宣称永久修复，不调高30秒共同截止或修改自动恢复资格。

这段03:13正式长跑停止前，相较前一有界诊断后基线累计**+7,530年度记录/+2,999字面命中/+1,320真实ACK/+1,354 attempts**（不与之前局部增量重复相加），年度135,693/52,705、全库206,780/165,299/23。最近[04:19](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-20261108T201953011Z.json>)、[04:49](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-20261108T204950654Z.json>)、[05:19](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-20261108T211948345Z.json>)三个约半小时实际增量依次1,555/1,516/1,467年度记录；它们是观测区间，不是未来固定吞吐承诺。

本次全新case独占保全[一致基线](<../artifacts/tieba-year/stop-20261109T053502/baseline.json>)于05:42:36完成：206,780旧records/165,299旧hits/23旧analyses、quick_check=ok、27,430旧回执文件/条目SHA全部核验，旧断点/响应前缀/监督与数据库保留；生产写入0、网络0。[新case临时假对象测试](<../artifacts/tieba-year/stop-20261109T053502/test_stop_once.py>)29项实际通过（0.748秒），page2 fixture的错误页同步为3，不在生产库上跑回归。只对这个新finished stop消费一次最多8请求的原队列被动观察诊断，不重跑02:32旧case或改旧数据、来源禁取、人工暂缓、身份/代理/挑战流程。诊断、正常budget finish、真实原任务证据及全量保全审计未全部通过前不恢复无限监督。原30分钟提醒保持；年度/楼中楼完整性仍未证明。

[本次唯一诊断结果](<../artifacts/tieba-year/stop-20261109T053502/probe-result.json>)run`20261108T214351-cfa07ccb`/PID17512于05:43:51—05:44:46真实正常finished、exit0、`paused/batch_request_budget`：连续8次完整HTTP200/正文SHA（1 sync+7详情），**+7真实ACK/+36年度记录/+12字面命中**。[原task27608真实回执](<../data/tieba_year/campaign-20251026-20261025/receipts/be50aac1ac63acac-0000027608.json>)和HTTP事件严格绑定；本页不借其他页的日期补年度证据。[被动阶段日志](<../artifacts/tieba-year/stop-20261109T053502/browser-diagnostic.jsonl>)本次原请求观察到约0.281秒HTTP200头、0.297秒requestfinished，最终成功仍以完整正文SHA/receipt/ACK为准，不能反向推断旧19.7秒失败阶段或永久根因。

[16项本次全量保全审计](<../artifacts/tieba-year/stop-20261109T053502/audit-preservation.json>)全部通过：206,780旧records/165,299旧hits/23旧analyses的全部值和SQLite存储类型、27,430旧回执条目/文件SHA、所有旧run（含本次真实finished错误/trace）、冻结、旧响应前缀、来源禁取及人工暂缓不变，36新增的自身年度发表证据合格。05:47再次全量复审及本机PowerShell5.1即时四类无残留后，才有[本次独立恢复批准](<../artifacts/tieba-year/stop-20261109T053502/restore-approved.json>)；[05:48一次启动fence](<../artifacts/tieba-year/stop-20261109T053502/restore-launched.json>)又绑定原批准/当前断点/新进程空缺，只一次启动未修改原无限监督，后台job`pwsh-b9cd9c8f2aa843df`。旧02:32恢复job已在本次05:35真实exit2结束，不当作仍活着。

[05:49真实交接](<../artifacts/tieba-year/stop-20261109T053502/handover-20261108T214926062Z.json>)26项全通过；[实际CIM树](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-new-stop-handover-20261108T214922648Z.json>)确认唯一sup23704（venv转发39548，同树）、collector35400、run`20261108T214822-125bb1ed`/token`dd4df6bf3c0f4d52b1c3e34e5f0d56dc`；Chrome41284实际`--headless`/MainWindowHandle0，同一专用profile，driver40400归collector所有，max0/interval3，无门禁/streak。相较[本次有界验证后基线](<../artifacts/tieba-year/manual-reset-20261108T091758/health-new-stop-after-probe-20261108T214526085Z.json>)，这段新正式长跑另**+57年度/+41字面/+8真实ACK/+10 API attempts**，不重复加入诊断的36/12/7。年度135,786/52,758，全库206,873/165,352/23，ACK27,372/API27,675；库/ACK/监督/进程不是原子采样，attempt不全等同完整正文或入库。

[05:49对最早用户退出保全库的只读全量审计](<../artifacts/tieba-year/stop-20261109T053502/audit-live-20261108T214940007448Z.json>)也通过：198,856原records/162,134原hits/23原analyses逐值及存储类型零修改、零丢失，一致库快照累计新增8,017条real/tieba记录、3,218字面命中；所有8,017条新增都具有合格的自身年度发表证据。此处是最早基线累计，不与本次93条（36诊断+57正式）重复相加；一致库与断点不原子。监测频率/目标会话原样继续，没有服务/重启持久化、可见浏览器或generic-error自动重启改动；年度/楼中楼完整性仍未证明。

[05:54收尾交接](<../artifacts/tieba-year/stop-20261109T053502/handover-final-20261108T215416519Z.json>)26项再次全通过，仍同一run/PID/token/专用Chrome，唯一无限无窗口监督，无门禁或未知失败streak。相较本次有界验证后，正式段累计**+274年度/+123字面/+52真实ACK/+55 attempts**，不是在05:49的57/41/8之上再加274/123/52；年度136,003/52,840，全库207,090/165,434/23。加诊断本次恢复总新增310年度（36+274），不与最早原始基线累计重复相加；先前8017全量审计属于05:49一致库快照，不能冒称原子审计覆盖后续全部增长。监督ACK27,413与断点ACK27,416为分开采样的小滞后；后台job继续运行，年度完整性仍未证明。

### 11月9日03:18：原超时任务已真实ACK，唯一无限无窗口长跑恢复并继续增长

本次[29项临时假对象测试](<../artifacts/tieba-year/stop-20261109T023219/test_stop_once.py>)实际通过，原固定finished-stop/task/supervisor绑定、拒门禁/人工暂停/streak、HTTP/SHA/时间绑定、严格原生缺口而非偏移消失、只读阶段日志隐私及SHA链均覆盖；没有在生产库/断点上跑回归。被动观察只属于这次有界诊断，不改生产runner/监督源码或30秒fetch+正文共同时限。

[本次唯一原队列诊断](<../artifacts/tieba-year/stop-20261109T023219/probe-result.json>)run`20261108T190130-ba234b4c`/PID10356于03:02:55真实正常finished、exit0、`paused/batch_request_budget`。连续8次完整HTTP200/正文SHA（1 sync+7详情）带来**+7真实ACK、0新增年度记录/0字面命中**，不是失败或假进展。[原task26249真实回执](<../data/tieba_year/campaign-20251026-20261025/receipts/be50aac1ac63acac-0000026249.json>)含2条非空记录、可信自身发表时间均为2026-11-01上海时间，晚于年度终点，不能冒充年度新增。[本次阶段日志](<../artifacts/tieba-year/stop-20261109T023219/browser-diagnostic.jsonl>)已SHA绑定结果；原任务此次观察到HTTP200头及requestfinished约0.235秒，其后完整正文回执/ACK才是验收依据。这次成功不能反向证明旧30.6秒超时发生在哪个网络阶段或其低层根因已永久消除。

[本次全量保全审计](<../artifacts/tieba-year/stop-20261109T023219/audit-preservation.json>)16项续跑检查全部通过：199,250旧records/162,300旧hits/23旧analyses的全部值和SQLite存储类型、26,103旧回执条目/文件SHA、旧响应前缀、冻结、来源禁取/人工暂缓及所有旧run（包括真实finished的错误/trace）逐值不变。没有使用上次用户退出的未结束run封存逻辑。03:10再次全量只读审计及真实PowerShell5.1绝对路径即时四类无残留完成后，仅出[本次恢复批准](<../artifacts/tieba-year/stop-20261109T023219/restore-approved.json>)；[一次独占启动fence](<../artifacts/tieba-year/stop-20261109T023219/restore-launched.json>)又绑定当前未变断点与03:13新无残留，再唯一调用原无限监督，后台job`pwsh-f40b0d652bd04b16`。

[03:18实际交接](<../artifacts/tieba-year/stop-20261109T023219/handover-20261108T191845156Z.json>)26项全通过，[真实CIM进程树](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-stop-handover-20261108T191754482Z.json>)确认sup19508（venv转发31264，同一树）、collector9296、run`20261108T191312-29080003`、token`42217fdbfc8247ffb3fe2463a90bc165`，专用Chrome29548实际`--headless`/MainWindowHandle0、driver9640归collector所有。相较[有界诊断后基线](<../artifacts/tieba-year/manual-reset-20261108T091758/health-stop-after-probe-20261108T190944146Z.json>)，这段正式长跑另**+249年度记录/+71字面命中/+41真实ACK/+44 API attempts**；API attempts不全等同完整正文/入库，库/ACK/监督/进程也不是原子采样。年度128,412/49,777、全库199,499/162,371/23、ACK26,078/API26,347。此阶段新增[task26283保护缺口](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000026283.json>)是thread11132974442/page1真实详情HTTP200/API4/SHA，保留`unattended_inconsistent_detail_api`，不是API28例外；未重开来源，后续真实ACK按原规则清streak。

[03:23运行中全量只读审计](<../artifacts/tieba-year/stop-20261109T023219/audit-live-20261108T192317116021Z.json>)继续通过：199,250旧records/162,300旧hits/23旧analyses的全部值及存储类型零修改/丢失；该一致库快照新增566条real/tieba记录、193字面命中，**所有566条新增的自身年度发表证据合格**，保护文件和冻结范围不变。审计只读、不停止原生采集、不执行生产断点不变回归；库快照和checkpoint不是原子采样，窗口/楼中楼仍未完成。

[03:24:48收尾交接](<../artifacts/tieba-year/stop-20261109T023219/handover-final-20261108T192449324Z.json>)26项再次全通过，仍是同一run/PID/token/专用Chrome，无门禁或未知失败streak。相较有界验证后，这段正式长跑累计**+705年度/+254字面命中/+102真实ACK/+105 API attempts**，不是在03:18的249/71/41之上再加705/254/102；年度128,868/49,960，全库199,955/162,554/23，ACK26,139/API26,408。此前全审计566是较早库快照，不能假称为后续705的原子审计数字；生产导入仍逐条按自身可信时间判窗。监督心跳ACK26,135仅分开采样的小滞后。正式运行约11分36秒已新增705年度，不据此承诺稳定半小时吞吐。后台job仍运行，旧错误与所有保护证据保留。

原30分钟监测的频率/目标会话继续，未新增服务/开机任务、可见浏览器、身份/代理/挑战自动化或泛化generic-error自动重启。仍不声称年度/楼中楼完整、字面命中语义确认、永久超时治愈或稳定30分钟1000条；0年度但正真实ACK时继续同一长跑，不重复探针。

### 11月9日02:32：新详情超时保护停止（已保全；原任务后续验证通过）

原无限run`20261108T182501-fe62239e`在02:32:19真实finished为`paused_local_error/Error`，监督按原规则exit2/`runner_stopped_without_recoverable_browser_close`；[02:33实际健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-monitor-20261108T183333234Z.json>)及[四类实际进程证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-monitor-20261108T183333234Z.json>)显示无门禁、未知失败streak或残留collector/专用Chrome/父进程/owned driver。这是新的真实详情超时，不是已修复的退出未结束状态，也不是监督可自动恢复的`TargetClosedError`。

[新停止审查](<../artifacts/tieba-year/stop-20261109T023219/stop-review.json>)绑定sup16220/child24268/run/token及原task26249：q0080“吃瓜”、thread11157312614、第1页。attempt26295为真实原详情POST，02:31:08.557954—02:31:39.177408约30.619454秒、`timeout_marker_observed`，没有完整HTTP正文/SHA；原证据不能区分等响应头还是正文超时，不能算新ACK或API28删除，不清来源/改页跳过。停止前该无限run实际**+369年度/+157字面命中/+50真实ACK**，54个完整响应（含初始sync、3个保留的原生来源缺口），另1个超时attempt无正文。年度128,163/49,706、全库199,250/162,300/23、ACK26,030/API26,295。本次用户退出恢复截至新停止累计+394年度/+166字面/+57 ACK，其中25/9/7来自前一段有界续跑，不把其重复加到369/157/50正式段。

[新的零网络保全入口](<../artifacts/tieba-year/stop-20261109T023219/prepare_saved_stop.py>)在即时进程无残留样本上已于02:49完成[本次一致保全基线](<../artifacts/tieba-year/stop-20261109T023219/baseline.json>)：199,250旧records/162,300旧hits/23旧analyses、quick_check=ok、26,103旧回执条目和文件SHA全部核验，原断点/响应前缀/旧监督元数据独占保存，生产写入0/网络0。新事件诊断包装与[临时假对象测试](<../artifacts/tieba-year/stop-20261109T023219/test_stop_once.py>)隔离编写核验。只针对该尚未审查的新finished停止消费一个独占claim、最多8请求的原队列headless验证，增加被动且完全匹配原Transport实际Request对象的响应头/完成/失败阶段观察，不修改30秒时限、interval3、单页20、方法/队列/偏移/身份/门禁或API并发。必须原任务获得真实回执或严格原生保护缺口、旧值/回执/保护全审计和正常budget finish后才一次恢复原无限监督；失败不复用预算或循环重跑。原30分钟提醒保持。

### 11月9日02:26：用户退出后的原生续跑完成，唯一无限无窗口监督恢复

White明确说明退出了DSH并要求继续。旧run`20261108T132540-16e76746`及监督元数据仍写着running，但实际监督、collector、专用Chrome根/父进程及owned driver均不存在；没有平台门禁、人工暂停或未知失败streak。没有把此次退出伪造为finished的`TargetClosedError`，也没有手改生产断点或旧监督摘要；[原采集器的原生续跑入口](<../scripts/run_tieba_campaign.py#L815-L823>)只给旧未结束run添加`status=interrupted_before_resume`和`interruption_observed_at`，旧`finished_at`/错误类型未补造。

[新一致保全基线](<../artifacts/tieba-year/user-exit-20261109/baseline.json>)及[只读SQLite备份](<../artifacts/tieba-year/user-exit-20261109/database.before.sqlite3>)确认198,856旧records、162,134旧hits、23旧analyses，quick_check=ok；26,046旧回执按原路径范围与SHA逐份核验，断点、响应前缀和旧监督元数据独占保存。此次基线年度127,769条记录/49,540个字面命中。新一次claim绑定本次旧run、断点、基线和保护SHA，旧所有已消费声明保留，未调用旧复位/额外验证助手。

[一次原队列无窗口续跑](<../artifacts/tieba-year/user-exit-20261109/probe-result.json>)run`20261108T181657-c0a10ecb`在02:18:48真实正常finished，exit0、`paused/batch_request_budget`：连续8受控API（含初始sync）、7份真实HTTP/正文SHA/receipt/event/ACK，**+25自身可信年度发表记录/+9字面命中**。下一尚未请求的in-flight task26196保留给正式长跑，未跳过。其暂停是本次验证预算结束，不是新的采集故障。[全量保全审计](<../artifacts/tieba-year/user-exit-20261109/audit-preservation.json>)15项恢复检查全通过：全部旧行逐列二进制值及SQLite存储类型不变、零删除/修改，旧回执条目/SHA、来源禁取/人工暂缓/reviews/冻结范围/响应前缀/历史平台停止均保留，新增25条记录的自身年度发表证据合格。[10项隔离临时测试](<../artifacts/tieba-year/user-exit-20261109/test_user_exit_once.py>)通过0.28秒；只读回执复审沿用4文件工作线程，不增加API并发。

审批包装首次因子进程PATH不存在`pwsh`而exit1，**不是采集或保全审计失败**；查明工具实际Shell为Windows PowerShell 5.1，改用其真实进程的绝对程序路径，没有安装软件/改PATH或重跑8请求。批准前再次只读完整核验DB/回执/响应/claim，并即时采样四类无残留（显式检查已退出新run PID44696可能遗留的driver），[恢复审批](<../artifacts/tieba-year/user-exit-20261109/restore-approved.json>)于02:24:58绑定审计、claim、基线、结果和实际断点SHA。随后只一次启动原`python -B scripts/supervise_tieba_campaign.py`，后台job`pwsh-314b0e6ab65f4092`持续运行。

[02:25:59交接](<../artifacts/tieba-year/user-exit-20261109/handover-20261108T182600053Z.json>)26项全通过；[真实进程证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-user-exit-handover-20261108T182556040Z.json>)显示唯一sup PID16220（venv转发38064同树）、collector24268、run`20261108T182501-fe62239e`、token`8cc2cfd53b9d409d9ef9a41f92f725f8`，专用Chrome37836实际`--headless`且主窗口句柄0，driver14240归collector所有。原档案、原队列、20条单页/已读偏移、interval3/max0均不变，无平台门禁或未知失败streak。[实际健康快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-user-exit-handover-20261108T182556040Z.json>)相较有界验证之后正式长跑又**+27年度/+6字面命中/+6真实ACK/+8 API**；本次退出恢复累计**+52年度/+15字面命中/+13真实ACK**，年度127,821/49,555，全库198,908/162,149/23，ACK25,986/API26,248。监督心跳ACK25,982是分开采样的正常滞后，不冒充实时ACK。

退出前另一个[旧缺口task26178](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000026178.json>)已查实thread1007651124请求第2页但真实HTTP200报告current_page=1/total_page=4，保留`page_data_error:detail_current_page_mismatch`，不是已证实登录门禁或删除。恢复后的[新缺口task26198](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000026198.json>)thread11164199185/page1是真实HTTP200/API4/SHA、`unattended_inconsistent_detail_api`，**不是API28删除例外**；未重开该来源，后续真实ACK按原规则清streak。原30分钟监测的频率及目标会话保持，不新增开机服务/跨DSH退出保活，不声称年度/完整楼中楼完成、语义确认、30分钟吞吐恢复或此前网络超时根因永久修复。

### 11月8日21:31：正式无限无窗口长跑恢复，26项交接全部通过

[21:31实际健康快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-extra-final-handover-20261108T133127144Z.json>)及[实际进程证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-extra-final-handover-20261108T133127144Z.json>)经[最终交接检查](<../artifacts/tieba-year/extra-validation-20261108T124804/handover-final-20261108T133127110Z.json>)26项全部通过：sup PID3264（venv转发13320同一树）、child22060、run`20261108T132540-16e76746`、launch token`dc0731747b8d43f4a57caa57e88f027b`，真实单监督/单collector/单专用Chrome41784、driver43772归child所有。Chrome实际`--headless`、MainWindowHandle=0，同一专用档案、原队列、原20条单页/偏移、interval3/max0，无门禁或unknown streak，冻结和保护SHA确认。

正式恢复后约6分钟：**+157真实年度记录/+70字面命中/+21真实ACK/+22受控API**（含初始sync）。年度123,595 records/47,803 literal hits，全库194,682 records/160,397 hits/23 analyses，checkpoint ACK25,355/API25,601；sup heartbeat ACK25,354为分开采样的1份正常滞后。整个这次超时恢复case累计**+162年度/+72字面命中**=首段失败诊断贡献5/2+额外正常8请求0/0+正式长跑157/70，不能把全部162算到额外探针。历史attempt13327—13330仍不冒充真实进度，年度/完整楼中楼/语义确认仍未完成。

21:27首份交接25/26通过、唯一未满足的是刚启动4ACK但年度新增0；没有停掉健康长跑或为了凑增长追加探针，继续原队列后21:31正年度增长已真实出现。[额外7页零新增证据](<../artifacts/tieba-year/extra-validation-20261108T124804/zero-add-page-evidence.json>)查实137 observations=136 outside_window+1 empty_text、unknown publication0、eligible0。此前两份旧整体false审计原字节保留；复合审核/审批明确同case累计与本轮0，不改变任何过滤、来源保护、门禁、超时或自动恢复白名单。

原30分钟监测仍保留，当前正式监督后台持续运行；这是实际采集恢复，**不是已完成性能优化或已证明此前网络超时根因**，也不能将约6分钟增量当成已验证30分钟吞吐。

### 11月8日21:25：同case复合保全通过，原无限无窗口监督启动中

额外授权run`20261108T130339-b6915db6`（PID26384）在21:06正常`paused/batch_request_budget`、exit0结束：25572—25579连续8受控API均HTTP200/完整响应SHA，7份新详情receipt/event/ACK，包括原“灵活就业”task25530；**额外本轮年度新增0、字面命中0**。7份详情被动网络耗时约0.22—0.94秒；原“灵活就业”报告44 observations=43 outside_window+1 empty_text，不能把有效零新增页说成API失败或为了凑正新增追加请求。全库194,525 records/160,327 hits/23 analyses，年度123,438 records/47,733 literal hits；本轮真实ACK+7，四类采集/专用Chrome根/浏览器父/owned driver均无残留。

[额外全量审计](<../artifacts/tieba-year/extra-validation-20261108T124804/audit-preservation.json>)确认全部旧行逐值/SQLite类型不变、25,400旧回执条目/文件SHA、旧run/来源禁取/人工暂缓/reviews/冻结/响应前缀/保护源码均保留，其整体`passed:false`**唯一原因是旧helper要求“额外这一轮必须正年度新增”**，不是保全或真实请求失败。第一轮原停止恢复的旧`passed:false`同样原字节保留，不能覆写或称其正常8请求成功。

独立只读概念审查认可对同case的明确组合，而非降低年度过滤或追加探针。[跨基线离线逐值/存储类型比较](<../artifacts/tieba-year/extra-validation-20261108T124804/cross-baseline-values.json>)将第一轮前194,520/160,325/23到额外前194,525/160,327/23逐列比较，缺失/改变均0，只有5条自有可信年度发表日期/2字面命中，新增ID与第一轮审计一致；再由额外前到当前全旧行保全，证明**本次恢复case累计5年度/2命中，额外轮0/0**。两段分别授权预算3与8，不冒充单个11请求探针。[复合审核](<../artifacts/tieba-year/extra-validation-20261108T124804/cumulative-restoration-review.json>)16项全通过，61项假对象/假报告隔离测试通过1.04秒；同case stop/run/SHA链、原任务HTTP/receipt/ACK、旧claims字节和全部实际保护均承接。

21:25再次刷新四类无残留并核对最新正常8请求run、授权、门禁/人工暂停/streak、全部保护SHA，独占写入[复合恢复审批](<../artifacts/tieba-year/extra-validation-20261108T124804/restore-case-approved.json>)。只一次启动原`python -B scripts/supervise_tieba_campaign.py`，headless/同档案/原队列/20条分页/原30秒截止/interval3/max0不变；**正在核验实际唯一进程树、run/token、Chrome真实headless/窗口0及正式长跑真实新增**。没有源码性能优化，尚不能声称吞吐已恢复到此前水平或底层超时根因已证实。

### 11月8日20:48新增明确授权：仅补被动阶段日志，再执行一次最多8API验证

White在问题`extra_timeout_validation`中明确选择“允许一次额外验证”，[授权记录](<../artifacts/tieba-year/extra-validation-20261108T124804/authorization.json>)只覆盖额外一次≤8受控API、无窗口、原档案/原队列、原30秒截止及所有保护；不覆盖删除旧单次声明、三来源复位或自动重复网络验证。[新增操作器](<../artifacts/tieba-year/extra-validation-20261108T124804/extra_timeout_once.py>)仅被动观察严格匹配active Transport的实际Request对象、响应头状态、正文阶段结束/失败及固定网络码，保存numeric tid/pn/rn，不保存tbs/cookies/headers/body，四类无残留均为必需。新human-extra claim由固定STOP+AUTH键独占写盘，保留原两份声明。原生产源码与请求逻辑不变。

[50项隔离测试](<../artifacts/tieba-year/extra-validation-20261108T124804/test_extra_timeout_once.py>)首轮通过1.84秒，含旧31项；独立只读审查发现的父审计退出码透传问题已修正，失败立即非零、不生成附加passed证明，网络前再复测。已建立[20:59新只读一致基线](<../artifacts/tieba-year/extra-validation-20261108T124804/baseline.json>)：194,525 records、160,327 hits、23 analyses、25,400 receipts，旧停止SHA`8fc44708de9d75bf2015616677e45e03b20bd0994cded1417b630d52bc3d0fda`与原“灵活就业”in-flight完全一致。额外诊断及审计进行中，**尚未批准或启动无限监督**；不能把当前准备/诊断进度当作年度完成或性能优化。

### 11月8日20:30：原任务真实恢复，下一请求仍超时；保全通过，正式长跑未恢复

17:37无限run`20261108T093753-e1c556a0`在19:55的详情POST attempt25568发生`Error / timeout_marker_observed`，请求阶段30.818秒，19:57 finished；没有捕获完整HTTP状态/正文SHA或原任务回执，不能据此断言服务器没收到请求、DNS故障或平台限流。原监督器按既有限制退出，不将generic Error当作可自动恢复的`TargetClosedError`。[本次原停止证据](<../artifacts/tieba-year/manual-reset-20261108T091758/local-stop-evidence-20261108T115923436368Z.json>)与原断点保留。

依据[既有定时维护授权](<../artifacts/tieba-year/recovery-20261108T115715/authorization.json>)，先通过[31项假运行/临时目录隔离测试](<../artifacts/tieba-year/recovery-20261108T115715/test_recover_timeout_once.py>)，再建立[20:15一致只读保全基线](<../artifacts/tieba-year/recovery-20261108T115715/baseline.json>)：194,520条旧records、160,325条旧hits、23条旧analyses、25,399个旧receipt条目。新[停止绑定操作器](<../artifacts/tieba-year/recovery-20261108T115715/recover_timeout_once.py>)在网络前以campaign级固定run ID独占claim消费一次诊断；诊断/恢复分别要求新鲜OS证据，含owned_drivers，不能换证据目录再次探针。没有执行第二次三来源复位、修改生产runner/监督/导入/解析源码或放宽门禁。

[20:16普通无窗口有界诊断](<../artifacts/tieba-year/recovery-20261108T115715/diagnostic-result.json>)run`20261108T121602-6e746a67`最多8个受控API请求，但实际只调用3个：同步25569、原“8+1”thread`10603589804`第1页详情25570、下一“灵活就业”thread`3361253762`第1页详情25571。原任务真实HTTP200/正文SHA、durable receipt/event与Imported ACK逐项关联，新增**5条年度记录、2个字面命中、1份真实ACK**。下一POST在30.564秒后再次timeout；[被动API日志](<../artifacts/tieba-year/recovery-20261108T115715/browser-diagnostic.jsonl>)记录该请求`ERR_ABORTED`。源码确有30秒AbortSignal截止，现象符合客户端请求超时，但仍不证明精确底层原因，也未区分等待响应头与读取正文阶段。诊断exit2/`paused_local_error`，不是正常预算暂停；原最多8额度不能用外层循环继续消耗剩余请求。

[完整保全审计](<../artifacts/tieba-year/recovery-20261108T115715/audit-preservation.json>)确认194,520条旧记录、160,325条旧命中和23条旧分析逐值不变，零删除/修改；25,399个旧回执SHA/条目、旧run、来源禁取、人工deferral/review、冻结范围及响应前缀保留，5条新记录自身年度发表证据合格。**数据保全通过，但综合恢复条件未通过**，未启动无限监督，未跳过下一in-flight task。

[20:25基础检查](<../artifacts/tieba-year/recovery-20261108T115715/network-infrastructure-20261108T122525350280Z.json>)仅一次DNS与一次直接TCP443连接，零HTTP/API、零浏览器启动、零配置改动：域名可解析、TCP可连接，当前空闲内存约3.2GiB，注册表ProxyEnable关闭、AutoConfigURL未设置。这些结果不证明浏览器路径或HTTP应用响应正常，不能据此认定服务器/代理/内存根因。

[20:30最新健康](<../artifacts/tieba-year/manual-reset-20261108T091758/health-timeout-terminal-final-20261108T123022006Z.json>)及[OS进程证据](<../artifacts/tieba-year/manual-reset-20261108T091758/processes-timeout-terminal-final-20261108T123022006Z.json>)确认采集、专用Chrome根及父进程、owned Playwright driver全空；[失败诊断终止审核](<../artifacts/tieba-year/recovery-20261108T115715/incident.json>)及campaign级[该diagnostic run审核声明](<../data/tieba_year/campaign-20251026-20261025/operator-recovery-claims/20261108T121602-6e746a67.json>)持久保留，自动追加API预算0。不能把诊断自己产生的新finished stop解释成又一个未审核生产停止，再连锁探针。原30分钟监测未更改；额外真实验证须另获White明确授权，不自动再清保护、不改身份/代理、不打开窗口。完整年度及完整楼中楼仍未完成；此次未做吞吐性能优化。

### 11月8日17:17授权：一次复位及保全通过，17:37恢复无限无窗口采集

White明确回复“就是具体什么原因出现了什么情况 那就让他复位吧”，[本次授权记录](<../artifacts/tieba-year/manual-reset-20261108T091758/user-authorization.json>)仅绑定原finished run`20261108T062951-cacd6db9`及断点SHA`d81b1c13f4436184634049e5a0f1c43d37927fe875f57197e232f36346880539`。这不是以后自动清门禁/失败计数的许可，也不允许重开来源、改身份/代理或有窗口回退。新建[一次性人工入口](<../artifacts/tieba-year/manual-reset-20261108T091758/manual_reset_once.py>)，仅复位已审核三来源本地保护，不使用`--resume-after-manual`；原platform-stop文件、旧run字段、quarantine与来源禁取保留，原门禁/计数/人工review同时记录到持久人工复位历史。独占claim和原停止SHA绑定防止针对同一次停止再次复位或重复探针。[15项隔离复位测试](<../artifacts/tieba-year/manual-reset-20261108T091758/operator-tests.xml>)通过，假断点/临时目录，禁止生产数据、数据库、网络和子进程访问。

[17:26一致保全基线](<../artifacts/tieba-year/manual-reset-20261108T091758/baseline.json>)包含190,573条记录/158,856条命中/23条分析、24,818个旧回执条目；新备份`quick_check`通过，其SHA与15:26已审核备份相同，原断点/响应前缀不变。[实际复位](<../artifacts/tieba-year/manual-reset-20261108T091758/manual-reset-applied.json>)于17:28完成，plan逐值不变、三个异常来源仍禁取，复位新增真实ACK为0。

一次[普通无窗口8请求验证](<../artifacts/tieba-year/manual-reset-20261108T091758/diagnostic-result.json>)run`20261108T092832-8baa218e`于17:31正常finished，exit0、`paused/batch_request_budget`，不是新的故障；专用档案、真实runner、路由/20条页尺寸/3秒间隔不变。[17:32实际健康采样](<../artifacts/tieba-year/manual-reset-20261108T091758/health-diagnostic-20261108T093223772Z.json>)确认新增7份真实入库ACK、71条年度记录、14个字面命中；当前ACK24,752，年度119,557条记录/46,276个字面命中，原73份quarantine不变。未出现新门禁或未知失败streak。此时旧监督元数据仍保留15:14停止摘要，不能把它当作新的平台阻断。

完整[保全审计](<../artifacts/tieba-year/manual-reset-20261108T091758/audit-preservation.json>)于17:36通过：190,573条旧记录、158,856条旧命中、23条分析逐值未变，24,818份旧回执SHA全部匹配，全部旧receipt条目、run、来源禁取、人工deferral及原响应前缀保留；8次真实HTTP200/SHA与7份新ACK关联，新增71条年度记录均通过自身时间证据验证。正式恢复前[18项隔离测试](<../artifacts/tieba-year/manual-reset-20261108T091758/operator-pre-restore-tests.xml>)通过，并补充检查无Chrome时仍不能漏掉断点PID归属的Playwright驱动；原停止文件与历史人工review再次核验未变。

**17:37已恢复原监督器CLI的唯一无限无窗口长跑**，run`20261108T093753-e1c556a0`，真实runner PID39068/监督PID28776，`--max-api-requests 0 --interval 3 --skip-failed-pages`，原档案/分页/路由不变。[17:42真实handover](<../artifacts/tieba-year/manual-reset-20261108T091758/handover-20261108T094208405Z.json>)26项全通过：实际PID/父子/run/token归属、唯一监督树/collector/专用Chrome根进程、真实`--headless`、主窗口句柄0、驱动归属、冻结范围、无当前平台门禁/未知失败streak、真实ACK和年度记录增长。相比普通验证后的基线，正式恢复段新增8份ACK/152条年度记录/53个字面命中；[独立健康快照](<../artifacts/tieba-year/manual-reset-20261108T091758/health-handover-20261108T094147060Z.json>)年度119,709条记录/46,329个字面命中，全库190,796条记录/158,923条命中/23条分析。断点、数据库、监督元数据、OS分别读取而非同一原子快照，不能把监督心跳当作新ACK。复位和恢复合计年度记录新增223、字面命中新增67；不声称年度或完整楼中楼完成。原30分钟监测继续；不自动再清保护、不重试三个禁取来源，不绕过平台访问/登录/验证码门禁或打开窗口。

### 11月8日15:14：三来源无ACK保护，后续页时间解析离线修复

无限无窗口run`20261108T062951-cacd6db9`于15:14:04 finished；[15:15:16实际健康采样](<../artifacts/tieba-year/gate-20261108T071514498Z/health-stop-20261108T071514498Z.json>)确认准确停因为`consecutive_unknown_page_failures`，不是已证实登录/验证码，也不是新的`fetch_failed`。监督器的`platform_gate`是汇总原因。task24936/thread`7404683885`详情第4页与task24937/thread`10864891637`详情第2页分别保存为[日期冲突quarantine](<../data/tieba_year/campaign-20251026-20261025/quarantines/be50aac1ac63acac-0000024936.json>)、[日期冲突quarantine](<../data/tieba_year/campaign-20251026-20261025/quarantines/be50aac1ac63acac-0000024937.json>)；随后[task24938/thread11163668194失败证明](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000024938.json>)绑定真实POST attempt24975、HTTP200/API4和响应SHA`bf1b4ea697136f5ff67a35b90b2825b5207db2406a87b03cb38aacfeee853779`。响应固定标记只有`deleted`，没有保留可证明精确删除文案的正文，不能当作API28删除例外。三个不同来源连续无真实入库ACK，按既有规则持久停止，三个缺口/禁取均保留。[真实进程采样](<../artifacts/tieba-year/gate-20261108T071514498Z/processes-stop-20261108T071514498Z.json>)确认采集、监督与专用Chrome均已退出，没有重复启动。

相较14:50真实快照，停止前新增94份真实入库ACK、613条年度记录、286个字面命中；当前ACK24,745，年度119,486条记录/46,262个字面命中，全库190,573条记录/158,856条命中/23条分析；73份quarantine不是已完成采集。[本次一致保全基线](<../artifacts/tieba-year/gate-20261108T071514498Z/baseline.json>)于15:26完成：备份`quick_check`通过，冻结范围、原代码、原断点/响应前缀/监督元数据和两次冲突的6份原SHA输入保存，未回滚数据。

已定位两个日期冲突的直接路径：[详情投影器](<../scripts/tieba_public_api.py>)在缺少楼主时间时无条件使用`thread.create_time`。上述第4/2页的该值分别等于当页首条回复时间，与已保存的独立楼主日期矛盾；thread`7404683885`之前第2/3页也随首条回复时间变化，只因仍在同一天未触发日期冲突。最小修复仅允许**明确第1页**在缺楼主时间时使用该字段；其他页或页码未辨明时主题时间未知，明确`first_floor.time`及每条回复自己的时间不变。没有放宽[导入日期冲突校验](<../scripts/import_tieba_year.py#L219-L242>)、年度发表证据、请求路由/页大小/间隔、未知码许可或监督自动恢复范围。新增测试覆盖后续/未辨明页不借回复日期、第1页兼容、明确楼主时间和2021主题不能借2026回复时间冒充年度主题。

[本次隔离回归](<../artifacts/tieba-year/gate-20261108T071514498Z/regression-20261108T073027Z.json>)于15:30:27完成，**906项通过（133.79秒）**；共享真实runner、假采集、临时数据库/回执，禁止测试访问生产数据库/campaign/profile及外网，允许Windows事件循环本地IPC和stdlib隔离测试的Python子进程。测试期间生产源码与真实断点SHA均不变，修复后解析器SHA为`9341414ff782d23e87d52fc1dba1af8441691b8ff8d8f118fe26a561b2cc71a4`。[保存字段离线复核](<../artifacts/tieba-year/gate-20261108T071514498Z/forensic-review.json>)复现两份原输入的真实日期冲突；仅在临时派生测试副本中采用修复投影，两次准备均通过，回复投影不变。这不是原始API正文重放，测试计划0/46条不能称新增生产记录或ACK。原6份回执文件SHA及完整响应前缀不变。[15:30:35保全审计](<../artifacts/tieba-year/gate-20261108T071514498Z/audit-preservation.json>)全部通过：190,573条旧记录、158,856条旧命中、23条旧分析逐值/存储类型/主键均不变，缺失/改变/新增均0；冻结范围、真实断点和4个保护SHA不变。零新增的年度有效检查只是空集合通过，不是新增采集进度。

当前**离线日期修复已完成，生产仍因持久保护停止**，未运行生产探针，未回放或改写quarantine，未重开三个来源，未清门禁或streak；派生测试副本不是平台新响应或ACK。修复解析代码本身不构成持久保护的恢复授权；正常启动仍会被三来源streak的启动前检查拒绝，不能仅用`--resume-after-manual`绕过。原30分钟监测保留；恢复需White明确决定本次保护的人工处理，不能对旧停止重复套用已完成的fetch诊断入口。年度与完整楼中楼仍未完成。

### 11月8日14:12：新的详情fetch停止与单次恢复验证

run`20261108T045404-a13d1e94`于14:12记录finished，仍为Playwright `Error`/`fetch_failed`，不是可自动恢复的`TargetClosedError`。[本次新停止基线](<../artifacts/tieba-year/recovery-20261108T0612/baseline.json>)独立绑定task`be50aac1ac63acac-0000024747`、thread`11130482018`、“抽象”详情第1页与POST attempt24781（14:11:50—14:12:16），没有HTTP状态或响应SHA；实际采集/专用Chrome已退出，无平台门禁、人工暂停或未知失败streak。一致SQLite备份`quick_check`通过，189,433条旧记录、158,326条旧命中、23条旧分析以及24,630份旧回执条目和完整响应前缀保全，没有回滚数据。

[本次新停止专属恢复入口](<../artifacts/tieba-year/recovery-20261108T0612/recover_once.py>)只绑定这次尚未诊断的停止，不执行此前已审查停止的探针。生产源码SHA未变，仍是同一档案、Chrome通道、原队列、3秒间隔与`headless=True`。一次8请求的[诊断结果](<../artifacts/tieba-year/recovery-20261108T0612/diagnostic-result.json>)run`20261108T062312-5164593a`于14:25正常finished，`paused`/`batch_request_budget`、exit0；原失败task已真实导入。[14:27:48只读快照](<../artifacts/tieba-year/recovery-20261108T0612/health-during-audit-20261108T062746584Z.json>)确认+7真实ACK、+66年度记录、+25字面命中，无门禁或未知失败积累。[诊断日志](<../artifacts/tieba-year/recovery-20261108T0612/browser-diagnostic.jsonl>)只保存固定网络码与合法API路由/方法；附属资源DNS/ERR_ABORTED不能证明原失败API的底层原因，不据此改DNS、身份、代理或扩大自动恢复白名单。

本次24,630份旧回执采用4个只读文件工作线程逐份沿用原路径范围与SHA校验，不增加接口并发或重试。[临时目录验证](<../artifacts/tieba-year/recovery-20261108T0612/verify_helper_isolated.py>)的正确SHA、损坏拒绝、越界拒绝3项通过；测试安装生产数据/专用档案、SQLite连接及网络/子进程访问禁令。[14:28:41完成的保全审计](<../artifacts/tieba-year/recovery-20261108T0612/audit-preservation.json>)全部通过：189,433条旧记录、158,326条旧命中、23条旧分析逐值未变，缺失/改变均0；24,630份旧回执条目及文件SHA、旧run、响应前缀、来源禁取/人工暂缓、冻结范围、平台停止历史和4个保护SHA均保留，66条新增年度发表证据合格。[本次停止/成功诊断审查绑定](<../artifacts/tieba-year/recovery-20261108T0612/review-20261108T045404-a13d1e94.json>)已经passed，不得再针对这个已审查停止重复探针。14:29恢复唯一无限无窗口监督器，后台job`pwsh-1fef3bdb590341b9`、监督PID47332、采集PID47076、run`20261108T062951-cacd6db9`；[恢复前实际进程证据](<../artifacts/tieba-year/recovery-20261108T0612/processes.before-restore.json>)为空，启动前已核对审计/审查/诊断run及当前断点SHA。[14:31:19独立交接核验](<../artifacts/tieba-year/recovery-20261108T0612/checks-handover-20261108T063117358Z.json>)全部26项通过，[真实进程证据](<../artifacts/tieba-year/recovery-20261108T0612/processes-handover-20261108T063117358Z.json>)确认唯一监督/采集树、真实PID/父子/run/token绑定、同一专用Chrome实际`--headless`且主窗口句柄0、driver归采集器、总预算0、冻结范围与4个保护SHA；无门禁或未知失败积累。[交接健康快照](<../artifacts/tieba-year/recovery-20261108T0612/health-handover-20261108T063117358Z.json>)确认恢复后+5真实ACK、+18年度记录、+18字面命中，本次14:12停止后的诊断与恢复累计+12 ACK、+84年度记录、+43字面命中；年度118,430条记录/45,775个字面命中，全库189,517条记录/158,369条命中/23条分析。监督心跳24573与健康ACK24575来自分开采样，小滞后不是失败；API累计含历史4次模拟，不能全部称真实。原30分钟监测继续，不新增服务/开机任务，年度及完整楼中楼仍未完成。

### 11月8日12:35：详情fetch失败后的实际恢复

原无限run`20261107T164414-7fb775d8`于12:35正常记录finished后因Playwright `Error`停止，固定分类为`fetch_failed`；监督器拒绝将它当作`TargetClosedError`自动重启。[本次停止基线](<../artifacts/tieba-year/recovery-20261108T0435/baseline.json>)绑定task`be50aac1ac63acac-0000024408`、thread`10991493168`、详情第1页、真实POST attempt24439；失败时没有HTTP状态或响应SHA，不能把它算作成功响应或入库。实际采集/专用Chrome均已退出，无平台门禁、人工暂停或未知失败积累；一致SQLite备份`quick_check`通过，停止时187,595条记录、157,603条命中、23条分析保全。

[本次独占的一次性恢复入口](<../artifacts/tieba-year/recovery-20261108T0435/recover_once.py>)沿用生产原队列、同一专用档案、Chrome通道、`headless=True`、3秒间隔，仅一次8请求，不修改生产源码、门禁或自动恢复白名单。[诊断结果](<../artifacts/tieba-year/recovery-20261108T0435/diagnostic-result.json>)run`20261108T043926-ace3ef42`正常finished于`batch_request_budget`，原失败task已真实导入。[诊断后快照](<../artifacts/tieba-year/recovery-20261108T0435/health-after-diagnostic.json>)确认8个真实HTTP/SHA响应、7份新增ACK、118条新增年度记录、22个新增字面命中，无门禁或未知失败积累。具体底层网络原因仍未证实；[诊断日志](<../artifacts/tieba-year/recovery-20261108T0435/browser-diagnostic.jsonl>)的附属资源DNS/ERR_ABORTED没有绑定到失败API，不能作因果结论，也没有据此改DNS、身份或代理。

[12:52完成的只读保全审计](<../artifacts/tieba-year/recovery-20261108T0435/audit-preservation.json>)通过：全部187,595条旧记录、157,603条旧命中、23条旧分析逐值不变（缺失/改变均0），24,294份旧回执条目和文件SHA、旧run、响应前缀、冻结范围、人工暂缓与全部来源禁取保留；118条新增真实记录自身年度发表证据全部合格。[停止/成功诊断绑定](<../artifacts/tieba-year/recovery-20261108T0435/review-20261107T164414-7fb775d8.json>)防止后续对同一已审查停止重复探针。核验较慢时保留原审计进程，不重复启动审计或诊断。此次生产源码SHA未变，没有在生产写入期间重跑原559项回归。

12:54恢复唯一无限无窗口监督器（后台job`pwsh-b958fc1744ea479c`，监督PID33608、采集PID39044、run`20261108T045404-a13d1e94`）；恢复前[实际进程快照](<../artifacts/tieba-year/recovery-20261108T0435/processes.before-restore.json>)为空。首次启动包装在读取UTF-8审计JSON时误用本机PowerShell默认ANSI，中文路径被错误解码为非法JSON转义，尚未执行生产启动即退出；明确`-Encoding UTF8`后再核验并启动，未改审计数据或生产源码。

[12:56:42最终交接](<../artifacts/tieba-year/recovery-20261108T0435/checks-final-20261108T045639325Z.json>)全部26项通过：[真实进程证据](<../artifacts/tieba-year/recovery-20261108T0435/processes-final-20261108T045639325Z.json>)确认唯一监督/采集树、PID/run/token绑定、同一专用Chrome真实`--headless`且主窗口句柄0、driver归属采集器、无限总预算、冻结范围和4个保护SHA。[健康快照](<../artifacts/tieba-year/recovery-20261108T0435/health-final-20261108T045639325Z.json>)确认恢复后又新增5份真实ACK、15条年度记录、3个字面命中；本次停止后的诊断加恢复累计新增12份ACK、133条年度记录、25个字面命中，年度116,641条记录/45,034个字面命中，全库187,728条记录/157,628条命中/23条分析。

首次交接采样时刚保存task24416的待导入回执，因此ACK尚未增长，且上一来源留下单项未知失败streak，不是采集器再次停止。[来源失败证明](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000024415.json>)绑定task24415、thread`11146832426`、详情第1页、HTTP200/API4、SHA`bd0bc1fa6f4e4f40283261c2bb0cfb3acaf290cf270eb349b2c37408b01793f8`，按既有规则持久禁取为`unattended_inconsistent_detail_api`；随后真实ACK按原规则清除streak，最终交接通过，没有人工清streak、重开来源或重复诊断。原30分钟提醒保持有效；完整年度与楼中楼仍未完成，字面命中不是语义确认。

### 11月8日：默认无浏览器窗口采集

White要求不显示浏览器窗口、继续后台采集。原监督器于00:31收到合作暂停请求，当前页提交后正常退出；没有强杀浏览器或回滚断点。[00:32切换基线](<../artifacts/tieba-year/headless-20261108/baseline.json>)保存当前141,845条记录、139,343条命中、23条分析的一致数据库备份，`quick_check`通过；年度记录70,758条，旧源码、断点与响应前缀也保全。

[采集器](<../scripts/run_tieba_campaign.py#L874>)默认使用同一专用持久Chrome档案、同一Chrome通道的`headless=True`，新run持久化`headless: true`供核验。这只是不显示窗口，后台浏览器进程仍然存在；请求接口、分页尺寸、3秒节奏、年度窗口、入库和所有停止门禁不变。监督器未修改，有限自动恢复也使用同一个无窗口采集器。

[无窗口隔离回归](<../artifacts/tieba-year/headless-20261108/regression-20261107T164011Z.json>)559项通过（68.59秒），包括[新增启动模式/验证码保护测试](<../tests/test_tieba_headless.py>)；当前源码SHA为`2609cb08d1d87c080e510cf58a4891893157bf002122a78cca21a01bf716010a`，测试前后真实断点及源码不变。最初入口生成因Windows命令行引号失效没有执行测试，改为UTF-8脚本；随后额外网络hook误拦Windows asyncio内部socketpair，移除这项非必要扩展、保留原已验证生产档案隔离后回归通过，失败报告保留。测试从未运行真实浏览器或采集。

一次普通原队列无窗口验证（run`20261107T164158-e5f41716`）正常停于8请求预算，取得7份真实入库ACK，新增58条年度记录、8条字面命中；[探针快照](<../artifacts/tieba-year/headless-20261108/health-after-probe.json>)确认无平台门禁、无未知失败积累、`headless:true`和真实完成时间。[本次保全审计](<../artifacts/tieba-year/headless-20261108/audit-preservation.json>)通过：141,845条旧记录、139,343条旧命中、23条旧分析逐值不变，17,086份旧回执文件SHA和条目、旧响应前缀、旧run字段、人工暂缓、来源禁取及冻结范围保留；其数据库快照中的58条新增年度发表证据合格。审计的断点与数据库采样不是原子快照，不混为同一时刻。

00:44恢复唯一不限总请求监督器（后台job`pwsh-bc562559a38145c7`，监督PID40400、采集PID42316、run`20261107T164414-7fb775d8`）。[00:45交接检查](<../artifacts/tieba-year/headless-20261108/handover-checks.json>)全部通过：[真实进程证据](<../artifacts/tieba-year/headless-20261108/processes-handover.json>)显示专用Chrome44136实际带`--headless`，主窗口句柄0，浏览器driver32808归采集器所有；run/token/PID及唯一监督/采集树匹配。相较无窗口探针结束又新增10份真实ACK、49条年度记录和22条字面命中；相较本次切换前累计新增107条年度记录、30条命中，年度70,865条记录/26,779条字面命中，全库141,952条记录/139,373条命中/23条分析。原30分钟提醒继续检查，并保持默认无窗口模式；不新增开机服务或保证断电/休眠后自动恢复。

人工验证仍需White明确授权后使用[专用验证入口](<../scripts/open_tieba_verification.py>)显示窗口，由本人完成站点正常要求；采集不自动打开人工窗口，不绕过验证码，也不扩大监督器恢复白名单。

### 11月8日：停止后的实际排查与有限恢复

11月7日20:35采集因详情请求的Playwright `Error`停止；监督器正确拒绝把它当作`TargetClosedError`自动恢复，但后续检查只重复报告停止、未推进处理，是监测执行的问题。White于11月8日00:01明确要求排查修复，而不是继续只报告失败。

[00:03修复基线](<../artifacts/tieba-year/recovery-20261108/baseline.json>)保全32,275,839字节断点、完整响应前缀、原监督元数据/生产源码，以及一致SQLite备份（141,033条记录、139,081条命中、23条分析）；数据库`quick_check`通过。没有回滚数据或清门禁。

[一次性8请求诊断](<../artifacts/tieba-year/recovery-20261108/diagnose_bounded.py>)沿用正式采集器、原专用档案与冻结队列，不循环重试、不使用人工门禁恢复参数。[00:07验证快照](<../artifacts/tieba-year/recovery-20261108/health-after-probe.json>)显示8个真实接口请求、7个真实入库ACK、新增7条年度记录和1条字面命中，原失败task16999已导入；正常停止于`batch_request_budget`，不是再次异常。原旧错误没有保存有效消息，具体低层根因无法追溯证明；[诊断日志](<../artifacts/tieba-year/recovery-20261108/browser-diagnostic.jsonl>)中未绑定API的附属资源`ERR_ABORTED`/`ERR_NAME_NOT_RESOLVED`不能当作旧详情请求的原因。

最小代码改动仅补充[固定浏览器异常分类](<../scripts/run_tieba_campaign.py>)：只接受真实Playwright异常，首行截去URL后匹配固定标记/有限网络错误码，真实TimeoutError仅标为浏览器操作超时；不保存消息、URL参数、Cookie、tbs、请求字段或响应正文。分类进入该失败请求审计、runtime及对应run，新run清理当前旧分类但保留历史run。**分类不参与重试、门禁或监督恢复判断**，原`TargetClosedError`的PID/run/token/finished/无进展边界及原子保存节奏均未改。

[聚焦隔离回归](<../artifacts/tieba-year/recovery-20261108/regression-20261107T161220Z.json>)557项通过（71.18秒），包括[新增隐私/错误持久化测试](<../tests/test_tieba_browser_error.py>)；[回归入口](<../artifacts/tieba-year/recovery-20261108/run_focused_regression.py>)禁止测试访问真实数据库、campaign和浏览器档案，源码与真实断点SHA在测试前后保持不变。此次没有重新运行独占输出的历史生成器。[停止/诊断绑定记录](<../artifacts/tieba-year/recovery-20261108/review-20261107T035930-e653163e.json>)防止后续提醒对同一已审查旧停止重复探测。

[只读保全审计](<../artifacts/tieba-year/recovery-20261108/audit-after-probe.json>)已通过：141,033条旧记录、139,081条旧命中、23条旧分析逐值不变，16,952份旧回执文件SHA/原条目、旧响应前缀、已完成run字段、人工暂缓和来源禁取保留。其较晚数据库快照中43条新增真实记录自身年度发表证据合格；campaign检查点采样更早，两者不是同一时刻。

00:13恢复了唯一正式监督器（原有限`TargetClosedError`策略不变），单次总请求预算0。[00:17:33健康快照](<../artifacts/tieba-year/recovery-20261108/health-final.json>)相较停止基线新增36个真实ACK、223条年度记录和83条字面命中；年度累计70,169条记录/26,570条字面命中，全库141,256条记录/139,164条命中/23条分析。[最终交接核验](<../artifacts/tieba-year/recovery-20261108/final-checks.json>)确认真实监督PID35428、采集PID18992的唯一进程树、run/token绑定、无限预算、无平台门禁、已测源码SHA及catalog/Weibo保护SHA均正确；监督心跳ACK可稍落后于实时断点，不等于停机。完整年度和完整楼中楼仍未完成。

原30分钟提醒保持原频率和会话，改为“监测并处理贴吧年度采集异常”：发现本地停止须保全证据、排查、做最小修复与有界真实验证；同一finished stop不能重复相同诊断，不能扩大监督器自动恢复白名单或清门禁。只有White明确要求停止才能合作暂停并删除原提醒，技术失败不是删除授权。

### 11月7日：断点恢复与单次运行处理量/吞吐提速

White明确关心一轮持续采集能处理更多，不要求保证重启自恢复。恢复短探针的4个API请求、50条新增只是有界验证，**不是正式批次的条数上限**。正式监督器始终采用`--max-api-requests 0 --interval 3`，一次运行持续处理原队列，直到队列/门禁/真实停止；不按50条或数百条人为停批。单页实际入库数量由接口内容、本项发表证据和年度过滤决定，不能保证每页固定新增数量。没有修改已读分页的尺寸、年度范围或原143个查询。

11:26[重启后基线](<../artifacts/tieba-year/reboot-20261107/health-before.json>)及[实际进程证据](<../artifacts/tieba-year/reboot-20261107/processes-before.json>)显示没有采集/监督进程，旧`running`标签已经陈旧；最后持久断点为01:41:26。[恢复前备份清单](<../artifacts/tieba-year/reboot-20261107/baseline.json>)保存检查点/旧监督元数据/审计前缀及一致SQLite备份；13,236份旧回执SHA核验、数据库quick_check通过。首次普通恢复在0个API请求时出现首页`goto`本地Error，未据此清门禁或自动循环网络重试。[单次首页诊断](<../artifacts/tieba-year/reboot-20261107/homepage-diagnostic.json>)实测HTTP200、同源、无挑战且断点不变，随后4请求普通恢复取得3个真实ACK，新增50条记录、9条字面命中，正常停于`batch_request_budget`。[恢复后逐值审计](<../artifacts/tieba-year/reboot-20261107/audit-after-probe.json>)通过：原121,954条记录、132,898条命中、23条分析无缺失/变化，回执、冻结计划、来源禁取、人工暂缓及原运行字段保留；既有恢复逻辑只为未结束旧run追加中断观察，不伪造旧完成时间。

提速只改[采集器的原子保存](<../scripts/run_tieba_campaign.py#L53-L72>)：把大量小写入的`json.dump`改为`json.dumps`后一次`write`，原保存次数、`flush/fsync`、同目录原子替换和既有Windows限定有界替换保持不变。对同一27,691,771字节冻结断点各做3次[本机离线测量](<../artifacts/tieba-year/reboot-20261107/checkpoint-benchmark.json>)，字节完全一致；序列化+写入+fsync中位耗时 **0.948秒→0.299秒**，每次保存节约约0.649秒。局部约3.17倍不是整体采集3倍；网络、3秒间隔、完整状态复制等开销仍在。没有加快平台请求频率或并行开采集器。[聚焦离线测试](<../artifacts/tieba-year/reboot-20261107/optimization-focused-tests.xml>)193项通过，包括字节等价、单次写入、flush/fsync/close/replace顺序、无效JSON/持久化失败保留旧文件、重启恢复和门禁。

11:44:02唯一监督器已恢复长期运行，后台job`pwsh-7dc4a874f69c4919`、监督PID6644、子采集PID16948、run`20261107T034402-29485534`；[进程与令牌校验](<../artifacts/tieba-year/reboot-20261107/handover-checks.json>)全部通过。[11:46移交快照](<../artifacts/tieba-year/reboot-20261107/health-handover.json>)相较短探针 **+19真实ACK、+126年度记录、+47字面命中**；正式累计51,043条记录、20,360条字面命中，全库23条分析保留。这里是实际持续入库，不是只改了配置。原30分钟提醒已更新为新进程树和本次快照入口，下一轮11:49:21上海时间；提醒不授予盲重启/清门禁权限。年度与完整楼中楼仍未完成。

11:47—11:48发生本次验证操作造成的隔离事故：新迁移的原子测试错误地另导入一个runner对象，隔离夹具仍绑定历史共享对象，触及生产运行元数据。监督器因身份不匹配停止，随后真实采集器的最终原子替换遇到WinError32；回归已中止。[现场证据](<../artifacts/tieba-year/reboot-20261107/test-isolation-continued/incident.json>)保留生产主检查点、空临时文件、响应和监督元数据，不回滚或删除历史。[只读回执/库核验](<../artifacts/tieba-year/reboot-20261107/test-isolation-continued/real-receipts-verification.json>)通过：42份新导入回执所选择的199个真实记录ID全部在生产库，旧回执及冻结计划保留，未清门禁。5个PID36756的测试run及审计attempt13327—13330为模拟同步错误，不是真实平台请求，也没有响应正文或新增回执；原始行保留，累计attempt统计含这4项，不能将其冒充采集进展。修复恢复共享runner绑定，完整回归启动器额外禁止任何测试访问生产campaign/浏览器档案或真实数据库，并核对测试前后生产断点SHA。11:58[受保护的完整生产回归](<../artifacts/tieba-year/reboot-20261107/regression-20261107T035811Z.json>) **1,526项通过**，生产代码和断点SHA均未变。初轮旧原子测试仍钩住`json.dump`而16项失败的[报告](<../artifacts/tieba-year/recovery-20261106/regression-20261107T034421Z.json>)及被中止的隔离事故日志保留；新[等价原子测试](<../tests/test_tieba_atomic_checkpoint.py>)改钩`json.dumps`、保留原同字节/fsync/有界重试断言，并额外检查真实write失败不重试且旧文件不变，未删除失败案例或减弱持久化检查。

隔离修正后，8请求普通恢复从原`抽象`任务真实继续并正常预算暂停；11:59:30再交给唯一不限总请求监督器，最终后台job`pwsh-058976094e8640bd`、监督PID34440、子PID16680、run`20261107T035930-e653163e`。[12:00:55最终快照](<../artifacts/tieba-year/reboot-20261107/health-final.json>)相较事故后基线 **+23真实ACK、+54年度记录、+19字面命中**，正式累计51,120条记录、20,389条字面命中；[最终进程/令牌校验](<../artifacts/tieba-year/reboot-20261107/final-checks.json>)全部通过，平台门禁与未知失败streak均无活动值。不是只有心跳或配置变化。

[最终逐值保全审计](<../artifacts/tieba-year/reboot-20261107/audit-final.json>)通过：原121,954条记录、132,898条命中、23条分析均无缺失或修改，13,236份旧回执SHA、原字段、冻结计划、来源禁取、人工暂缓及旧响应前缀保留；审计快照新增244条真实记录全部按自身发表证据满足年度窗口。数据库/检查点/进程分开取样，稍后的最终快照新增253条，不与审计快照混为同一时刻。原30分钟提醒现已更新为最终进程树和证据入口，下一轮12:19:21上海时间。年度采集仍未完成，后台继续原队列，不设开机服务或保证重启自恢复。

### 11月6日：API28“主题已不存在”误判停机修复

13:35:31上海时间，查询“上岸”的线程`3553901119`第1页在HTTP200下返回API28及`not_found`标记，旧分类器触发本地平台保护停机。旧[第9389次响应审计](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L9389>)没有保存完整错误文本，不能仅凭28或该标记认定平台封禁，也不能据此直接跳过。

14:02在原专用档案做[有界单来源诊断](<../artifacts/tieba-year/repair-api28-20261106/diagnostic.json>)：同源首页正常、会话同步成功，原详情请求明确返回 **“您浏览的主题已不存在，去看看其他贴子吧”**。这证明该来源当前明确不存在，不断言物理删除原因；诊断未导入数据、未变更检查点，旧响应与新诊断响应SHA分别保留，不声称恢复了旧响应全文。

[采集器](<../scripts/run_tieba_campaign.py>)仅增加“真实详情POST上下文＋code28＋此精确全文”的来源缺口判定；其他28、其他文案、搜索/同步接口仍不能套用该规则。两种skip模式下顶层登录/验证码/权限/会话等提示优先，默认删帖跳过分支也核对真实响应路由/方法/HTTP/SHA。没有把28整体加入可跳过白名单，没有修改监督器重启规则。来源不存在不增加也不清空未知失败连续计数，真实ACK才清空。

[生产回归](<../artifacts/tieba-year/recovery-20261106/regression-20261106T061138Z.json>) **1,332项通过**；新增[分类及集成测试](<../tests/test_tieba_missing_topic.py>) **171项通过**（[XML结果](<../artifacts/tieba-year/repair-api28-20261106/missing-topic-tests.xml>)）；[一次性修复的隔离副本测试](<../tests/test_tieba_missing_topic_resolution.py>) **10项通过**，覆盖证据变化拒绝、已保存回执优先、冲突证明拒绝、检查点边界崩溃及幂等恢复。合计1,513项；不是针对旧staging副本的测试。

[一次性离线处理](<../artifacts/tieba-year/repair-api28-20261106/resolve_source_stop.py>)以原检查点/run/task及旧响应和新诊断的独立哈希为前提，先准备[审计计划](<../artifacts/tieba-year/repair-api28-20261106/resolution.prepared.json>)，再持久保存真实新诊断对应的失败证明，原子更新为来源缺口，解除的仅是此次已被证实的本地误判。旧platform-stop文件、旧运行历史、已导入回执和人工禁取决定不删除、不重写；该页没有回执/ACK，不推进已读页、不算完成。未使用`--resume-after-manual`，未绕过真实平台校验。

[短验证快照](<../artifacts/tieba-year/repair-api28-20261106/health-probe.json>)确认6次API请求、5个真实导入ACK，库新增为0；正常停于`batch_request_budget`且无残留进程。14:33:37交给唯一监督器持续运行，不设请求总预算，原3秒最小间隔保留。新的后台任务ID为`pwsh-b632f6af119c495b`，监督器PID31940、子采集器PID37064，venv转发器38144属于同一进程树；run为`20261106T063337-60d8193a`。[进程证据](<../artifacts/tieba-year/repair-api28-20261106/processes-handover.json>)与[绑定/代码哈希校验](<../artifacts/tieba-year/repair-api28-20261106/handover-checks.json>)通过。进程证据由PowerShell生成，为带BOM的UTF-16；其余新增JSON为UTF-8。

14:36:18[移交快照](<../artifacts/tieba-year/repair-api28-20261106/health-handover.json>)显示运行正常、无平台门禁，相比修复前 **+16 ACK、+19 API、+24条真实年度记录、+10条字面命中**。正式任务累计32,943条记录、13,080条字面命中；这些是候选字面证据而非语义使用判定，年度和完整楼中楼仍未完成。检查点/数据库/监督心跳分开取样，少量ACK时差及一份正在导入的saved回执不是停止证据。

[逐值保全审计](<../artifacts/tieba-year/repair-api28-20261106/audit-after-resume-verified.json>)通过：原104,006条记录、125,664条命中、23条分析均无缺失或修改，9,356份旧回执条目及实际文件SHA全部保留，原词表/微博冻结文件、来源禁取、运行历史和旧响应前缀不变；新增24条记录均由自己的发表证据核验在年度窗口内。首轮审计助手把campaign相对路径误从项目根目录解析而误报文件检查失败；改用生产`resolve_receipt`后重核全部通过，原失败报告保留，未据此修改或删除任何回执。

每30分钟监测继续沿用提醒`schedule-c7f1f41b-4e0f-4b85-a286-1eed91c37616`，已更新为本次新进程树及最新快照入口；下一轮预计14:49上海时间。此处完成的是误判修复和恢复移交，不是年度全量完成，也没有增加开机自启或系统服务。

### 11月6日06:47：空预览页停机修复与恢复

03:51停止不是平台验证：查询“吃瓜”的线程`11165104370`第2页只有分页/线程结构、无可用主帖或楼层内容，预览回执成功校验因缺少正文证据抛出`ValueError`。修复仅将此情况前移到解析阶段，按已授权的普通失败页保存[独立失败证明](<../data/tieba_year/campaign-20251026-20261025/failures/be50aac1ac63acac-0000006658.json>)后留缺口；不放宽成功校验，不创建该页回执/ACK，也不将其标为完成。

[当前生产代码回归](<../artifacts/tieba-year/recovery-20261106/regression-20261105T224341Z.json>) **1,332项通过**；历史staging测试的模块加载已明确转向生产脚本，保留v1兼容夹具。监督器元数据写入补上与采集器相同的Windows限定替换重试（5次、总等待1.5秒），真实临时文件的无DELETE共享读句柄测试通过；不是自动重试网络或放宽停机条件。

恢复前[保留审计](<../artifacts/tieba-year/recovery-20261106/audit-before-resume.json>)通过：91,612条原记录、120,806条原命中、23条分析均未变化，schema/词表/微博冻结文件保留。先运行6次请求的短验证，从原任务取得新的失败证明，随后4页产生真实事务ACK；该短批没有新增数据库记录，不能把ACK增加说成新增语料。它正常停于`batch_request_budget`后才交给唯一监督器，不手改检查点、不使用`--resume-after-manual`。06:47监督器与子运行的真实PID/启动令牌已核对；Windows的venv启动器是同一进程树中的转发进程，不是第二份采集器。

可用[精简只读快照工具](<../artifacts/tieba-year/recovery-20261106/health_snapshot.py>)记录每次ACK、请求、库内数量及冻结计划核验。该工具不证明OS进程存活；监测仍必须另外核对真实PID、命令行、创建时间及run/token绑定。正常心跳也不代表有真实采集进展，不能据此自动重拉监督器或突破无进展次数上限。

06:48[恢复后逐值保留审计](<../artifacts/tieba-year/recovery-20261106/audit-after-resume.json>)通过，全部旧回执条目/文件SHA、运行历史、来源禁取与人工暂缓决定保留；当时已新增24条记录、3条字面命中。06:50[移交快照](<../artifacts/tieba-year/recovery-20261106/health-handover.json>)继续前进：恢复以来新增**95条真实记录、20条字面命中**，正式年度任务累计20,620条记录、8,232条字面命中，导入ACK由6,644增至6,673；内嵌预览补采1,207页done、201页pending、8页error。[进程证据](<../artifacts/tieba-year/recovery-20261106/processes-handover.json>)确认唯一监督实例及其子采集器。年度全量和完整楼中楼仍未完成。

本会话已设置每30分钟检查（首轮预计上海时间07:19），对比真实进程、ACK、检查点与库增量；正常仅简报，门禁或异常据实报告，不外层循环重启。后台任务ID为`pwsh-5cbeb3136834418f`，提醒ID为`schedule-c7f1f41b-4e0f-4b85-a286-1eed91c37616`；这些是本次会话的运行标识，不是永久服务。

### 11月6日：自主运行入口与历史保留审计

[01:20只读审计](<../artifacts/tieba-year/autonomous-progress-20261105T172009Z-66694e8d.json>)通过：正式任务累计新增 **14,545条年度真实记录、6,446条字面命中**，含原30条试采共14,575条贴吧记录；原记录、命中、23条分析、schema、150条原定义和微博冻结文件均保留。恢复后相比上线前新增167条记录、22条命中，确认不是只有请求计数增长。该快照不是当前实时总量；字面命中不是语义确认，年度任务仍未完成。

自主入口改为[监督器](<../scripts/supervise_tieba_campaign.py>)，仍只启动同一个串行采集器、同一个浏览器档案和原143查询计划，最小请求间隔3秒，不设人为请求总预算。不要同时再开第二份采集器。

- 已授权的普通失败页记录可核验缺口后跳过：仅限真实详情/预览响应中已限定的业务错误或明确解析失败。验证码、登录、HTTP401/403/429、明确限流/权限、TBS/会话/全局错误仍停止，监督器不添加`--resume-after-manual`。
- 连续3个不同来源的新未知失败、期间没有真实导入ACK时，持久停机；重启不能清除计数。显式删除既不增加也不清空计数，只有真实ACK才清空。
- 已保存回执若出现限定的身份/发表日冲突，必须由原导入器纯准备阶段真实复现后隔离，保留原回执和证明，不入库、不造ACK、不推进页码。此次线程`10362424737`第2页的主帖日期与已入库第1页冲突，已[零数据库连接隔离](<../artifacts/tieba-year/quarantine-handover-20261105T171435Z-d5d38513/applied.json>)；没有猜日期或覆盖旧记录。此前两个明确禁取来源也保持不变。
- 误关浏览器的`TargetClosedError`仅在证明是本监督器启动并已结束的子运行、且没有平台门禁时自动恢复。要求新run、启动令牌和真实PID全部匹配；无ACK进展时有界退避，不无限重启。自动恢复有单元测试证据，此处不声称已观察到真实误关后的自主重启。
- 实网检查发现Windows venv启动器PID与实际解释器不同，已改为直接启动基础解释器并保持原venv环境，真实无网络探针验证PID相等且依赖路径不变。另复现了本地读句柄导致原子替换失败：仅对Windows指定替换错误最多尝试5次、总等待1.5秒，不重抓或重导入；不能据此断定此前实际占用者。[修复交接](<../artifacts/tieba-year/windows-runtime-fix-20261105T173833Z-32bd4f76/applied.json>)保留旧错误运行和全部5,217份导入ACK，网络/数据库连接均为0。
- [完整候选回归](<../artifacts/tieba-year/unattended-staging/regression-20261105T173727Z-1a7711f2.json>) **1,310项通过**，包含既有与复用回归；测试前后候选和生产代码SHA未变。

电脑、网络和DSH后台任务须保持可用；没有设置开机自启、休眠唤醒或系统服务。关闭专用浏览器可触发有界恢复，不等于保证关闭DSH或电脑休眠后自动续跑。

### 11月5日历史检查点（保留原口径）

White 要求的是 **2025-10-26—2026-10-25、原150条梗定义的完整采集任务**。此前30条小批次只能证明接通，不能作为这项任务的完成结果。

**最新状态（2026-11-05 22:23上海时间审计）：** [v2实际执行与数据保留审计](<../artifacts/tieba-year/campaign-v2-execution-audit-20261105T142330Z-fde5d89b.json>)通过。正式任务累计新增**11,512条年度真实记录、5,574条字面命中**，加试采共11,542条真实贴吧记录，136/150个原始定义已有年内字面候选；其余14个仍有大量未读详情，不能解释为全年没有出现。原71,087条记录、112,594条命中和23条分析逐值保留，schema、词表、微博冻结状态及其他保护文件未变。

1,416页旧页补采中，**143页已取得新真实回执并完成实际入库ACK，1,273页仍待补采**。审计重建每次ACK当时的同帖导入集合，2,355个去重准备记录ID在稍后的只读SQLite快照中全部存在，包含1,317个内嵌预览记录ID；对应143次事务报告合计新增1,376条记录、303条命中（不只包括子回复，也可能包括一级楼层及相关上下文）。发现1次既存正文差异，旧内容未覆盖。全库共有3,368条`embedded_preview`记录；完整楼中楼和年度全量仍未完成。

**22:06在第4,548次API尝试时出现新的停止：** [另一帖子](<https://tieba.baidu.com/p/10471278277>)，查询“阿玛特拉斯”/原ID`m113`，第1页，任务`be50aac1ac63acac-0000004542`。接口HTTP200、业务错误码`1989002`、固定错误词类标签为空，现有证据不能判定删除、验证码、登录或具体原因。本人确认网页正常并[授权仅重试一次](<../artifacts/tieba-year/one-retry-20261105T144522Z-8cdfe926/decision.json>)后，22:45会话同步成功，但原帖仍报同码（[两次请求摘要](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L4549-L4550>)）；程序再次停止，没有回执或入库ACK，整个纯计划与重试前相等。

**22:51按本人新的明确决定仅暂缓此帖、继续其他帖子。** [执行记录](<../artifacts/tieba-year/source-deferral-20261105T145125Z-701e2709/applied.json>)与[决定及变更前备份引用](<../artifacts/tieba-year/source-deferral-20261105T145125Z-701e2709/decision.json>)保存前后SHA和原停止证据；[再次保留审计](<../artifacts/tieba-year/source-deferral-20261105T145125Z-701e2709/annual-preservation-audit.json>)通过，仍为新增11,512条记录、5,574条命中，4,540份旧导入回执未变。该帖仅登记`manual_deferred_inconsistent_detail_api`/`error`、`visible_end=false`、`automatic_retry_allowed=false`，不是删除或采完。此前线程`11157899702`的禁取决定原样保留。已用正常门禁恢复其他来源，未对新进程传`--resume-after-manual`；已实际取得“高雅人士”“颗秒”等后续详情任务的回执导入ACK。其他来源的新拒绝仍会停机，不能扩大这次两帖暂缓决定。

22:23暂停期间的审计过程不联网、不入库、不控制采集，只使用只读源连接与RAM快照；检查点先于附加数据库快照取得，且全程SHA未变。仍不把不同数据库观察描述为跨文件原子快照。在线采集恢复后，检查点会继续变化；下文较早时间点均为历史记录。

**22:58固定回执快照的数据质量补充：** [独立原生观察诊断](<../artifacts/tieba-year/offline-ack-native-20261105T225805-5151bbeb46/diagnostic-summary.json>)严格验证2,637份详情/预览ACK，覆盖47,417次原生观察、45,647个唯一身份。存在1次未知发表时间观察（空标题/正文，先被`empty_text`排除），以及5个帖子在同一上海日内的秒级发表时间分歧；跨上海日期/年度归类分歧为0。[未知证据](<../artifacts/tieba-year/offline-ack-native-20261105T225805-5151bbeb46/unknown-publication-gaps.json>)及[分歧清单](<../artifacts/tieba-year/offline-ack-native-20261105T225805-5151bbeb46/publication-contradictions.json>)均保留，不插补时间、不覆盖旧记录。此前“新增发表证据未知/不一致为0”只指已入库字段的内部校验，**不是所有原始回执日期均完整、精确时间一致**。诊断中15,364次观察通过预匹配筛选，也不等于新增记录或字面命中。

同一22:58快照的[搜索边界逐页核验](<../artifacts/tieba-year/search-ending-evidence-20261105T151539Z-e1b5081c.json>)通过全部1,948份搜索ACK及SHA/导航/分页绑定：136个查询有可见分页结束证据，另7个仍为`limited`。其中“玉玉症”“科技与狠活”“凤凰男”“换我我也宫斗”第15页重复第14页；“伞兵”“郭楠”“奥力给”为空解析限制。这不是7个查询全年无记录，也没有把它们改成完成或自动重试；已发现帖子的详情仍继续轮转。

正式入口为[完整计划采集器](<../scripts/run_tieba_campaign.py>)、[纯状态模块](<../scripts/tieba_campaign_state.py>)及[独立协议适配器](<../scripts/tieba_public_api.py>)。原词表SHA固定为`272abd447e3fc76042a8252ec088214ce058047e605b801802b6f7b3c4ccd935`，全部143个去重检索词映射到150个原始ID；没有用几个热门词代替完整计划。

- 每轮给每个词一个任务，搜索与详情轮转；共享线程只读一套详情，同时保存各词的发现关系。不会先翻完一个大词再开始后面的词。
- 每页先保存真实回执，再导入，再推进游标。主帖与评论依据自身日期筛选；后页导入带上同帖此前实际读取的回执以保留上下文。已存在记录不覆盖。
- 原子回执自身保存分页判据，进度或sidecar尚未落盘时崩溃也能恢复；数据库已提交而游标未保存时幂等回放，不重新计入重复记录。
- 搜索必须有明确`has_more=false`才可判可见范围结束；零结果还须确认原始线程卡为零且无未知卡片样式。空白详情、未知分页、重复页或截断不会标完成。详情依据已验证的`page.total_page`遍历。
- 每次进程的请求预算仅是可恢复的分批边界，不是任务完成条件。`--max-api-requests 0`不设人为请求总额，仍执行串行间隔、状态检查与平台拒绝停止。
- 原SDK的[许可证](<../external/MediaCrawler/LICENSE#L45-L48>)明确禁止大规模爬虫，**不能把其试采脚本无限放大**。正式入口不导入、继承或调用MediaCrawler；独立实现正常公开接口的参数、协议签名及白名单投影。仅复用White已验证的专用Chrome会话，不转移账号、不更换出口、不绕过验证。平台条款和拒绝仍须遵守。
- 正文列表只读取确认的`type=0`文本；图片、音频、未知片段及未经验证的链接片段不冒充文字，相邻文字不会跨媒体拼接成假梗。生产现有主帖、一级楼层及有限内嵌楼中楼预览；完整楼中楼分页、OCR和音视频转写未接入。

状态见[可恢复进度](<../data/tieba_year/campaign-20251026-20261025/state.json>)与[逐梗覆盖汇总](<../data/tieba_year/campaign-20251026-20261025/summary.json>)。这些本机文件持续更新，不进入Git；汇总明确区分检索推进、实际入库量、逐梗字面候选和真实发表日期。

```powershell
# 进入自主监督，或在本人明确继续后恢复合作暂停；后台已有实例时不要重复运行。
.\.venv\Scripts\python.exe -B scripts/supervise_tieba_campaign.py --resume-operator-pause

# 只读检查监督器和真实采集进度，不抢写入锁。
.\.venv\Scripts\python.exe -B scripts/supervise_tieba_campaign.py --status
.\.venv\Scripts\python.exe -B scripts/run_tieba_campaign.py --status

# 合作暂停整个监督入口，避免只停子进程后被误认为需要恢复。
.\.venv\Scripts\python.exe -B scripts/supervise_tieba_campaign.py --pause

# 独立只读审计：分页备份到内存，关闭源连接后比对，不长时间锁住生产库。
.\.venv\Scripts\python.exe -B scripts/audit_tieba_campaign.py
```

若发生新的验证码、登录要求、HTTP401/403/429或其他平台拒绝，停止并保留进度；不能自动给重启命令加`--resume-after-manual`。只有本人完成对应的新检查（如有验证/登录要求须本人完成）并明确继续后才能显式使用该参数。旧验证不授权覆盖新停止。

此前错误码`4`并未证实是验证码，且已按本人决定暂缓该单帖，不再自动请求。以下[专用人工窗口入口](<../scripts/open_tieba_verification.py>)仅在以后确实需要本人检查时使用，不是每次启动的固定步骤：

```powershell
.\.venv\Scripts\python.exe -B scripts/open_tieba_verification.py
```

此前人工检查对象为[接口异常帖子](<https://tieba.baidu.com/p/11157899702>)。本人已反馈网页正常，并另行选择保留该帖缺口、继续其他帖子。若以后发生新的检查需要，只反馈实际提示，不提供Cookie、令牌或账号资料；关闭窗口本身不证明验证成功，也不能自动解除这个帖子的暂缓决定。

当前检索接口**没有已验证的年度起止筛选参数**，必须继续搜索分页，再从真实详情中筛出年度记录；搜索卡片日期不能替代发表时间。即使所有检索词的可见分页结束，也不证明贴吧全站年度无遗漏，`window_complete`保持`false`。不得把检索过150条、接口停止出结果或年度某几天有样本称作全年全量完成。

正式采集前另建了[数据库恢复点](<../artifacts/tieba-year/before-campaign-20261104.sqlite3>)与[基线计数](<../artifacts/tieba-year/before-campaign-20261104.json>)，包含原微博和此前30条贴吧记录。未恢复微博采集，未修改原150条词表，未重启Web服务或提交Git。

正式入口、状态、适配器、只读审计、预览补采登记及既有导入/试采/映射的八套联合离线测试已实际执行：**638 passed in 17.26s**。包含未知错误码4停机后不可普通重启、预览入库不改变一级页证据、NULL梗ID命中必须审计失败，以及错线程/请求类型/页码的孤立回执和侧车任务/事件类型/判据错配必须在联网、导入前停止等回归。测试只用隔离数据库和模拟浏览器，不把合成数据写入生产。

2026-11-05 15:28上海时间的[回执恢复只读复核](<../artifacts/tieba-year/receipt-recovery-audit-20261105T072843Z.json>)另行验证全部2,846份已有回执（1,430份搜索、1,416份详情）及对应2,846份侧车：SHA、原任务身份、事件类型和原分页判据均通过最终恢复校验，未发现错配。当时失败任务尚无回执可回放；平台停止标记、主检查点及旧回执未改，检查过程网络请求和数据库连接均为0。新校验也不会把坏回执后的状态错误地留在运行中。

2026-11-05 20:21上海时间的[独立审计快照](<../artifacts/tieba-year/campaign-audit-20261105T122124293761Z-394028d9.json>)通过：正式任务累计新增**8,920条真实记录、4,975条字面命中**；原71,087条记录、112,594条字面命中、23条分析结果逐值保留，schema及4个保护文件SHA不变。含历史试采在内共8,950条贴吧记录，135/150个定义出现存储字面候选，覆盖299个年度内日期。新增自身发表证据未知/不一致及窗外计数均为0，`new_annual_import_valid=true`；这不等于语义确认或年度完成。审计逐原ID列出查询/详情进度及日期覆盖，并明确DB与进度不是跨文件原子快照。该时点主进程标记`running`，累计4,065次API尝试；人工暂缓记录仍为单项`list[dict]`，指定源未新增回执或预约。

**17:24已按本人明确决定继续其他任务，年度采集尚未完成。** [单帖暂缓记录](<../artifacts/tieba-year/source-deferral-20261105T092356Z.json>)绑定变更前后检查点SHA，并保留[变更前原检查点](<../artifacts/tieba-year/state-before-source-deferral-20261105T092356Z.json>)。仅线程`11157899702`以`manual_deferred_inconsistent_detail_api`登记为`error`、`visible_end=false`；这表示待复核缺口，不是已删除或已读完成，不再自动请求该帖。没有增加伪回执、变动旧回执或改动其他流的进度。新进程沿用[已测试代码快照](<../artifacts/tieba-year/code-before-resume-20261105T074208Z-0894030e/manifest.json>)，已实际处理后续详情并进入搜索第11页；其他新的拒绝仍按原规则停止。

此前02:38的[第2,849次响应](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L2849>)、以及本人反馈网页正常后15:42的[第2,850–2,851次响应](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L2850-L2851>)均已保留。后一次会话同步成功，但该帖详情再次HTTP200/错误码4，未新增入库。错误只保留固定词类标签，本次为`deleted`（含“删除”），不保存原文、账号或令牌；不能据此确认帖子删除或将所有4统一当作删帖。网页正常与接口提示的不一致仍未解释，暂缓依据是本人随后明确选择“保留此帖缺口，继续其他帖子”，不是自动忽略错误。人工窗口程序记录为超时，不冒充程序验证成功。

**有限楼中楼预览已获得实网入库验证，但不是完整楼中楼采集。** 20:21独立只读查询已见**1,446条**`body_source=embedded_preview`记录，范围标签全部为`reply_collection_scope=preview_only`；该计数与主审计是分别读取的快照，未声称跨快照原子。实测PC20容器及初始证据见[脱敏观察](<../data/tieba_year/campaign-20251026-20261025/responses.jsonl#L1004-L1005>)。解析只投影`post_list[].sub_post_list.sub_post_list[]`中子项自身文字、时间及原生父子ID，不借父楼时间和正文，也不改变一级页指纹或分页结束判据。新详情回执明确`embedded_previews_checked=true`、`nested_replies_complete=false`。未保存过子回复正文的旧页仍须取得新真实回执，不能从ID/时间诊断捏造正文。

[离线补采登记器](<../scripts/plan_tieba_preview_backfill.py>)已核验冻结计划、导入确认、旧详情回执SHA和线程/页码身份，生成[历史待补采清单](<../artifacts/tieba-year/preview-backfill-plan-20261104T221937Z.json>)：**当时1,416份已确认旧详情回执均缺预览标记，登记1,416页待补采**；另列当时1个未确认详情任务。登记过程网络请求0、入库0，未修改主检查点或旧回执。清单绑定当时的检查点及回执哈希，不是执行授权，也不能直接复用该历史清单执行；新的持锁登记与调度接入见下。主采集的新页推进不代表这些旧页已补采。

隔离v2的[执行器](<../artifacts/tieba-year/backfill-v2-staging/run_tieba_campaign.py>)、[状态机](<../artifacts/tieba-year/backfill-v2-staging/tieba_campaign_state.py>)及[规划器](<../artifacts/tieba-year/backfill-v2-staging/plan_tieba_preview_backfill.py>)已完成联合回归：**953 passed in 86.52s**（638项生产回归及315项隔离回归）。覆盖已落盘回执在来源禁取后的零API重取恢复、严格实际页号、混合未知页绑定保留缺口、历史ACK绑定子集，以及真实新尾页的ACK与重开同次落盘；中途断电后的实际SQLite提交可幂等回放。六份隔离代码和测试指纹见[20:21审计附件](<../artifacts/tieba-year/campaign-audit-20261105T122124293761Z-394028d9.json#L10216-L10225>)。20:21时它们仍是隔离副本。随后主进程在累计4,190次API尝试后合作退出；[维护备份与部署清单](<../artifacts/tieba-year/deploy-preview-v2-20261105T124752Z-7a32722a/deployed.json>)保存原检查点、六份旧源码及完整SQLite恢复点，只把三份已测试代码按字节部署。20:57已持锁重新校验真实旧回执并[显式登记](<../data/tieba_year/campaign-20251026-20261025/registrations/20261105T125707-4ec1feef.journal.json>)1,416页，检查点升级v2；登记网络请求和数据库连接均为0。[升级保留审计](<../artifacts/tieba-year/deploy-preview-v2-20261105T124752Z-7a32722a/registration-preservation-audit.json>)确认4,184份旧ACK、旧主进度、运行记录和人工暂缓原值保留，相对维护前备份数据库新增/改写均为0。随后以正常命令恢复搜索、详情和预览轮转，没有追加`--resume-after-manual`。登记不是已执行；历史页只有获得新真实回执、实际入库并确认后才计入补采完成。

公开[子回复协议](<https://raw.githubusercontent.com/lumina37/aiotieba/develop/src/aiotieba/api/_protobuf/SubPostList.proto>)及[字段说明](<https://raw.githubusercontent.com/lumina37/aiotieba/develop/src/aiotieba/api/get_comments/_classdef.py>)提供了研究线索，但[移动端请求实现](<https://raw.githubusercontent.com/lumina37/aiotieba/develop/src/aiotieba/api/get_comments/_api.py>)不是PC20兼容证据。没有新增路由、冒充Android或保存账号字段；首楼独立预览、完整楼中楼分页、OCR及音视频转写仍未接入。

## 早期小批次事实（历史，不是完整任务的交付）

White 已授权从微博转向贴吧，微博的现有 68,964 条年度正文保持冻结，不继续翻微博分页。

本次已经完成**真实小批次采集与入库**，不是年度采全：

- 首次首页 HTTP403 / “百度安全验证”后停止；White 完成本人验证后，同一专用会话的首页和原生搜索均返回 HTTP200。
- 实际搜索“草台班子”“红温”，两批成功读取12个不同线程的14页详情，保存173条主帖/回复观察（含跨页重复和窗外内容）。两批分别在8/10次API请求预算处停止；此前另有2次用于定位SDK解析异常的正常搜索请求。
- 固定年度筛选、身份去重和关联检查后，已追加 **30条真实记录：4条主帖、26条回复**。日期为2026-10-17至2026-10-23，共7天，不能代表365天的贴吧覆盖。
- 其中 **9条为字面候选、21条为关联上下文**。词形构成为“草台班子”3次、“给”6次；“给”含普通动词用法，不等于梗义证据。“红温”搜索虽返回候选，这批实际读取的年度内容没有核到“红温”字面命中，不能用查询标签补计。
- 合并14份真实回执重放，新增记录为0、已有记录30，未覆盖既有内容。尚未对这些新记录做语义标注。

本机证据：[初次403](../data/tieba_year/runs/tieba-20261104T122910-a4d0197a/state.json)、[草台班子批次](../data/tieba_year/runs/tieba-20261104T125901-55e8715c/state.json)、[红温批次](../data/tieba_year/runs/tieba-20261104T130318-1cec6c33/state.json)、[合并导入与重放报告](../artifacts/tieba-year/final-import-20261104.json)。这些状态、语料、数据库备份及浏览器配置均不进入Git。

## 早期试采的技术记录（非正式规模入口）

- 复用本机已安装的 MediaCrawler，绑定本地版本 `8f583999006d5b692272c608440e193ca282e73b`；本次没有修改其源码。
- [采集入口](../scripts/run_tieba_year.py)直接调用其 `BaiduTieBaClient.get_notes_by_keyword`、`_get_pc_page_data` 和原生提取器，**不是运行其 main 全流程，也不是另写一套搜索解析器**。
- MemeScope 的包装层负责串行请求、边界检查、年度证据回执及后续导入。请求入口限定为当前 SDK 实际使用的三个只读路由。
- 实测搜索响应的秒级Unix时间有字符串形式，SDK却直接传给`time.localtime`，引发`TypeError`。包装层仅将已知时间字段的10/13位十进制字符串转成等值整数，保持时间来源和精度；记录转换数量、原始响应哈希及转换前字段类型，未改SDK源码。
- 异常只保存文件名/函数/行号，不保存异常消息或局部变量。JSON中的验证提示只检查HTTP状态与顶层错误字段，避免把普通帖子里谈及验证码的文字误判为平台挑战。
- 使用新的贴吧专用 Chrome 配置，与微博、B站及日常浏览器隔离；不复制其他平台的登录资料，不导出 Cookies。
- 不注入反检测脚本，不使用代理轮换，不自动破解验证码，不在平台拒绝后偷偷切换请求路线。
- MediaCrawler 的 NON-COMMERCIAL LEARNING LICENSE 1.1 仍适用，仅限合规学习研究。2026-11-04核对的 [robots.txt](https://tieba.baidu.com/robots.txt)没有针对这里三个路由的明示限制；这不替代平台条款，也不保证平台允许当前会话访问。

## 固定年度与数据口径

窗口仍为上海时间 **2025-10-26—2026-10-25**，不随运行日期滚动。检索词来自原有150条资料的查询计划，未改动词表。

当前 SDK 搜索没有已验证的年度起止参数。因此本路线是**关键词发现候选 → 读取详情 → 依据本项实际发表时间筛选**，不是原生按年度检索，也不能宣称穷尽当年所有可见结果。上游虽然接受`note_type`形参，但当前未将它发送给接口；不能据此声称已经验证主帖/评论的完整混合检索范围。

1. 搜索卡片只作导航候选，不把卡片时间、最后回复时间作为主帖发表时间。
2. 主帖采用首楼时间或明确的帖子创建时间；每条评论采用自己的时间。
3. 旧主帖也可能有年度内评论，不因主帖窗外就跳过该帖回复。
4. 未知、含糊或窗外时间不进入年度主记录。日期只有日精度时保留日精度，不伪造零点时刻。
5. 首楼正文缺失时只保留本帖自身标题，标记正文不完整，不用转引原帖的摘要充当本帖正文。
6. 首楼不同时再计作一条独立评论；同一平台、类型、源ID去重。
7. 命中只检查该记录本身的标题/正文，不用搜索词或父帖文字补计。
8. 有真实关联、已实际读取的父帖/父评论可作上下文；没有命中的上下文记录不生成命中。窗外父帖可以作为附属上下文，但不是年度帖子。
9. 当前生产库已有主帖、一级楼层与实际读取并入库的部分内嵌楼中楼预览；后者明确标为`embedded_preview`/`preview_only`。完整楼中楼分页、图片OCR和音视频转写未接入。

## 保存与导入

每次采集使用独立批次目录：`data/tieba_year/runs/<batch>/`。

- 状态文件：查询、实际请求数、预算、响应状态/哈希、候选线程与回执清单。空解析结果不自动视为列表结束。
- 回执：白名单化的正文、帖子/评论ID、关系、实际时间、采集时间和来源路由；不是整页 HTML 或整份账号接口响应。
- 账号昵称、用户ID、头像、Cookie、令牌不作为独立字段保存。正文仍保留实际表达，用于语境判读。
- [离线导入器](../scripts/import_tieba_year.py)默认 dry-run，完全不打开数据库。显式应用时只连接已有 SQLite，事务性追加新的 `real/tieba` 记录与命中。
- 不初始化生产数据库，不更新已有微博或演示记录，不重建其他平台的命中索引。
- 已存在的贴吧ID也默认不覆盖；若发现不同正文，报告差异，不能假称已完成正文更新。
- 每个原始释义ID独立保留；字面命中不是语义标注，也不是人工金标。

在项目根目录运行（回执路径替换为实际取得的文件，可重复传入）：

```powershell
# 首先检查新回执的日期、身份、命中与上下文；默认不打开数据库。
.\.venv\Scripts\python.exe -B scripts/import_tieba_year.py --receipt <实际回执.json>

# 核对后才追加真实数据；没有真实回执时不执行。
.\.venv\Scripts\python.exe -B scripts/import_tieba_year.py --receipt <实际回执.json> --apply --db data/memescope.sqlite3
```

## 早期SDK试采的人工验证恢复（历史，非正式入口）

平台验证不是可由工程代码代过的步骤。[人工窗口入口](../scripts/open_tieba_verification.py)只打开专用窗口，不搜索、不处理验证码、不导出账号信息：

```powershell
.\external\MediaCrawler\.venv\Scripts\python.exe -B scripts/open_tieba_verification.py
```

本人完成网站正常验证/登录后关闭这个专用窗口，再明确继续。**关闭窗口不等于已经验证成功**；恢复采集仍重新检查真实 HTTP 状态与页面标题。

```powershell
.\external\MediaCrawler\.venv\Scripts\python.exe -B scripts/run_tieba_year.py `
  --query 草台班子 --search-pages 1 --thread-pages 1 `
  --max-api-requests 8 --resume-after-manual
```

此命令只是接通验证批次，不是正式年度采全计划。预算由全批查询共享，实际执行了哪些词以状态中的`searches`为准；命令行列出不等于已经搜索。主动API请求至少2秒串行间隔，预算包括SDK内部的sync读取，不是浏览器全部资源请求计数。预算用尽记为暂停；没有穷尽证据始终保留`window_complete=false`。现有阻断文件不删除、不自动解除；再次遇到拒绝或验证即停，不轮换账号/IP。

## 早期试采的离线测试与保护核验（历史）

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_tieba_year_import.py tests/test_tieba_year_collect.py tests/test_import_mapping.py -q
```

这些测试使用临时数据库、合成回执和模拟浏览器；不访问真实平台，不把测试数据入库。当前实际结果为 **220 passed in 8.66s**（采集62、导入70、既有映射88）。采集测试运行本机SDK的真实方法、Pydantic模型和时间辅助函数；只有传输等外部依赖为替身。新克隆未安装可选SDK时，其依赖该SDK的集成夹具会明确跳过，而不是假造SDK通过结果。

已完成入库后只读对照：[保护基线](../artifacts/tieba-year/baseline-20261104.json)、[入库后核验](../artifacts/tieba-year/after-20261104.json)。非贴吧71,057条记录和112,585条命中的逐行SHA256均与接入前一致；原词表、审核/语义研读文件及微博年度状态文件哈希不变。数据库结构及已有分析结果也与入库前备份一致。微博仍为68,964条真实正文和3条真实评论；没有恢复微博采集，也没有启动/重启Web服务或提交、推送Git。
