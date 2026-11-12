# 离线语料证据快照：构建、接口与统计边界

## 数据流与保护范围

[离线构建器](<../scripts/build_evidence_snapshot.py>)仅接受项目活数据目录之外的明确静态 SQLite 备份，以 `mode=ro&immutable=1` 和 `query_only` 连接。连接前拒绝非空 WAL 或回滚 journal；不删除侧车文件、不进行 checkpoint，也不尝试降级忽略 WAL。前后核验源数据库及 SQLite 侧车文件集合、大小、修改时间与 SHA256；同时核验词表与冻结研读字节未变。源文件发生变化时不得发布 CURRENT。

派生产物位于独立的新快照目录：`artifacts/evidence-snapshots/<snapshot_id>/evidence.sqlite3` 和 `manifest.json`。原库、词表、冻结研读及采集状态均不写入。派生库关闭后进行完整性、外键和候选行数核验，记录数据库 SHA，再原子发布 CURRENT。失败的未发布目录仅供诊断，不被接口自动采用。

[只读查询模块](<../backend/evidence.py>)不使用原库连接或统计扫描，也不触发构建或采集。首次加载某个派生文件会验证 manifest 的文件 SHA；文件指纹不变的后续请求复用已核验结果，只查询 metadata、预计算统计与有限例句。冻结词表/研读绑定仍按实际字节 SHA 检查。无快照、旧版本、绑定变化或损坏均明确返回 503，不回退成零。

## 固定统计范围

- 年度：上海时间 2025-10-26—2026-10-25，13 个自然月片段；首尾月份不是完整月份。
- `platform`：`all`、`wb`、`tieba`；默认 `tieba`。
- `role`：`all`、`post`、`floor`、`preview`；默认 `all`。
- `month`：`all` 或年度内的 `YYYY-MM`；默认 `all`。
- 仅真实记录。微博日期复用已有 `annual.published_day`；贴吧原始时间证据复用已有 `_publication_day`。
- 主帖是 `post`；普通直接评论/楼层是 `floor`；有明确预览来源标记的贴吧楼中楼是 `preview`。角色证据不足的记录保留在 `all`，单列 `quality.unknown_role`，不塞入具体类型。

分母为所选范围内可信日期真实记录的 DISTINCT record_id，包含未命中但保存为上下文的记录。匹配方法为 `stored_hits_verified_v1`：只校验已有正文 hits 的原定义 ID、原 aliases 所有权、精确字符区间与保存文本，不使用 query 标签补数，也不从 context 中增加命中。

- `matched_records`：某定义命中的去重记录数。
- `occurrences`：该定义内去重字符出现次数。
- `literal_records`：任意定义命中的去重记录数。
- `literal_occurrences`：跨定义共用相同字符区间时去重后的字面出现次数。
- `stored_hit_rows`：校验通过的 hit 行数，保留同名定义重复；不要与上一项混称。
- `record_definition_pairs`：记录—定义对数，不能当独立文本数。

原150个定义 ID 保留。坏 hit、未知定义、窗外和不可信时间在 manifest 排除项披露，不修复原库。这一方法与旧微博年度模块重新匹配别名的统计并非完全相同，不混标口径。

有分母、某词无命中可以显示样本内 0；筛选范围完全无样本时标 `no_sample`，命中数和出现次数返回 null，不能解释为平台不存在该词。

## 接口合同

1. `GET /api/evidence?platform=tieba&role=all&month=all`
   - 返回 `snapshot_id`、时间、年度片段、方法、summary 和原序150 items。
   - summary 包含去重分母、字面候选、两种出现数、定义对数、非零定义数与质量信息。
   - item 包含 `meme_id/name/matched_records/occurrences/posts/floors/previews/with_context/title_only/quality`。
2. `GET /api/evidence/examples?meme_id=m001&snapshot_id=...&platform=tieba&role=all&month=all&limit=6`
   - snapshot_id 必须来自统计响应；默认6，上限12。
   - 返回保存的正文与已有 context，不自动改写或截断；展示池按稳定记录顺序预选，不是统计代表性抽样。
   - 保留记录/线程/来源 ID、稳定 thread_key、发表和采集时间、来源、命中位置、内容 SHA、记录 SHA、已有回执 SHA 和质量信息。
   - `start/end` 是 Python Unicode codepoint 下的左闭右开区间；前端含 emoji 时不能直接使用 UTF-16 下标。
3. `GET /api/evidence/cooccurrence?platform=tieba&role=all&month=all&snapshot_id=...&limit=20`
   - 仅同一正文中的字面共现，返回未审核统计候选。
   - `left_id/right_id` 可以同时提供，不能只提供一个；返回显式 `pair_summary` 与最多6条共同命中原句。
   - 支持线程数是共同命中正文所属线程的去重数，不把同帖中两个不同评论自动当作同句共现。
   - 同词形资料重叠显式标记；无共现不是否定语义，共现不证明同义、派生、因果或起源。不修改已接受图谱。

所有成功响应都携带 snapshot_id。请求 ID 与当前发布版本不同返回 409，前端应丢弃迟到结果并重新读取统计。非法筛选/数量返回 422，未知原定义返回 404。新原库数据不会自动进入旧派生快照，接口标明读取与构建时间。

## 内部表与公开 helper

- `definitions(meme_id,ordinal,name,aliases_json)`：原150定义。
- `contents(sha256,text)`：候选原句及已有 context 按内容 SHA 去重。
- `evidence_records`：候选记录，包含 `record_id/platform/role/source_id/thread_id/thread_key/post_id/parent_id/published_at/published_day/month/collected_at/url/query/batch/text_sha/context_sha/record_sha/flags_json/provenance_json/metrics_json`。
- `evidence_hits(record_id,meme_id,term,start,end)`：正文精确字符命中。
- `summary_cube/item_cube`：有限筛选组合的预计算 JSON 统计。
- `example_pool`：每个筛选与定义最多12条展示记录；父代理的评测抽样应读取全候选记录，不使用展示池作为总体。
- `pair_cube/pair_example_pool`：未审核同句共现与至多6条对应记录。
- `meta`：版本、快照 ID、词表/研读绑定与匹配方法。

公开 `require_snapshot(snapshot_id=None) -> (manifest, database_path)`、`connect_snapshot(path)` 和 `format_records(connection, record_ids, meme_id=None)`，便于其他模块只读复用。错误类型 `EvidenceError` 提供 `status_code/code/message`。

metadata 只保留明确溯源白名单，嵌套账户字段不外发。内容 SHA、记录 SHA 与原始回执 SHA 不同；回执 SHA 缺失不合成。标记缺失的互动数输出 null；未提供指标来源标记时标 provenance_unknown，不把默认0当真实观测。

## 限定验证

[临时数据库专项测试](<../tests/test_evidence_snapshot.py>)只使用合成记录、150个测试定义和临时文件，覆盖范围与角色、重复词条/命中、context-only 分母、0/null、原句与 SHA、来源白名单、共现、静态源变化、快照缺失/损坏/失效，以及禁止原库/采集/网络的接口路径。测试不进入原应用 lifespan，不运行真实平台请求。

```powershell
.\.venv\Scripts\python.exe -B -m pytest tests/test_evidence_snapshot.py -q -p no:cacheprovider
```

生产构建由父代理在项目外备份验收完成后明确执行；本模块开发阶段不自行运行生产 builder 或完整项目回归。
