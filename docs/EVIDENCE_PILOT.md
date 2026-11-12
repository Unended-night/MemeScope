# 证据试点、只读研读参考与离线评测

本轮是工程支架，**没有训练模型、生成四类标签、制造独立人工金标或报告生产准确率**。候选是冻结年度样本的字面命中，不是已确认梗义或有害表达。

## 1. 数据边界与唯一合同

- 年度窗口固定为2025-10-26—2026-10-25（Asia/Shanghai），13个日历月桶，首尾月不足整月。
- 准备工具是[prepare_evidence_pilot.py](<../scripts/prepare_evidence_pilot.py>)；服务接口是[reviewed_examples.py](<../backend/reviewed_examples.py>)。
- 使用[evidence.require_snapshot](<../backend/evidence.py>)核验当前离线快照。只从派生SQLite以`mode=ro&immutable=1`及`query_only`读取，**不打开原生产语料库**、不写`analysis_runs`，不采集、不联网、不调用外部模型。
- 原150条定义及同名原ID保留；不修改词表、冻结研读及已接受关系。旧研读只通过[semantic_review.load_review](<../backend/semantic_review.py>)取得明确发布且通过一致性校验的文档。
- 实际快照manifest字段为`review_sha256`；pilot的`bindings.semantic_review_sha256`显式映射该字段，不兼容猜测其他版本。绑定另含`snapshot_id`、`catalog_sha256`、`source_database_sha256`及整个快照manifest规范JSON的SHA。
- 空上下文在快照中是`context_sha=NULL`；表单显示空字符串，分析用`context_sha256=SHA256('')`，另存`source_context_sha256=null`并保留原`record_sha256`，不会把不存在的上下文当成已观察证据。源URL缺失时保留`null`与缺失标志，不补造链接。
- 输出仅带原正文/上下文、帖子来源与核验字段、明确质量标志；不附加用户名、作者ID或原始metadata块。正文仍是原始文本，可能包含引述或个人识别文字；不应据此声称已完成匿名化或公开发布完整语料。

## 2. 准备CLI与文件

```powershell
# 使用当前CURRENT快照；可选显式--snapshot-id ev1-<32位hex>
.\.venv\Scripts\python.exe -B scripts/prepare_evidence_pilot.py prepare

# 默认约30原始定义ID、每ID最多20不同记录；可调低，不能调高
.\.venv\Scripts\python.exe -B scripts/prepare_evidence_pilot.py prepare --snapshot-id SNAPSHOT_ID --definitions 30 --per-definition 20
```

输出独占新目录`artifacts/evidence-pilot/<snapshot_id>/`。**既有目录，包括上次中断产生的目录，一律拒绝覆盖**；manifest最后写入。中断、缺文件、SHA不符或绑定不一致均不可当ready读取。快照ID参数服从当前CURRENT合同：当前快照改变会报409，旧pilot不会自动套用到新语料。

| 产物 | 内容 |
|---|---|
| `cases.jsonl` | 每行一个原定义的一次出现；原文、上下文、来源、角色、日期、线程、全部同定义命中及SHA |
| `review-template.json` | 人工填写表；默认全部pending、label/reviewer_kind为null |
| `reference_cases.json` | 可核验的旧AI研读参考，显式非独立人工gold |
| `splits.json` | 可执行检查的参考/开发/测试分组、成员ID与规范正文SHA |
| `manifest.json` | 快照/词表/研读/原数据库绑定，四份产物的文件SHA及长度，实际选择数量、零候选审计与参考排除计数 |

选择规则：

1. 读取**完整快照候选表**的记录身份和分层字段，再取所选正文；不是从API有限展示池抽取，也无需把全部长正文加载到内存。
2. 优先人机、唐/唐人、给、米、出生、绿茶、抽象、安卓、伞兵、牛马、逆天、福瑞，保留同名原ID，余位兼顾实际稀少定义。
3. 明确保留`m053/m125/m126`做零候选审计。以实际计数为准，不能用其他词替换或为其合成例句。
4. 按观察到的平台/月/角色轮转，优先不同线程，之后才补同线程不同记录；排序与选择可重复。每定义最多20条，**不保证600条**；零池仍输出约30个原ID及0实际案例。
5. 一条case只标注`primary_span={start,end,term}`所指的一次出现。主span取排序后的第一实际命中，字符位置绑定原文；`all_same_definition_hits`保留其他出现，不要求它们同标签。
6. `case_id`由原定义、记录身份及内容/记录/span SHA稳定散列；`case_sha256`覆盖不可变case字段。正文/上下文SHA是原UTF-8内容SHA，不是规范化正文SHA。

表单另含`usage_function`、`quote_stance`（引用/立场）、`target`、`meaning`、`evidence_quote`及`reason`。解释规范遵循[产品定义](<DESIGN.md>)：网络义、自嘲、无害玩笑、引述、讨论或反对辱骂**不自动等于harmful**；证据不足用uncertain，不能补成normal。

## 3. 旧研读参考的资格

仅从所选原ID的已发布`evidence_reviews`导出小量参考，每定义最多3例：

- 定义有`saved_context_support`，明确非空`supports_sense_keys`；阅读/理由不是疑似、冲突、污染、证据不足、未确认等。
- `saved_context.source_id`必须精确连接当前快照的WB候选记录。
- **完整正文SHA、正文长度、摘录偏移、原始摘录及摘录SHA同时一致**。相同摘录前缀或相似来源名不算同源。
- 必须仍有该原定义的有效字面span。保留原句、旧reading/reason、支持义项及含义、证据ID和SHA。
- `reviewer_kind='ai_semantic_reading'`、`review_status='ai_reviewed_reference'`、`label=null`。旧阅读是冻结摘录范围的解释，不是本次primary occurrence的独立人工四类标签。

不匹配、无支持、歧义、摘录SHA错误及限额排除均列在`reference_exclusions`。排除规则偏保守，不应把被排除解释成语义错误或没有网络义。

## 4. 泄漏隔离

将候选和参考一并形成连通组，取传递闭包：

- 相同平台限定的`thread_key`；
- 重复正文、跨平台NFKC/casefold后移除空白/标点/符号的同一正文（保留字母、数字和组合字符）；
- 至少12个规范字符、短/长长度比不低于90%的正文包含型近复制，如少量转载前缀。

含一条合格旧参考的整个连通组归`reference`，其余组按固定hash约70/30分到`development`/`test`，不是保证精确比例。`assert_no_leakage()`核验同线程/近复制不会跨集合、一条case只属于一个组及参考不能混入test。不同定义、不同出现可以有不同人工标签，**分组不传播标签**。

这里排除的是可见数据复用，不保证识别语义改写，也不能证明未知公共资料或模型预训练中没有这些原句。

## 5. 只读Python接口

```python
from backend.reviewed_examples import retrieve, status, template, Unavailable

status(snapshot_id=None)
template(snapshot_id=None)
retrieve(text, context='', snapshot_id=None, limit=3)
```

- `Unavailable`为ValueError子类，带`code/message/status_code`；保留底层EvidenceError的missing/invalid/changed及422/409/503，不能展示成0候选或成功。
- `status()`返回`snapshot_id/status`、`candidate_count`、`selected_definition_count/ids`、`zero_candidates`、`eligible_reference_count`、`human_gold_count=0`、`evaluation_status='awaiting_human_gold'`、`reviewer_kind/reference_exclusions/methodology`。元数据读取不扫描原语料；产物SHA按文件状态缓存校验，参考仍核验冻结阅读与派生记录。
- `template()`返回绑定、标签说明及全部pending人工表单，不导入或接受人类gold。
- `retrieve()`仅匹配**输入正文**中的最长非重叠词形（英文边界与正式识别一致，同词形原ID仍保留），上下文只用于防复用。只读取已核验参考，不读取pending/development/test例子。
- 同一次最多3个不同来源，`limit`只能1—3；正文/上下文中显式出现参考来源URL/长source_id时排除；当前正文或上下文与参考正文/摘录/上下文的原文或规范化**双向子串复用**均排除。此过滤很保守，极短词名输入可能得到空结果。
- 结果顶层为`snapshot_id/status/reviewer_kind/examples/methodology`；有例为`ready`，有效无匹配为`empty`，不是失败。每例含原`meme_id`、`source/source_id`、URL、text/context、日期/平台/角色、primary_span、reading/senses/reason、hashes及`reading_scope`，不冒称人类检索库。

API的`human_gold_count=0`描述这个只读pilot里的已发布标签；外部人工文件不会因离线评测自动写回pilot或成为服务端gold。

## 6. 离线gold与prediction协议

```powershell
# 尚无人工gold时输出awaiting_human_gold、metrics=null
.\.venv\Scripts\python.exe -B scripts/prepare_evidence_pilot.py evaluate --snapshot-id SNAPSHOT_ID

# 外部人工表单与离线预测均由使用者显式提供，不调用模型
.\.venv\Scripts\python.exe -B scripts/prepare_evidence_pilot.py evaluate --snapshot-id SNAPSHOT_ID --gold GOLD_JSON --predictions PREDICTIONS_JSON
```

人工表单应从只读模板另存为外部文件，不能编辑原产物。可在其他文件里研究开发/参考用例，但**评测提交的accepted条目必须都是test**；reference/development的已接受gold不会被静默丢弃，而是整份拒绝。

- gold顶层：`schema='memescope.evidence-gold.v1'`、与pilot一致的`bindings`、`annotations`数组。
- gold每条：已知`case_id`、完整原`hashes`、`primary_span`；明确`review_status='accepted'`、`reviewer_kind='human'`、非空`reviewer/reason`、合法四类`label`及确实出现在原text/context的非空`evidence_quote`。若包含text/context/meme_id等字段，必须与冻结case一致。
- pending且label/reviewer_kind为空的行不计gold；missing/null标签从不变成normal。AI阅读或非test接受记录不是评测gold。
- prediction顶层：`schema='memescope.evidence-predictions.v1'`、同一`bindings`及`predictions`数组。每条必须有相同case/hash/span绑定及合法四类label，只允许test；即使尚无gold，也先验证显式提交的prediction。
- 重复ID、未知ID/类别、SHA/span/正文/原定义绑定不符、不存在的引用、参考/开发污染一律拒绝。CLI还把case重新绑定到派生SQLite实际记录及命中，不允许仅重算文件SHA冒充原例。

纯函数接口为`select_definitions/sample_records/collect_references/assign_splits/assert_no_leakage/validate_predictions/evaluate`；`load_evaluation_bundle()`完成文件及源记录核验后供evaluate使用。

**没有accepted人类test gold时：**`status='awaiting_human_gold'`、`human_gold_count=0`、整个`metrics=null`。

有结构合法的外部人类记录时，返回四类混淆矩阵、逐类Precision/Recall/F1及support、覆盖率、缺预测ID、未使用test预测数。缺预测不补normal，仍进入实际类support/Recall及accuracy分母。逐类零分母按0约定；**只要gold缺任何一类，主Macro-F1为null**，列出`missing_gold_classes`与`macro_f1_status='partial_gold_class_coverage'`；全部四类覆盖时才取固定四类均值。不得把只覆盖某类的平均数称完整四类成绩。

这些是结构与算术校验，**不能证明填写者是独立真人、标签语义为真、盲审独立性或双人一致性**。真实金标、双标仲裁和不同模型/规则基线比较仍需要后续人工工作。

## 7. 本子任务验证记录

专项测试为[test_evidence_pilot.py](<../tests/test_evidence_pilot.py>)，全部使用合成150定义、SQLite及发布研读，不使用生产语料作为准备输入。覆盖空池、上限、线程多样性、原文/上下文/span/ID和文件SHA篡改、旧AI/未审核参考、完整正文而非摘录前缀匹配、零候选、同线程及跨平台近复制、当前输入/上下文双向复用、只读连接、来源限额、gold/prediction污染及四类算术。

- 第一轮：51 passed，24.29s（实际producer合同对齐前）。
- 第二轮：pytest basetemp父目录未建立，1 setup error，0.36s；没有测试正文失败，已查明并显式建立独立父目录，保留失败记录。
- 对齐后第三轮：70 passed，29.02s；合成原SQLite/词表/研读文件SHA及原行数在准备与检索前后不变。
- 最终最长匹配补充轮：71 passed，59.47s；保留同词形原ID、最长匹配和英文边界额外验证通过。详见[独立测试日志](<../artifacts/evidence-pilot-tests-f4f01bf4-20261113/TEST_LOG.md>)。

```powershell
# 使用新的从未存在的basetemp子目录，避免pytest清理既有输出；关闭缓存写入
.\.venv\Scripts\python.exe -B -m pytest tests/test_evidence_pilot.py -q -p no:cacheprovider --basetemp artifacts/evidence-pilot-tests-f4f01bf4-20261113/NEW_RUN
```

子任务没有执行生产build/prepare、全套后端/前端测试、服务器、采集、联网或外部LLM调用。生产准备、GET路由与识别引擎接线由父代理另行执行和验证，本文不把这些工作算作已完成的专项结果。
