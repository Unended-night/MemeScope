# 年度等宽字面匹配优化与第2轮验收（2026-11-03）

本轮继续原MemeScope的年度/详情超时问题，不改已确认的90%比例、前端20秒GET期限、采集暂停状态或研究数据。接续[共享快照记录](<READ_COALESCING_20261103.md>)。

## 1. 最小生产改动

[年度匹配器](<../backend/annual.py#L178-L214>)使用不可变 `_LiteralPattern(regex, equal_width)` 明确携带策略。全部非空字面别名同宽时，最长优先等价于按起点顺序排除重叠，使用消耗式 `finditer`；变长组仍编译旧lookahead并完整保留旧最长优先选择及返回顺序。空模式仍None。去重、排序、ASCII边界、escape、IGNORECASE不变；不依赖正则源码字符串猜策略，也没有全局结果缓存。

report与monthly_examples原调用方式无需改动，读取/样本选择/日期/预筛/分母/数据/前端均保持不变。生产文件净增19行，包括导入。

## 2. 验证与未采纳方案

- [新增41项测试](<../tests/test_annual_patterns.py>)内嵌逐字冻结旧pattern/spans oracle，独立于新实现及实验模块。25,660组显式/穷举/固定seed输入比较完整有序span，同时覆盖输入不变、空/重复/生成器、不可变策略、重新读取修改后的别名，以及all/campaign完整报告与月度例帖。旧oracle分支还禁用候选预筛，用全行扫描核对完整结果。
- 年度定向组合实测 **166通过、1条已有弃用警告，8.62秒，exit0**。
- [真实逐行开销实验](<../artifacts/read-coalescing-20261103/local-work-133644/report.json>)每个变体重新读取SQLite与状态，两范围共8次完整报告的SHA256均与旧版一致；另检查365日月份投影及15,270组预筛/精确匹配。
- **未采纳日期格式化替换和移除重复预筛。** 单次对照没有稳定收益：all基线/日期/预筛/两者为5.790/5.756/5.847/5.236秒，campaign反向顺序两者/预筛/日期/基线为5.315/5.185/4.797/4.903秒；CPU时间同样不支持简单的统一加速结论。不能挑选all中最有利的一组，把两处改动同时塞入生产。
- [部署前冻结核验](<../artifacts/layout-performance-20261102/round2-before-integrity.json>)通过，审计起点22，7个前端文件逐字节一致，数据库/词表/研读/年度状态/三份ZIP未改，paused/无在途/7711、150资料/68,964帖/3评论、LLM未配置。

## 3. 实验可复现性与私有接口边界

[当前等宽实验脚本](<../artifacts/read-coalescing-20261103/equal_width_experiment.py>)已把旧pattern/spans冻结为文本oracle，不再把正在演进的生产函数引用当成旧算法；进程结束仍检查恢复导入时的生产函数。此前保存的实验JSON不改，时间数据也不追改。

历史一次性[m126离线脚本](<../artifacts/m126-missing-dates-offline-20261026-0736-0dd69b80.py#L54-L56>)和[候选原型](<../artifacts/backend-read-20261102/candidate-prototype.py#L81-L105>)直接假设私有 `_pattern` 返回裸re.Pattern，[旧CPU实验](<../artifacts/backend-read-20261102/cpu-experiment.py>)又调用该原型；它们属于旧实现的实验快照，不能直接在新私有接口上照旧重跑。没有为了旧实验加入生产兼容层，也没有改写旧证据。当前独立旧oracle实验及正式测试是本轮的复现入口。

[混合负载探针](<../artifacts/read-coalescing-20261103/live_probe.py>)修正分组状态的计算顺序：保存原HTTP耗时后，再完成完整投影比较，最后计算分组是否全成功；20秒期限、并发组成、重试次数0均不变，不将仅HTTP成功误标为整个分组成功。

## 4. 完整回归与原站部署

- [完整后端日志UTF-8阅读副本](<../artifacts/read-coalescing-20261103/round2-backend-full.utf8.log>)：**1675通过、1跳过、43subtests通过、1条已有弃用警告，128.32秒，exit0**。[JUnit](<../artifacts/read-coalescing-20261103/round2-backend-full.xml>)计数1719包含43个subtests；不能把它写成1719个主测试。跳过仍为Windows主机无符号链接权限，未跳过资源限额测试。原始日志为带BOM的UTF-16，另存UTF-8副本，未覆盖原始记录。
- 冻结旧实验的25,660组对比和5组正则DEBUG检查重新通过，独立oracle不再跟随新私有接口变化。
- 核对原8765监听PID37524及其uvicorn命令后停止原进程，同址启动新进程 **22056**。日志确认启动完成。没有新增替代地址、没有修改前端或DSH GUI。

## 5. 原站实际结果

### 整站：27/27通过

[最新完整浏览器验收](<../artifacts/semantic-review-20261029/browser-acceptance/20261103T054459.116137Z/report.json>)为 **27通过、0失败，exit0**。此前详情、年度等待及网络诊断失败此次均通过；包含真实页面/API检查及单独上下文的明确故障注入，不将后者当成真实业务响应。

### 同组成混合负载：第1组通过、第2组未通过

[20秒混合负载报告](<../artifacts/read-coalescing-20261103/after-134358/report.json>)：

| 读取 | 串行秒 | 混合1秒 | 混合2秒 |
|---|---:|---:|---:|
| 合并词典/overview | 2.5521 | 2.4017 | 7.4228 |
| annual-all | 5.5171 | 10.1073 | 12.9854 |
| annual-campaign | 10.1320 | 14.8521 | **20.0268超时** |
| m074详情 | 6.6381 | 4.8995 | 15.3753 |

第一组四项完整成功，分组耗时14.8557秒；第二组仍有campaign年度超时。五类串行完整投影与旧版SHA256完全一致，成功的并发响应也与串行投影一致。本轮有进展，但不能挑选第一组或整站全通过结果，宣称已经解决并发稳定性。

### 冻结数据与审计

[部署后完整性核验](<../artifacts/layout-performance-20261102/round2-after-integrity.json>)通过：records/hits完整逻辑摘要、词表/研读/年度状态/三份ZIP均与前基线一致，7份前端文件与原8765逐字节一致。资料150、真实年度帖68,964、评论3、采集paused/无在途/7711、LLM未配置，90%比例不变。本轮审计 **22→23（+1）**，对应一次整站本地rules提交；报告delta=10仍相对更早13条基线，不是本轮增量。

后端单请求仍消耗约5 CPU秒；本轮未增加进程池、uvicorn worker或跨请求缓存。**按用户范围纠正，后端性能支线现已暂停；主要加载流程可用不等于并发稳定性已经闭环。**

## 6. 历史只读审查与实验状态（未投产，已暂停）

- [当前匹配/聚合循环](<../backend/annual.py#L396-L419>)仅复用编译结果，仍对相同有效alias key的不同定义重复扫描和计数。[请求内统计复用实验](<../artifacts/read-coalescing-20261103/alias-statistics-experiment-140448-134917/report.json>)已完成：16个合成比较、8次真实计时与4次独立计数的完整结果及顺序均一致，嵌套例帖不共享，源码/DB/WAL/词表/状态指纹不变。all/campaign分别减少9,265/6,002次span调用，但AB/BA收益翻转：all中位5.285242→5.484576秒，campaign4.960336→4.950044秒；**不据此投产**，也不将调用次数下降当成延迟达标。详见[计时摘要](<../artifacts/read-coalescing-20261103/alias-statistics-experiment-140448-134917/summary.md>)。
- 有界spawn原型仅在本地artifacts中完成临时数据的隔离、编码、取消与正常退出测试；**没有进入实库benchmark、没有部署，现已暂停**。首次Git归档不包含此实验目录，也未将未运行的连接生命周期测试草稿加入正式tests。
- 同步年度端点在线程池执行，不能脱离同一解释器GIL。若小范围复用仍不足，可评估单主Web加专属有界spawn进程池；这仅是候选。需要显式临时/生产路径、任务总量边界、子进程内JSON编码、取消不提前释放占位、正常shutdown join及冷/热负载验证，不能把max_workers当成排队上限或把客户端取消当作终止计算。
- 不直接使用uvicorn多worker：[采集器](<../backend/crawler.py#L87-L110>)依赖进程内ACTIVE，另一个Web worker可能错误标记任务为中断。纯年度worker也不能导入main、执行数据库初始化或采集器生命周期。
- 不把年度 `_rows` 直接改成仅6键metadata投影：[导出](<../scripts/export_weibo_year.py#L58-L65>)还用sample_source；SQLite scalar JSON提取也会将布尔值与整数0/1混淆。若后续实验，需独立验证完整原行合同、类型/错误JSON/重复键等边界，不与进程池同时修改。
