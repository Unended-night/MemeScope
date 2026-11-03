# 请求内共享词典快照与剩余年度超时

日期：2026-11-03，Asia/Shanghai。原应用仍为 http://127.0.0.1:8765；保留[已确认的90%比例](<LAYOUT_SCALE_90_20261103.md>)，没有恢复采集或调用外部LLM。

## 1. 已部署的最小改动

- [后端投影](<../backend/store.py#L444-L484>)增加 `catalog_with_overview`：每个请求只加载一次词表、物化一次 statistics-only records/hits，再分别计算词典与全模式总览。原有SQLite读事务、WAL一致性和物化锁范围不变；聚合在锁外执行，没有跨请求缓存。
- [API](<../backend/main.py#L82-L102>)增加可选 `include_overview=true`。不传或传false时保留原四字段响应；原 `/api/overview` 仍可独立读取。搜索、分类、排序只影响列表，不改变全模式总览。
- [前端协调hook](<../frontend/src/useCatalogReads.ts#L24-L33>)只发一个合并请求，两个消费者使用同一个快照及加载/错误状态。保留年度首读结算门控、模式/修订隔离、连续相同年度响应仍触发新读、取消及同路径待刷新合并。GET仍20秒、分析仍90秒，未增加自动重试或跳过冻结期刷新。
- 核实原监听PID42952后，仅重载所属8765服务；从项目虚拟环境启动的更新服务PID37524。先加载兼容后端，再构建前端。未启动替代端口/Vite或修改DSH GUI。

## 2. 自动化回归

- [新增后端45项测试](<../tests/test_catalog_snapshot.py>)：150条合成目录、独立旧投影的完整JSON字节比较、别名/重复词条/空模式、过滤排序、单次读取和同对象、锁外聚合、WAL并发写后下一请求可见、模式隔离及参数校验。与既有snapshot/materialization/detail测试合计84通过。
- 首次新测试41通过、4失败，均是测试探针在错误线程关闭SQLite连接；改为在创建连接的请求线程退出上下文时关闭后，84项全部通过。
- [完整项目Python套件](<../artifacts/read-coalescing-20261103/backend-project-full.log>)：**1634通过、1跳过、43subtests通过，128.55秒**；[JUnit](<../artifacts/read-coalescing-20261103/backend-project-full.xml>)保留。跳过为宿主符号链接权限；现有Starlette/httpx弃用警告保留。包含历史Windows资源测试，不提高上限或夹紧原生峰值。
- [完整前端](<../artifacts/read-coalescing-20261103/frontend-full.log>)：**202通过、0失败**。新增合并请求、共享状态、取消/竞态和轮询新鲜度覆盖；[构建](<../artifacts/read-coalescing-20261103/frontend-build.log>)成功，原3D大分包警告保留。
- 执行失误记录：[第一次不限定目录的pytest](<../artifacts/read-coalescing-20261103/backend-full.log>)误收集外部MediaCrawler自己的数据库/代理集成测试，因未装其依赖而在collection阶段中止。随后按[README](<../README.md#L129-L133>)规定的 `python -m pytest tests -q` 运行全部项目测试；未安装外部服务依赖，未将该失败冒充业务回归通过。

## 3. 同址真实读取：内容相同，但负载验收仍未过

[有界GET探针](<../artifacts/read-coalescing-20261103/live_probe.py>)不重试、不缓存，socket期限20秒；串行采集完整响应摘要，再执行两轮明确混合并发：旧版catalog+overview+all年度+campaign年度+m074详情，共5请求；新版将前两项合为1请求，共4请求。

| 观测 | [旧版](<../artifacts/read-coalescing-20261103/before-125402/report.json>) | [新版](<../artifacts/read-coalescing-20261103/after-130223/report.json>) |
| --- | --- | --- |
| 串行词典与总览 | 7.3155+2.7548秒（两请求） | 3.0391秒（一请求） |
| 串行all/campaign年度 | 9.1830/15.5139秒 | 12.9116/10.3568秒 |
| 混合并发第1轮 | 两个年度均超时 | all 16.1416秒；campaign超时 |
| 混合并发第2轮 | 两个年度均超时 | all 17.0948秒；campaign超时 |
| m074详情混合并发第2轮 | 18.2957秒 | 19.5058秒 |

两轮新版均未全部成功。串行catalog、overview、all年度、campaign年度及m074详情的完整摘要与旧版一致；年度仅排除顶层 `generated_at`。成功的并发响应也与串行投影一致。**不能据此宣称消除了超时或普遍提速。** 这是活跃本地服务上的有限观测，不是p95/长期负载测试；服务还存在探针之外的读取，旧基线初段也与代理的少量定向测试有时间重叠。确定性的改进证据是每请求物化次数2→1和完整投影不变，而非墙钟时间的因果归因。

## 4. 浏览器与90%坐标

- [新版三页真实UI](<../artifacts/scale-90-20261103/ui-130519/report.json>) **23通过、0失败**，GET-only；[五尺寸与原生指针](<../artifacts/scale-90-20261103/after-130609/report.json>)通过，真实3D鼠标和2D原生绘制圆心点击均选中m119（APT）。未把按钮存在当作渲染证明。
- 已直接查看[词典桌面](<../artifacts/scale-90-20261103/ui-130519/09-catalog-desktop.png>)和[真实3D点击](<../artifacts/scale-90-20261103/after-130609/graph-3d-pointer.png>)。样式产物摘要与90%版本相同，没有借读取优化调整视觉比例。
- [首次新版整站](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T050339.294786Z/report.json>) **24通过、3失败**：年度等待、移动端body宽度和实网诊断。其中m074原资料已通过；年度错误是真实未闭环问题，不能用UI专项覆盖。
- 移动端断言把未缩放的 `body.scrollWidth=356` 与320px视口直接比较；同次根文档宽为320。已将[测量](<../scripts/browser_semantic_review.py>)换为屏幕坐标 `body.scrollWidth × rootZoom × bodyZoom`，保留原值并维持322px边界；根文档/弹窗边界仍直接检查。只改测试单位，不隐藏UI溢出、不改变生产样式或20秒期限。[独立几何夹具](<../artifacts/read-coalescing-20261103/check_zoom_measurement.py>)检验100%/90%/110%及故意600px超宽；这是测试测量的合成夹具，不是伪造真实API成功。

## 5. 当前阶段状态

本次仍不能关闭年度读取性能目标。继续采集当前年度函数的只读分阶段热点，在保证完整报告/事务/新鲜度的前提下选取下一处有证据的修正；不恢复采集、不改模型配置，不延长期限或以一次偶然成功覆盖已记录的混合负载失败。

### 最终阶段复核

- 几何夹具首跑因遗漏doctype进入quirks模式，坐标行为与生产standards模式不同而失败；补上doctype并显式断言 `CSS1Compat` 后，[六种几何用例全部通过](<../artifacts/read-coalescing-20261103/zoom-measurement-131454.json>)。90%正常页面允许原始body宽356、换算后320.4；故意600px超宽在三个比例下均被拒绝。不是放宽真实溢出限制。
- [测量修正后的最新整站](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T051229.552550Z/report.json>)仍为 **24通过、3失败**，但移动端已通过；失败为m074原资料等待、年度等待、实网请求诊断。首轮m074通过不覆盖此次复现，不能声称详情问题已解决。Playwright等待上限30秒不改变应用GET的20秒取消期限。
- [年度只读profile](<../artifacts/read-coalescing-20261103/annual-profile-131210/report.json>)的all/campaign完整响应摘要仍与旧基线相同。插桩总耗时8.7717/9.5436秒，不等同于HTTP时延。all的 `_sample_rows` 累计3.5957秒、候选定位1.7644秒、`_spans` 98,902次累计1.5997秒；campaign分别4.7941秒、约同量级候选扫描、80,329次span匹配。后续优先验证同长度字面别名可否使用等价消耗式匹配，混合长度必须保留原最长优先/重叠排除语义；该实验尚不是生产改动。
- [本轮前基线](<../artifacts/layout-performance-20261102/round1-before-integrity.json>)与[最终冻结/部署核验](<../artifacts/layout-performance-20261102/round1-after-integrity.json>)一致：71,057 records、112,585 hits完整逻辑摘要、词表、研读、年度状态、三个冻结ZIP均未改变；150资料、68,964真实帖、3评论、采集paused、无在途、请求计数7711，模型未配置。7个前端文件与8765逐字节一致，90% CSS摘要保持不变。
- [跨报告核验](<../artifacts/read-coalescing-20261103/stage-integrity-flow.json>)确认实际UI上下文仅发出成功的合并词典请求，没有独立overview请求；本轮审计 **20→22（+2）**，对应两次真实整站rules提交。脚本输出的delta=9相对更早13条历史基线，不是本轮增量；不宣称全程零写入。

共享快照已完成实施、回归、部署和阶段交接；年度/详情并发稳定性仍未达成，后续工作继续，当前目标不能标为完成。服务仍在8765运行；本轮日志还捕获一次Windows连接重置WinError10054，未确认具体来源请求，不能把它写为服务已退出或已经修复。

## 6. 下一步候选的只读验证（尚未部署）

[固定长度别名实验](<../artifacts/read-coalescing-20261103/equal-width-experiment-132019/report.json>)及[方法与结果](<../artifacts/read-coalescing-20261103/equal-width-experiment-132019/summary.md>)确认：只有所有非空字面别名消费相同字符长度时，旧的最长优先/起点排序/排除重叠可等价为消耗式 `finditer`；变长组必须保留旧路径。25,660个显式/穷举/固定种子对抗输入的完整有序span均相等；另有无guard的真实反例，避免把它误推广到所有词条。

独立进程两组完整报告无profiler、无路径计数插桩的对照：all为6.132745→5.794865秒、6.550060→5.988211秒；campaign为6.292563→5.831276秒、6.324425→5.370376秒。全部8次计时报告及4次独立计数报告仅剔顶层generated_at后，完整值、键序及列表序均相同，并与旧基线SHA256一致。固定old→new顺序和仅两组观测仍有缓存热度/调度噪声，不作为HTTP性能保证。

真实目录137/150定义满足条件；all可用于89,424/98,902次span调用，campaign为73,151/80,329次。生产代码、测试、数据库及任务状态未改，进程内临时替换均已恢复。下一阶段可据此做小范围实现、独立旧oracle回归和原8765相同混合负载复验；不直接把实验报告当成已部署优化或20秒问题已解决。
