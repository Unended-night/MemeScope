# 小红书年度文本采集

## 已授权范围

- 原150条定义、139个名称，使用原年度最小别名计划（143个查询）。不纳入远端额外8条。
- 上海时间2025-10-26至2026-10-25，含首尾整日。
- 去重后累计10,000条年内且正文有词形命中的小红书笔记，包含首次试采已入库12条；不保证搜索可返回足量样本。
- 最多5个并行工作器，每个工作器请求起点间隔至少5秒，全局起点间隔至少1秒；这些是本机工程限制，不是平台安全配额。
- 仅图文笔记标题和文字描述；不采评论、回复、图片、视频、OCR或音频。搜索关联、父文本、query都不能替代该笔记自身的词形命中。

## 运行

使用`external/MediaCrawler/.venv/Scripts/python.exe`运行`scripts/run_xhs_campaign.py`。SDK源码不改；复用用户已正常登录的`data/crawler_profiles/xhs-year`专用配置，无头Chrome不连接个人默认profile。

```powershell
.\external\MediaCrawler\.venv\Scripts\python.exe scripts/run_xhs_campaign.py --plan
.\external\MediaCrawler\.venv\Scripts\python.exe scripts/run_xhs_campaign.py --target 10000 --concurrency 5
.\.venv\Scripts\python.exe scripts/run_xhs_campaign.py --status
.\.venv\Scripts\python.exe scripts/run_xhs_campaign.py --pause
```

`--pause`只请求当前run停止；在途响应允许正常结束，收到的合格样本先保存回执并导入。只有`operator_paused`且无未确认请求时，才允许人工明确执行`--resume`。中途页保存未读源ID（不保存安全token），重读时核对原尾部；搜索结果变化而未能重新发现的源ID明确记为缺口，查询标为limited，不冒称已读完。已导入源ID和已排除的源ID/查询对去重。迟到的风控响应优先于人工暂停或数量达标，必须持久化停止门禁。异常退出、风控、登录失效均不自动重启，恢复需独立核查，不擦除停止标记。

## 数据与状态

- `data/xhs_year/campaign-20251026-20261025/state.json`：词表SHA、全部查询进度、当前PID/run、10秒心跳、入库计数与停止原因。
- 同目录`requests.jsonl`和`pages.jsonl`：请求起点、响应状态/SHA、分页完成事件；不保存Cookie、签名、搜索安全token、原始账号字段或响应正文。
- 同目录`receipts/<源ID>.json`：去账号信息的合格原文、原发表毫秒时间、正文SHA和响应SHA；先耐久保存再事务导入，重放不重发API。
- 同目录`PLATFORM_STOP.json`：访问限制或不明异常的持久停止记录。
- 业务数据仍追加至原`records`、`hits`；不创建新业务表、不改写旧记录。年内计数与上限在同一SQLite写事务内复核。

5个工作器各有独立的可变签名头字典，共用有界HTTP连接池；单一事件循环完成串行回执与数据库写入，避免共享签名头竞争和多写入者越过上限。持久化hits逐原定义匹配，共用同一别名的不同定义都保留，不把一个词形对应多个定义的行数称为多次出现。SDK的自动重试和跳过账号限制路径不用于本任务。401/403/429/461/471、限制响应、非JSON、身份不一致或不明网络错误均停止新请求；明确的单篇删除状态只记来源缺口，不重试该篇。

## 研究边界与巡检

关键词搜索后筛发表时间，不等于服务端年度全量检索。使用综合排序，逐查询轮转；每查询最多200页，重复页、空解析或分页限额记缺口，`window_complete=false`始终保留。词形候选不是已确认梗义，也未区分实际使用与词义讲解。不要用条件筛选后的命中比例推断平台总体频率。

用户要求每15分钟检查状态、实际PID、心跳、SQL累计数、最近增量和停止标记；自动巡检只读，不开启另一采集器、不自动解除风控或重启进程。正常达到目标或确认停止后结束巡检。电脑休眠、重启或执行环境关闭可能中断采集；没有安装开机自启或系统服务。

测试使用临时库和假HTTP/浏览器服务，覆盖原年度边界、自身文本筛选、隐私、去重和硬上限、5并发、限制停止、人工暂停与未读页恢复，不发送平台请求。
