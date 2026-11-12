# 2026-11-13：备份验收、只读原句证据与标注试点交付

本文时间均为 **Asia/Shanghai**。本轮顺序为详细中文基线提交→项目外备份独立验收→新分支→功能开发与验证。**未推送、未恢复采集、未训练模型、未调用真实外部LLM、未启动替代服务器。**

## 1. Git与原数据边界

- 基线提交：`0f7ab5c`，2026-11-12 23:40:11，标题“feat: 留档贴吧年度采集、监督与证据导出实现”，含详细中文说明。
- `main` 保持基线；后续在 `feat/corpus-evidence-20261113` 完成。
- 原150定义、139个不同名称、143查询、上海年度2025-10-26—2026-10-25（365日、13个部分/完整月份）不变。
- 冻结图谱仍为20条接受关系：12条同词形结构关系＋8条有限语义/构式关系。共现只进入待审队列。
- 原库、词表、审计、冻结研读和暂停状态的SHA均与基线一致。原库SHA为 `ae490a0bab9afbf6322a63dbb43cbc2362882344ab2b478120aeea87d6271fe3`；原分析审计23条不因本轮验证增长。
- 采集保持 `paused/operator_checkpoint_pause`，没有恢复runner或监督器。

## 2. 外部备份与恢复

### 核心备份（严格独立核验通过）

位置：项目外同级 `MemeScope-backups/20261113-0010-core-parallel-before-evidence-enhancement/`。

- 143,547个文件、1,863,926,859字节（约1.74GiB），265项明确排除；一个一致性SQLite快照。
- 2026-11-13 00:24:47完成；完整性、schema、业务表行数及保护文件SHA独立匹配。
- [核心恢复说明](<../../MemeScope-backups/20261113-0010-core-parallel-before-evidence-enhancement/恢复说明.md>)；[核心清单](<../../MemeScope-backups/20261113-0010-core-parallel-before-evidence-enhancement/backup-manifest.json>)。

### 历史扩展备份（保留历史版本后验收）

位置：项目外同级 `MemeScope-backups/20261112-2325-before-evidence-enhancement-8a02fa82/`。

- 145,409个载荷条目、28,385,043,794字节（约26.44GiB，不含清单元数据）；37个SQLite快照均通过完整性/schema/源事务业务计数验证。
- 269项、27,888,576字节被明确排除，包括凭据、浏览器配置、缓存与SQLite侧车等。
- 状态为 `verified_with_historical_versions`，**不是整根目录同一时点原子快照**。严格初检确实失败：2份历史记录变动、1份捕获新出现；保留原失败清单和旧版本，另保存3份最终历史版本，最后独立核验稳定补充集合。
- 恢复时先还原基准数据与材料，再按说明将 `historical-final-versions` 覆盖到**新恢复项目**，不改备份、不覆盖原研究项目。
- [扩展恢复说明](<../../MemeScope-backups/20261112-2325-before-evidence-enhancement-8a02fa82/恢复说明.md>)；[扩展清单](<../../MemeScope-backups/20261112-2325-before-evidence-enhancement-8a02fa82/backup-manifest.json>)。

两个备份的主SQLite快照SHA均为 `792813850a236617dfa17f92c6eea15372dfad7c0d1b3d68ea9cc04e4562ea16`。SQLite备份重新形成一致性文件，物理SHA不必与原库相同；不能误称逐字节相同。原文件保留，未删除不完整备份。备份仍在同一E盘及同步域，含未加密私有研究原文，**不是异地灾备或匿名化公开数据集**。

## 3. 生产证据快照与实际统计

- 当前ID：`ev1-6ddffd31cc434d30b0945af3fee4bf9c`。
- 派生库378,310,656字节，SHA `f862f3a8ba22dc7df30a6e246abff6a6e50619697ee26ced4a9b31d4b18a2172`。
- 来源只为已核验核心备份，以 `mode=ro&immutable=1`、`query_only`读取；拒绝非空WAL/journal，构建前后核验源/冻结材料不变。
- 168个筛选组合，每个保留原150个定义ID，总25,200条定义统计。

| 范围 | 可信日期真实记录分母 | 字面候选记录 | 字符出现（跨定义去重） | 原存有效hit行 | 有候选原定义 |
|---|---:|---:|---:|---:|---:|
| 贴吧全部角色 | 207,650 | 42,467 | 70,023 | 75,839 | 147/150 |
| 微博全部角色 | 68,967 | 68,935 | 109,917 | 109,917 | 137/150 |
| 两平台合计 | 276,617 | 111,402 | 179,940 | 185,756 | 149/150 |

贴吧角色：主帖11,527、直接楼层113,567、明确楼中楼预览82,556；微博：帖子68,964、评论3。角色未知0不是总体质量无缺口；贴吧保存标题而缺完整正文1,522条，预览不等于完整回复树。点赞/观看等缺指标仍为空，不能拿数据库默认0当观测。

**新口径只校验已有正文hits**（ID、词形所有权、精确Unicode位置），不重新匹配漏存hits、不用query标签或context补计。旧微博年度模块继续只读取真实微博帖子并重新匹配原别名，因此原149/150年度覆盖与这里137/150的原存hit覆盖是不同口径，不代表原微博被删或年度分母扩大。

分母统计包含所有可信日期真实记录；`evidence_records` 故意只保存111,402条候选正文及已有上下文，**不能把稀疏原文表行数当276,617条完整分母**。独立验证从静态源全记录重算各平台/角色/月分母，并对168组和原文展示/共同命中校验通过。[实际独立统计回执](<../artifacts/evidence-verification-20261113/evidence-production-verification.json>)。

前端保留三页面：词典主面板分平台/角色/月统计、150原ID检索、完整保存原句与上下文、来源与SHA、JSON导出；词条与接受关系详情补只读候选原文；共现队列最多20对、每对最多6条共同正文，不自动晋升关系。纯文本不能恢复未保存媒体、完整回复树或真实作者立场。详见[快照合同](<CORPUS_EVIDENCE_SNAPSHOT.md>)。

## 4. 标注、隔离评测与可选旧AI参考

- 实际选择30个原定义、540条一次出现候选，每定义最多20条；不足或零池保留真实数量，不合成600条。
- 特别审计 `m053/m125/m126`：两平台实际池分别3/39/0，选入3/20/0。不能沿用旧贴吧零池结论为全平台零池。
- 可核验旧AI参考39条；明确支持义项、冻结原来源、完整正文SHA/长度与摘录偏移同时绑定。它们不是人工gold，也不是本次primary出现的独立四类标签。
- 候选分组：reference 12、development 343、test 185。39条旧参考不等于39条reference候选；参考可能来自抽样之外，关联线程整体隔离。
- 同平台线程、原文复制、跨平台规范复制及保守近复制取传递闭包；参考组不进test，不用分组传播标签。未知预训练污染和真人身份不能由这些结构校验证明。
- 人工表单全部pending，label/reviewer_kind为null。评测实跑 `awaiting_human_gold`、`human_gold_count=0`、`metrics=null`。缺任何gold类时Macro-F1仍null；缺预测不从accuracy/Recall分母剔除。
- [原始待审模板](<../artifacts/evidence-pilot/ev1-6ddffd31cc434d30b0945af3fee4bf9c/review-template.json>)、[分组](<../artifacts/evidence-pilot/ev1-6ddffd31cc434d30b0945af3fee4bf9c/splits.json>)、[试点清单](<../artifacts/evidence-pilot/ev1-6ddffd31cc434d30b0945af3fee4bf9c/manifest.json>)。人工填写应另存，不改hash绑定的原产物。

识别新增显式 `use_reviewed_examples=true`；默认false时原请求/响应、`meaning-v1.0`提示与原位置参数调用保持不变。显式选择后最多3个不同来源旧AI参考，排除可见正文/context/来源复用；很短词名输入可能得到有效空结果，不补例句。开启后原句参考会随本次请求发往用户配置API，界面明确提示；未配置或rules模式不能开启，模型失败不降级冒充成功。审计仅记参考ID/数量/快照，不抄入参考原文。当前输入证据子串与候选索引校验仍保留。**本轮只完成支架和模拟合同测试，不声称识别增益。** 详见[标注评测合同](<EVIDENCE_PILOT.md>)。

## 5. 验证与真实失败记录

- 基线：后端2645通过、1跳过、43 subtests；前端202通过。
- 最终后端：**2769通过、1跳过、1条既有Starlette弃用警告、43 subtests通过，209.43秒**。原私有事故fixture仅在确实缺失时跳过，存在但损坏仍失败。[整仓JUnit](<../artifacts/evidence-verification-20261113/backend-full-results-2.xml>)。
- 前端：**221通过**；最终 `tsc -b && vite build` 成功。保留原图谱chunk超过1200kB的既有构建警告，不为本轮扩展打包优化范围。
- Impeccable单代理对改动界面扫描一次，结果 `[]`；这不是实机视觉或全部无障碍证明。
- 离线浏览器通过：使用本机既有Edge、独立临时上下文、虚拟 `.invalid` 地址拦截，实际最终构建＋真实ASGI GET＋不可变静态备份，未启动服务或进入应用lifespan。验证150行、懒读、平台/角色空样本、最多20共现对与6条共同原句、540条实际模板下载及snapshot绑定、保存正文/context逐字符带入、默认参考关闭、演示模式排除；POST和浏览器/API错误均为0。390px移动宽度中页面scrollWidth=390，等待既有侧栏动画完成后截图；不是线上部署或真实模型质量证明。[浏览器回执](<../artifacts/evidence-verification-20261113/offline-browser-verification.json>) · [桌面截图](<../artifacts/evidence-verification-20261113/evidence-desktop-offline.png>) · [手机截图](<../artifacts/evidence-verification-20261113/evidence-mobile-offline.png>) · [原句带入截图](<../artifacts/evidence-verification-20261113/analysis-original-offline.png>)。
- [浏览器实际导出的待审表单](<../artifacts/evidence-verification-20261113/review-template-browser-export.json>)已与冻结源绑定，可作为原产物之外的人工填写副本；540项全部pending，不得默认补normal。

保留失败而不是改写为首次全绿：第一次整仓pytest把basetemp设在项目材料目录，触发202个系统TEMP祖先安全断言setup error（2567测试正文通过）；改用系统TEMP下全新唯一目录重跑，不削弱断言。独立统计初版误把稀疏候选表当分母，随后改为静态源全记录oracle；Windows审计脚本使用不存在的tzdata也真实失败，改用这个现代上海年度明确UTC+8，不安装包或做时区猜测。默认Playwright headless二进制缺失，未按错误提示联网安装，而是核验本机既有Edge后使用独立临时浏览器。子任务历史测试目录错误也保留在[专项验证日志](<EVIDENCE_PILOT.md#7-本子任务验证记录>)。

## 6. 使用与剩余研究工作

[最终验收汇总](<../artifacts/evidence-verification-20261113/final-acceptance.json>)重新核对原库/冻结文件/暂停状态SHA、静态源/派生库SHA、试点全部产物大小与SHA、无失败JUnit、浏览器实际模板下载及最终构建资源SHA；不把合成合同测试当生产识别质量。浏览器下载表单另行实跑离线evaluate，仍为零人工gold与null指标。

本轮构建已生成本项目静态资源，但没有启动/替换服务器或证明原站已部署；下次按[项目启动说明](<../README.md#启动>)启动既有应用即可读取本机发布快照。干净克隆不带真实数据库/试点，需要按备份说明恢复并显式构建，不用缺失数据伪装ready。

后续实质研究需要人工：逐次出现标注、引用/立场/目标与证据、双标仲裁；再用独立test gold比较规则/原LLM/显式参考LLM。没有这一步就不能给准确率、F1、改进幅度或已确认有害用法。共现关系还需逐条核对完整语境后人工接受，不将普通游戏“人机”、否定攻击、自嘲或引述直接当烂梗攻击金标。
