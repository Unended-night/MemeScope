# 原23条关系提案机械主审材料

- `semantic_accuracy_measured: false`。这里只搬运现存原提案、原条目、原研读和提案明确引用的现存片段。
- 不是接受列表，不添加引用，不对齐占位义项，不据本文件补做语义推断。
- JSON代码块完整保留原字段和所有已存字符；Unicode换行使用JSON转义，代码块内excerpt解码后即精确原片段。
- 一个source_id多个片段会全部展示；同源重绑定不增加独立post数。
- 下表行号为本文件1-based、首尾均含；原提案与双端字段未截断。

## 逐提案行目录

| # | 原提案双端 | type | 起止行（含首尾） |
|---|---|---|---|
| 01 | m002 → m124 | duplicate_entry | [37–228](<compiler-relation-review.md#L37-L228>) |
| 02 | m007 → m019 | near_meaning | [229–577](<compiler-relation-review.md#L229-L577>) |
| 03 | m008 → m112 | duplicate_entry | [578–1130](<compiler-relation-review.md#L578-L1130>) |
| 04 | m016 → m071 | duplicate_entry | [1131–1408](<compiler-relation-review.md#L1131-L1408>) |
| 05 | m016 → m134 | derived_expression | [1409–1686](<compiler-relation-review.md#L1409-L1686>) |
| 06 | m018 → m051 | near_meaning | [1687–1987](<compiler-relation-review.md#L1687-L1987>) |
| 07 | m019 → m031 | near_meaning | [1988–2337](<compiler-relation-review.md#L1988-L2337>) |
| 08 | m023 → m068 | duplicate_entry | [2338–2606](<compiler-relation-review.md#L2338-L2606>) |
| 09 | m023 → m024 | near_meaning | [2607–2913](<compiler-relation-review.md#L2607-L2913>) |
| 10 | m024 → m069 | duplicate_entry | [2914–3177](<compiler-relation-review.md#L2914-L3177>) |
| 11 | m026 → m087 | duplicate_entry | [3178–3461](<compiler-relation-review.md#L3178-L3461>) |
| 12 | m026 → m057 | near_meaning | [3462–3763](<compiler-relation-review.md#L3462-L3763>) |
| 13 | m028 → m070 | duplicate_entry | [3764–4259](<compiler-relation-review.md#L3764-L4259>) |
| 14 | m029 → m067 | duplicate_entry | [4260–4671](<compiler-relation-review.md#L4260-L4671>) |
| 15 | m045 → m129 | duplicate_entry | [4672–4880](<compiler-relation-review.md#L4672-L4880>) |
| 16 | m055 → m148 | near_meaning | [4881–5436](<compiler-relation-review.md#L4881-L5436>) |
| 17 | m066 → m096 | duplicate_entry | [5437–5829](<compiler-relation-review.md#L5437-L5829>) |
| 18 | m083 → m084 | near_meaning | [5830–6211](<compiler-relation-review.md#L5830-L6211>) |
| 19 | m116 → m117 | paired_quotation | [6212–6671](<compiler-relation-review.md#L6212-L6671>) |
| 20 | m123 → m116 | duplicate_entry | [6672–7070](<compiler-relation-review.md#L6672-L7070>) |
| 21 | m123 → m117 | paired_quotation | [7071–7476](<compiler-relation-review.md#L7071-L7476>) |
| 22 | m124 → m002 | duplicate_entry | [7477–7670](<compiler-relation-review.md#L7477-L7670>) |
| 23 | m129 → m045 | duplicate_entry | [7671–7881](<compiler-relation-review.md#L7671-L7881>) |

## 01. m002 → m124

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m124",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m124:current_meaning（对应network，待另一组义项键对齐）",
  "claim": "唐这一疾病借称义的重复记录；唐人及历史义不等同。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m002.name: 唐／唐人",
    "m002.current_meaning: 特定语境中辱骂他人愚蠢、迟钝或行为异常，具有残障污名化性质；正常用法仍存在。",
    "m124.name: 唐",
    "m124.current_meaning: 意为\"蠢、傻、离谱、操作下饭\"，常与\"唐完了\"等连用，带有明显侮辱性，属于以疾病骂人的烂梗。"
  ],
  "source_ids": [],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-1a2952fdead78aa3ae6b48ed4f1764e7ccb2e7c80e1263d78d26a8f61dc3a22b",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m002",
  "ordinal": 0
}
```

### source端原条目与原研读：m002

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m002",
  "name": "唐／唐人",
  "aliases": [
    "唐／唐人",
    "唐",
    "唐人",
    "唐完了"
  ],
  "category": "身份与群体标签",
  "mechanism": "截短“唐氏综合征”名称，以疾病标签攻击他人的智力、外貌或行为。",
  "period": "起源待核实；2025年已有明确报道。",
  "original_meaning": "唐为朝代名、姓氏；唐人可指唐代人。侮辱用法借用疾病名称，非由朝代义直接演变。",
  "current_meaning": "特定语境中辱骂他人愚蠢、迟钝或行为异常，具有残障污名化性质；正常用法仍存在。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 4
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m002",
  "reading_summary": "朝代/姓名唐与以唐氏综合征污名化人的唐必须分开；这轮六条均不支持侮辱义，原表并不能代替外部证明。另四个定向例仍为普通唐人、唐人街或钱唐人，未提升侮辱义。",
  "senses": [
    {
      "key": "literal",
      "meaning": "朝代名、姓氏或专名构件；唐人可指唐代人",
      "usage_function": "历史、人名等通常指称"
    },
    {
      "key": "network",
      "meaning": "借疾病名称讥讽人的智力、行为或外貌",
      "usage_function": "贬损标签，待本组语境核实"
    }
  ],
  "boundary_notes": [
    "唐艺昕、唐纳德、新唐书、唐扬炸鸡均不能编码为梗义。",
    "m124共享唐词形，但唐人范围更宽，不是整条完全等价。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m124

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m124",
  "name": "唐",
  "aliases": [
    "唐",
    "唐完了"
  ],
  "category": "身份与群体标签",
  "mechanism": "作为侮辱性网络用语被青少年和社交平台传播，将\"唐\"与\"唐氏综合征\"联系起来，用来形容愚蠢、离谱的人或行为，因用疾病骂人而被视为烂梗。",
  "period": "约2023年前后",
  "original_meaning": "本义为中国朝代名。",
  "current_meaning": "意为\"蠢、傻、离谱、操作下饭\"，常与\"唐完了\"等连用，带有明显侮辱性，属于以疾病骂人的烂梗。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 126
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m124",
  "reading_summary": "与m002共享唐这一词形及原表的疾病借称义，但本包六例实际都是朝代、书名、人名和唐扬炸鸡，没有唐完了或骂人用法。独立读本包后不能借A的词表比较替代语境支持。",
  "senses": [
    {
      "key": "literal",
      "meaning": "唐朝及唐字在书名、人名、食品名中的常规构件",
      "usage_function": "历史、专名与食物指称"
    },
    {
      "key": "network",
      "meaning": "原表声称用唐借指愚蠢/离谱的人或行为，带疾病污名联想",
      "usage_function": "贬评或自嘲；本包未证"
    }
  ],
  "boundary_notes": [
    "姓唐、唐纳德的译名构件与唐朝均不能解释为疾病攻击。",
    "识别疾病污名话语不认可其把疾病等同愚蠢的前提。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "original_meaning",
      "proposal": "除朝代外列人名、译名和唐扬食物名为必要排除项。",
      "reason": "本包多数命中不为朝代本身，单字歧义极高。"
    },
    {
      "field": "mechanism",
      "proposal": "传播群体、形成时间和唐氏借称链注明待核；不将每次命中判为侮辱。",
      "reason": "本包六例无目标侮辱用法。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m124:current_meaning（对应network，待另一组义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 02. m007 → m019

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m019",
  "type": "near_meaning",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "在发帖人评价他人不满、恼怒反应的狭窄语境，红温与破防可作近义反应评价候选；样本未证明统一诱因。",
  "rationale": "替换测试（AI构造，非原帖引语、非已验证场景）：对这件事他红温了／对这件事他破防了，可在恼怒读法下作近似评价。样本分别有气红温了及发帖人讥评粉丝破防，仅支持情绪评价/归因框架，不充分证明遭嘲讽或争论失败等共同诱因；可替换性仍是待主审验证的局部语义假设。",
  "counterexample_or_limit": "被歌声感动得破防不意味着红温；害羞/发热红温不意味着心理防线被击破。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "medium",
  "catalog_basis": [
    "m007.current_meaning: 指愤怒、急躁、尴尬等强烈反应；“你红温了”可用于挑衅、嘲笑失态。",
    "m019.current_meaning: 可表示感动、伤心或心理受冲击；“这就破防了”可嘲讽对方脆弱、恼怒。"
  ],
  "source_ids": [
    "5358057237513431",
    "5357686938145302",
    "5357689627476303"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-7fb4117306da252a36c8b3425b703329912e7bfff903148946b25ce8e37a8044",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m007",
  "ordinal": 0
}
```

### source端原条目与原研读：m007

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m007",
  "name": "红温",
  "aliases": [
    "红温"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "将游戏过热状态类比为人因情绪激动而脸红、失控。",
  "period": "2024年进入年度流行语榜单。",
  "original_meaning": "相关游戏中指过热、进入红色温度状态。",
  "current_meaning": "指愤怒、急躁、尴尬等强烈反应；“你红温了”可用于挑衅、嘲笑失态。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 9
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m007",
  "reading_summary": "过热映射情绪失控在气红温了、复制红温了中清楚；另一些只描述红脸影像，不能都当愤怒。游戏来源与年度首现仍需外部核。",
  "senses": [
    {
      "key": "literal",
      "meaning": "游戏中温度过高进入红色状态",
      "usage_function": "技术状态说明"
    },
    {
      "key": "network",
      "meaning": "因愤怒、急躁等情绪而像过热一样难以平静",
      "usage_function": "宣泄、自嘲或挑衅"
    },
    {
      "key": "flush",
      "meaning": "因害羞等出现脸红/强烈反应",
      "usage_function": "调侃人物反应"
    }
  ],
  "boundary_notes": [
    "红温不一定破防：羞涩、生理热或兴奋不能替换成被激怒。",
    "无法仅凭短句判定实际面部颜色。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m019

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m019",
  "name": "破防",
  "aliases": [
    "破防"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "将防御被突破映射到心理防线被突破。",
  "period": "2021年进入年度流行语榜单。",
  "original_meaning": "突破防御；游戏中指防御被攻破。",
  "current_meaning": "可表示感动、伤心或心理受冲击；“这就破防了”可嘲讽对方脆弱、恼怒。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 21
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m019",
  "reading_summary": "心理防线被突破既可感动难过，也可气急败坏。样本有追星情绪、自嘲套房谐梗及对粉丝的挑衅，不可全解释为作者攻击。",
  "senses": [
    {
      "key": "literal",
      "meaning": "防御被攻破",
      "usage_function": "游戏/军事状态"
    },
    {
      "key": "emotional",
      "meaning": "心理防线被触动，感动、悲伤或难承受",
      "usage_function": "自述情感冲击"
    },
    {
      "key": "network",
      "meaning": "认为对方因争论/刺激而恼怒失态",
      "usage_function": "挑衅、嘲笑反应"
    }
  ],
  "boundary_notes": [
    "感动破防不等于红温或急了。",
    "昵称出现不是该帖发生破防。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5358057237513431

```json
{
  "source_id": "5358057237513431",
  "url": "https://m.weibo.cn/detail/5358057237513431",
  "published_at": "2026-10-25T15:57:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "8f3b2214d294b36691bdf446697cb1603f1c4e41172d930ec2de6a0e995e7c0b",
  "frozen_body_chars": 8,
  "excerpt_start": 0,
  "excerpt_end": 8,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "给我气红温了 ​",
  "id": "ctx-ec1ee8b4a0162d009ff692b4a3ef62199eec99bc2a8b4423307fa1c3c6bcd1cf",
  "kind": "saved_context",
  "excerpt_sha256": "8f3b2214d294b36691bdf446697cb1603f1c4e41172d930ec2de6a0e995e7c0b",
  "candidate_origins": [
    {
      "definition_id": "m007",
      "owner_ids": [
        "m007"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m001-m015.json",
      "packet_sha256": "b683ed6da9a79bc080cef87e3dcc047a8848eb5368e97c0ac2fc2a7e4f206c5c"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m007": [
    {
      "source_id": "5358057237513431",
      "reading": "网络义",
      "reason": "气红温了明确愤怒反应。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-ec1ee8b4a0162d009ff692b4a3ef62199eec99bc2a8b4423307fa1c3c6bcd1cf",
      "compiler_variant_id": "reading-4812f7342750a2e4869e764aa7e37f6e0c953d39e9db564a36f78d4475806ffd"
    }
  ],
  "m019": []
}
```

#### 显式source_id：5357686938145302

```json
{
  "source_id": "5357686938145302",
  "url": "https://m.weibo.cn/detail/5357686938145302",
  "published_at": "2026-10-24T15:26:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "ee4d5cf504eb2ded1e04edba4283e4982884d60085b38dfca88b35f6c5f00da5",
  "frozen_body_chars": 21,
  "excerpt_start": 0,
  "excerpt_end": 21,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "穿个情侣衣能让你们破防成这样真情侣穿咋了嘛",
  "id": "ctx-4700009f7217af26d677d9799c39aab6999751dd409089811d86b2422fab3af5",
  "kind": "saved_context",
  "excerpt_sha256": "ee4d5cf504eb2ded1e04edba4283e4982884d60085b38dfca88b35f6c5f00da5",
  "candidate_origins": [
    {
      "definition_id": "m019",
      "owner_ids": [
        "m019"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m007": [],
  "m019": [
    {
      "source_id": "5357686938145302",
      "reading": "网络义",
      "reason": "情侣衣让对方破防，挑衅不满者。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-4700009f7217af26d677d9799c39aab6999751dd409089811d86b2422fab3af5",
      "compiler_variant_id": "reading-44276482011c3f38cfe4b47ede8b715bcc59d5b12ea5ce71a5a94fdd724856ad"
    }
  ]
}
```

#### 显式source_id：5357689627476303

```json
{
  "source_id": "5357689627476303",
  "url": "https://m.weibo.cn/detail/5357689627476303",
  "published_at": "2026-10-24T15:36:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "a48febc2e56c3751a3a5515d849490a237defc7193116fe3bec663c4a7630618",
  "frozen_body_chars": 37,
  "excerpt_start": 0,
  "excerpt_end": 37,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "9//@映玥航行:奇文99💙💗奇文好好磕啊💙💗唯粉姐姐破防的样子好美啊💙💗",
  "id": "ctx-d75977b8f6f378b6ec667ccf628929c13ab0e25d031802a63f21d72a171cd9f5",
  "kind": "saved_context",
  "excerpt_sha256": "a48febc2e56c3751a3a5515d849490a237defc7193116fe3bec663c4a7630618",
  "candidate_origins": [
    {
      "definition_id": "m019",
      "owner_ids": [
        "m019"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m007": [],
  "m019": [
    {
      "source_id": "5357689627476303",
      "reading": "网络义",
      "reason": "夸唯粉姐姐破防的样子美，明显反讽。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-d75977b8f6f378b6ec667ccf628929c13ab0e25d031802a63f21d72a171cd9f5",
      "compiler_variant_id": "reading-cdf3ff27e5ba22e4d95aee6cb9aeb7a0c30bfe790adc543051d2641b06970704"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 03. m008 → m112

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m112",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m112:current_meaning（对应network，待另一组义项键对齐）",
  "claim": "抽象的荒诞无厘头网络义重复，时间说法差异须另审。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m008.name: 抽象",
    "m008.current_meaning: 形容荒诞、离谱、难以理解的内容或行为；可欣赏其搞笑，也可讽刺其不正常。",
    "m112.name: 抽象",
    "m112.current_meaning: 网络含义：怪异、无厘头、离谱、猎奇、难以理解的整活内容"
  ],
  "source_ids": [
    "5326890463134607",
    "5357676424860549",
    "5357686046328257",
    "5358057808986460"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-eb9e01b023994c03ded0b7f1086eb1d41fd2880aa9ea227acb2577c9f91c07a8",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m008",
  "ordinal": 0
}
```

### source端原条目与原研读：m008

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m008",
  "name": "抽象",
  "aliases": [
    "抽象"
  ],
  "category": "反讽与评价",
  "mechanism": "直播与网络亚文化将“难以理解”转化为荒诞、反常规的评价。",
  "period": "更早已有圈层用法；2024年进入年度流行语榜单。",
  "original_meaning": "从具体事物中提取共同属性；也指不具体、难以形象把握。",
  "current_meaning": "形容荒诞、离谱、难以理解的内容或行为；可欣赏其搞笑，也可讽刺其不正常。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 10
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m008",
  "reading_summary": "学术的不具体与网络的荒诞滑稽并存。抽象表情包、剧透可作为令人开心的审美标签，不必是低俗、侮辱或同一直播谱系。",
  "senses": [
    {
      "key": "literal",
      "meaning": "从具体中提炼属性或缺少具体形象",
      "usage_function": "学术、设计、思维表达"
    },
    {
      "key": "network",
      "meaning": "荒诞、反常规、难以按常理理解而可笑的内容/行为",
      "usage_function": "赞赏趣味、吐槽或讽刺"
    }
  ],
  "boundary_notes": [
    "喜爱抽象不等于参与所有抽象圈梗。",
    "与m112同形重合，但具体起源链尚不能从2024时间倒推。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m112

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m112",
  "name": "抽象",
  "aliases": [
    "抽象"
  ],
  "category": "事件与人物",
  "mechanism": "抽象 TV、早期土味主播，亚文化兴起",
  "period": "2024",
  "original_meaning": "哲学概念，脱离具体形象",
  "current_meaning": "网络含义：怪异、无厘头、离谱、猎奇、难以理解的整活内容",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 114
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m112",
  "reading_summary": "抽象有理论/战略非具象义，与表情包奇怪搞笑的网络评价应分开。片段支持娱乐内容的怪诞风格，不表示每次都猎奇、低俗或归属某主播圈。",
  "senses": [
    {
      "key": "m112-conceptual",
      "meaning": "脱离具体个别形象，以概念、一般性或非直接感官形式表达。",
      "usage_function": "理论、艺术分析和方案设计中的普通形容或概念。"
    },
    {
      "key": "m112-absurd",
      "meaning": "评价表现或内容怪异、无厘头、让人觉得离谱或好笑。",
      "usage_function": "调侃、赞赏另类搞笑或表示难理解，褒贬依情境，不必带低俗判断。"
    }
  ],
  "boundary_notes": [
    "丑表情包、互相斗图支持搞笑风格，但不需要观看图片来补具体图像，也不判定图像有害。",
    "喜欢抽象的有笑声线索，仍不知被喜欢对象具体是哪种形式。",
    "同名记录另待父agent读取两端后审duplicate_entry；本段不跨范围造边。",
    "抽象TV/早期主播的源流与2024未核，单词用义不证明所有使用者属于同一圈。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "网络义写为怪异、无厘头或离谱搞笑的评价，注明不必猎奇低俗；保留普通概念义。",
      "reason": "两条明确表情包例都在描述朋友逗趣，普通理论/品牌战略两例更非整活。"
    },
    {
      "field": "period",
      "proposal": "2024标原表记录，不能当首次出现年份。",
      "reason": "现用例不能证明起点，原表自身早期传播叙述亦未核。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m112:current_meaning（对应network，待另一组义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5326890463134607

```json
{
  "source_id": "5326890463134607",
  "url": "https://m.weibo.cn/detail/5326890463134607",
  "published_at": "2026-07-31T15:51:00+00:00",
  "published_date_shanghai": "2026-07-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "c0cf9da3bad88c74701e6c6b674c163830420da0f1c7e65712a6dc343cd5ab6a",
  "frozen_body_chars": 28,
  "excerpt_start": 0,
  "excerpt_end": 28,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "姐姐喜欢抽象的//@曾沛慈:哈哈哈哈哈哈哈哈哈哈哈哈哈哈",
  "id": "ctx-b6e3d3799a2a2b2e4780c269865dca65307d5ebc08aba5c838c5a11ef60ed361",
  "kind": "saved_context",
  "excerpt_sha256": "c0cf9da3bad88c74701e6c6b674c163830420da0f1c7e65712a6dc343cd5ab6a",
  "candidate_origins": [
    {
      "definition_id": "m008",
      "owner_ids": [
        "m008"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m001-m015.json",
      "packet_sha256": "b683ed6da9a79bc080cef87e3dcc047a8848eb5368e97c0ac2fc2a7e4f206c5c"
    },
    {
      "definition_id": "m112",
      "owner_ids": [
        "m112"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m008": [
    {
      "source_id": "5326890463134607",
      "reading": "网络义",
      "reason": "喜欢抽象的接大笑，支持趣味评价但具体对象缺失。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-b6e3d3799a2a2b2e4780c269865dca65307d5ebc08aba5c838c5a11ef60ed361",
      "compiler_variant_id": "reading-5e07b9c4b4ed9ed4348d95f69886a0ce58c23fb58f382ca238f7d2e0dfd38eb5"
    }
  ],
  "m112": [
    {
      "source_id": "5326890463134607",
      "reading": "网络义",
      "reason": "姐姐喜欢抽象的紧接大量笑声，语境倾向怪诞搞笑内容而非概念艺术；具体对象缺失，不补风格细节。",
      "supports_sense_keys": [
        "m112-absurd"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5326890463134607",
        "url": "https://m.weibo.cn/detail/5326890463134607",
        "published_at": "2026-07-31T15:51:00+00:00",
        "published_date_shanghai": "2026-07-31",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "c0cf9da3bad88c74701e6c6b674c163830420da0f1c7e65712a6dc343cd5ab6a",
        "frozen_body_chars": 28,
        "excerpt_start": 0,
        "excerpt_end": 28,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "c0cf9da3bad88c74701e6c6b674c163830420da0f1c7e65712a6dc343cd5ab6a",
        "matched_literal": "抽象"
      },
      "evidence_id": "ctx-b6e3d3799a2a2b2e4780c269865dca65307d5ebc08aba5c838c5a11ef60ed361",
      "compiler_variant_id": "reading-f6608e18e226fbed0c96779dbddcf4cb70a15e36c3863c153d5a93405aeb1e98"
    }
  ]
}
```

#### 显式source_id：5357676424860549

```json
{
  "source_id": "5357676424860549",
  "url": "https://m.weibo.cn/detail/5357676424860549",
  "published_at": "2026-10-24T14:44:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "61af4b66acc793cbc493c11cfc6f024b0d63d29fef667fb278451fa3df6c65a6",
  "frozen_body_chars": 55,
  "excerpt_start": 0,
  "excerpt_end": 55,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "#汪苏泷被抽象丑表情包戏耍40秒#抽象丑表情包出场的时候我笑出声，汪苏泷无奈摇头的样子特别可爱#汪苏泷演唱会#",
  "id": "ctx-c445d4d83fe89491273a206ba55080e70767a8acbd8fc883ebd839d6aa9314da",
  "kind": "saved_context",
  "excerpt_sha256": "61af4b66acc793cbc493c11cfc6f024b0d63d29fef667fb278451fa3df6c65a6",
  "candidate_origins": [
    {
      "definition_id": "m008",
      "owner_ids": [
        "m008"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m001-m015.json",
      "packet_sha256": "b683ed6da9a79bc080cef87e3dcc047a8848eb5368e97c0ac2fc2a7e4f206c5c"
    },
    {
      "definition_id": "m112",
      "owner_ids": [
        "m112"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m008": [
    {
      "source_id": "5357676424860549",
      "reading": "网络义",
      "reason": "抽象丑表情包令人笑出声。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-c445d4d83fe89491273a206ba55080e70767a8acbd8fc883ebd839d6aa9314da",
      "compiler_variant_id": "reading-ed4576462f81987e803b93bfea7f31c72ae92f4de2b2236c152bd2cc4252fbcb"
    }
  ],
  "m112": [
    {
      "source_id": "5357676424860549",
      "reading": "网络义",
      "reason": "正文说抽象丑表情包出场令人笑出声，直接把词用于逗趣的非常规表情包风格。",
      "supports_sense_keys": [
        "m112-absurd"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5357676424860549",
        "url": "https://m.weibo.cn/detail/5357676424860549",
        "published_at": "2026-10-24T14:44:00+00:00",
        "published_date_shanghai": "2026-10-24",
        "published_precision": "minute",
        "sample_source": "weibo-search/native FEEDS",
        "frozen_body_sha256": "61af4b66acc793cbc493c11cfc6f024b0d63d29fef667fb278451fa3df6c65a6",
        "frozen_body_chars": 55,
        "excerpt_start": 0,
        "excerpt_end": 55,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "61af4b66acc793cbc493c11cfc6f024b0d63d29fef667fb278451fa3df6c65a6",
        "matched_literal": "抽象"
      },
      "evidence_id": "ctx-c445d4d83fe89491273a206ba55080e70767a8acbd8fc883ebd839d6aa9314da",
      "compiler_variant_id": "reading-8af6e4ca5b52d4f7ebf4cb640088f37c3e59c94d157f7bfed5551aac8f11ed1e"
    }
  ]
}
```

#### 显式source_id：5357686046328257

```json
{
  "source_id": "5357686046328257",
  "url": "https://m.weibo.cn/detail/5357686046328257",
  "published_at": "2026-10-24T15:22:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "dfec199668b6723983c75f5f064b4006ddda91ac2e937acc5ba80e86b84a30e7",
  "frozen_body_chars": 41,
  "excerpt_start": 0,
  "excerpt_end": 41,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "期待值拉滿😍@摩登兄弟刘宇宁#2026共创之夜节目抽象剧透##刘宇宁#摩登兄弟超话",
  "id": "ctx-d829d6aa49442b39688a4c2e8ac206d662a38bbedc436af47deafcee8066d240",
  "kind": "saved_context",
  "excerpt_sha256": "dfec199668b6723983c75f5f064b4006ddda91ac2e937acc5ba80e86b84a30e7",
  "candidate_origins": [
    {
      "definition_id": "m008",
      "owner_ids": [
        "m008"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m001-m015.json",
      "packet_sha256": "b683ed6da9a79bc080cef87e3dcc047a8848eb5368e97c0ac2fc2a7e4f206c5c"
    },
    {
      "definition_id": "m112",
      "owner_ids": [
        "m112"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m008": [
    {
      "source_id": "5357686046328257",
      "reading": "网络义",
      "reason": "抽象剧透作为节目宣传趣味标签。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-d829d6aa49442b39688a4c2e8ac206d662a38bbedc436af47deafcee8066d240",
      "compiler_variant_id": "reading-8d1b63b1f398a6fc9d832e5bdb3733d074bb87fa83c9349d6ea153eb670c5c08"
    }
  ],
  "m112": [
    {
      "source_id": "5357686046328257",
      "reading": "引用讨论",
      "reason": "仅节目抽象剧透话题中出现，正文只表达期待，未说明剧透如何抽象，不单凭标签断言。",
      "supports_sense_keys": [],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5357686046328257",
        "url": "https://m.weibo.cn/detail/5357686046328257",
        "published_at": "2026-10-24T15:22:00+00:00",
        "published_date_shanghai": "2026-10-24",
        "published_precision": "minute",
        "sample_source": "weibo-search/native FEEDS",
        "frozen_body_sha256": "dfec199668b6723983c75f5f064b4006ddda91ac2e937acc5ba80e86b84a30e7",
        "frozen_body_chars": 41,
        "excerpt_start": 0,
        "excerpt_end": 41,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "dfec199668b6723983c75f5f064b4006ddda91ac2e937acc5ba80e86b84a30e7",
        "matched_literal": "抽象"
      },
      "evidence_id": "ctx-d829d6aa49442b39688a4c2e8ac206d662a38bbedc436af47deafcee8066d240",
      "compiler_variant_id": "reading-8b5017eff2ed8150e81f6539c523fe3b4c776a4a758222e6dba7b44434f05461"
    }
  ]
}
```

#### 显式source_id：5358057808986460

```json
{
  "source_id": "5358057808986460",
  "url": "https://m.weibo.cn/detail/5358057808986460",
  "published_at": "2026-10-25T15:59:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "00e3f5a418876cdd804d5b89105c778b4da21e5ce4fdc91e44ce3749a730b173",
  "frozen_body_chars": 127,
  "excerpt_start": 0,
  "excerpt_end": 127,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "黄一帅群聊记录大公开！屏幕上全是抽象表情包互相斗图，黄子弘凡在线声讨两位兄弟的高冷。大帅更是一本正经地表示自己从不用个人表情包，用的全是一诺的，损友之间的互动日常真的既真实又搞笑！#2026王者荣耀共创之夜# L爱吃蟹黄堡的堡-去黄油减脂版的微博视频 ​",
  "id": "ctx-015bd9e9029dcb5ef7ce0ce66264799a745bd246023def9775696cb6f281e9a7",
  "kind": "saved_context",
  "excerpt_sha256": "00e3f5a418876cdd804d5b89105c778b4da21e5ce4fdc91e44ce3749a730b173",
  "candidate_origins": [
    {
      "definition_id": "m008",
      "owner_ids": [
        "m008"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m001-m015.json",
      "packet_sha256": "b683ed6da9a79bc080cef87e3dcc047a8848eb5368e97c0ac2fc2a7e4f206c5c"
    },
    {
      "definition_id": "m112",
      "owner_ids": [
        "m112"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m008": [
    {
      "source_id": "5358057808986460",
      "reading": "网络义",
      "reason": "表情包斗图、损友互动被称抽象且搞笑。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-015bd9e9029dcb5ef7ce0ce66264799a745bd246023def9775696cb6f281e9a7",
      "compiler_variant_id": "reading-322db4705790e57dfb2fbf0ab768b1cde0a6d44f057dfa050de135395259622e"
    }
  ],
  "m112": [
    {
      "source_id": "5358057808986460",
      "reading": "网络义",
      "reason": "群聊用抽象表情包斗图并被形容真实搞笑，词修饰社交娱乐素材，非理论概念。",
      "supports_sense_keys": [
        "m112-absurd"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5358057808986460",
        "url": "https://m.weibo.cn/detail/5358057808986460",
        "published_at": "2026-10-25T15:59:00+00:00",
        "published_date_shanghai": "2026-10-25",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "00e3f5a418876cdd804d5b89105c778b4da21e5ce4fdc91e44ce3749a730b173",
        "frozen_body_chars": 127,
        "excerpt_start": 0,
        "excerpt_end": 127,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "00e3f5a418876cdd804d5b89105c778b4da21e5ce4fdc91e44ce3749a730b173",
        "matched_literal": "抽象"
      },
      "evidence_id": "ctx-015bd9e9029dcb5ef7ce0ce66264799a745bd246023def9775696cb6f281e9a7",
      "compiler_variant_id": "reading-b8ed23fa4cbd16ca73f89b581eabd3517359da96722c945ecc1892ecc05f1f76"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 04. m016 → m071

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m071",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "老六同词形同当前核心义重复，六个冻结候选也完全相同。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m016.name: 老六",
    "m016.current_meaning: 指出其不意、喜欢偷袭、坑人或不按常理行事的人；可责骂，也可佩服或打趣。",
    "m071.name: 老六",
    "m071.current_meaning: 爱阴人、偷袭的人"
  ],
  "source_ids": [
    "5227896286742863"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-9dff347d1d6900a04edb7eb990a2e7e49bc74aa1f81260dcd0a28562c213608e",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m016",
  "ordinal": 0
}
```

### source端原条目与原研读：m016

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m016",
  "name": "老六",
  "aliases": [
    "老六"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "游戏中的特殊玩家称呼经直播传播后泛化，具体起源解释不完全一致。",
  "period": "2024—2025年仍有相关使用报道。",
  "original_meaning": "排行第六的人；网络梗另有游戏语境来源。",
  "current_meaning": "指出其不意、喜欢偷袭、坑人或不按常理行事的人；可责骂，也可佩服或打趣。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 18
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m016",
  "reading_summary": "原表偷袭/坑人义只是老六之一。样本还包括铲铲第六名、乙游第六男主以及用户名；你个老六的揶揄语气可见，但具体偷袭行为未展示。",
  "senses": [
    {
      "key": "literal",
      "meaning": "排行/名次第六者或第六个角色",
      "usage_function": "次序称呼"
    },
    {
      "key": "network",
      "meaning": "出其不意、坑人或不按常理行事者",
      "usage_function": "责怪、玩笑或佩服"
    }
  ],
  "boundary_notes": [
    "第六男主不因让玩家生气就变成偷袭义。",
    "本轮只能确认标签用法，不能核定CS:GO首创链。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m071

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m071",
  "name": "老六",
  "aliases": [
    "老六"
  ],
  "category": "网络亚文化",
  "mechanism": "游戏/直播用语",
  "period": "2021",
  "original_meaning": "排行第六(字面)",
  "current_meaning": "爱阴人、偷袭的人",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 73
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m071",
  "reading_summary": "与m016重复老六材料。你个老六揶揄一例不证明实际偷袭，其余是第六名/第六男主或用户名，原短释义爱阴人不足以概括。",
  "senses": [
    {
      "key": "literal",
      "meaning": "排行/名次第六者或第六个角色",
      "usage_function": "次序称呼"
    },
    {
      "key": "network",
      "meaning": "出其不意、坑人或不按常理行事者",
      "usage_function": "责怪、玩笑或佩服"
    }
  ],
  "boundary_notes": [
    "第六男主不因让玩家生气就变成偷袭义。",
    "本轮只能确认标签用法，不能核定CS:GO首创链。",
    "m134你个老六是称呼句式，不依据同帖就断言共同游戏首创。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "补调侃坑人/出其不意者，保留排行和名次义区分。",
      "reason": "本组明确第六男主与金铲铲排名读法。"
    },
    {
      "field": "period",
      "proposal": "2021形成时间待核。",
      "reason": "无法由晚期样本验证起源。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5227896286742863

```json
{
  "source_id": "5227896286742863",
  "url": "https://m.weibo.cn/detail/5227896286742863",
  "published_at": "2025-10-31T11:44:00+00:00",
  "published_date_shanghai": "2025-10-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "2262f754a74d36b5dcea94e7850a8fdd627b611d174170f4675133f224eadb00",
  "frozen_body_chars": 36,
  "excerpt_start": 0,
  "excerpt_end": 36,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "(ꐦÒ‸Ó)你个老六  //@武香江_08:1029💜#陈奕恒 四永一#",
  "id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
  "kind": "saved_context",
  "excerpt_sha256": "2262f754a74d36b5dcea94e7850a8fdd627b611d174170f4675133f224eadb00",
  "candidate_origins": [
    {
      "definition_id": "m016",
      "owner_ids": [
        "m016"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m071",
      "owner_ids": [
        "m071"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    },
    {
      "definition_id": "m134",
      "owner_ids": [
        "m134"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m121-m135.json",
      "packet_sha256": "e2edb499eec68be6c7e5a83c96bf887ca2f6af700344674bcd24ebf96fa39a37"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m016": [
    {
      "source_id": "5227896286742863",
      "reading": "网络义",
      "reason": "你个老六配生气表情，指人揶揄，具体行为不明。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
      "compiler_variant_id": "reading-c0e11a7c5305dd09ba4f639d64a6a2d5e07f1845d13eb93e2b51f2b36a043d50"
    }
  ],
  "m071": [
    {
      "source_id": "5227896286742863",
      "reading": "网络义",
      "reason": "你个老六配生气表情，指人揶揄，具体行为不明。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
      "compiler_variant_id": "reading-31b7aedca384538ec7e3f1fa2cdecf806e49068d3817aad75816eeefbd8b0899"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 05. m016 → m134

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m134",
  "type": "derived_expression",
  "source_sense": "network",
  "target_sense": "catalog:m134:current_meaning（你个老六调侃称呼；待B义项键对齐）",
  "claim": "你个老六是以老六为中心构成的第二人称称呼句式，限共时构词关系；历时衍生/首创待核。",
  "rationale": "实际冻结首例直接出现你个老六；添加你个称呼框架不会改变该用例称人的核心。m134也记录同一完整句式。不能由此证明何主播或哪年从m016演变。",
  "counterexample_or_limit": "第六男主/第六名老六不自动进入该调侃句式；游戏首创与传播方向未验证。",
  "confidence": "medium",
  "catalog_basis": [
    "m016.current_meaning: 指出其不意、喜欢偷袭、坑人或不按常理行事的人；可责骂，也可佩服或打趣。",
    "m134.current_meaning: 形容某个人风格奇特、阴险、不按套路、让人觉得可笑或无语，常带调侃意味。"
  ],
  "source_ids": [
    "5227896286742863"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-0fa38500cc63b3b9abc514ccb5992b58f4b467aa3251c6db737856511e469308",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m016",
  "ordinal": 1
}
```

### source端原条目与原研读：m016

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m016",
  "name": "老六",
  "aliases": [
    "老六"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "游戏中的特殊玩家称呼经直播传播后泛化，具体起源解释不完全一致。",
  "period": "2024—2025年仍有相关使用报道。",
  "original_meaning": "排行第六的人；网络梗另有游戏语境来源。",
  "current_meaning": "指出其不意、喜欢偷袭、坑人或不按常理行事的人；可责骂，也可佩服或打趣。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 18
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m016",
  "reading_summary": "原表偷袭/坑人义只是老六之一。样本还包括铲铲第六名、乙游第六男主以及用户名；你个老六的揶揄语气可见，但具体偷袭行为未展示。",
  "senses": [
    {
      "key": "literal",
      "meaning": "排行/名次第六者或第六个角色",
      "usage_function": "次序称呼"
    },
    {
      "key": "network",
      "meaning": "出其不意、坑人或不按常理行事者",
      "usage_function": "责怪、玩笑或佩服"
    }
  ],
  "boundary_notes": [
    "第六男主不因让玩家生气就变成偷袭义。",
    "本轮只能确认标签用法，不能核定CS:GO首创链。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m134

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m134",
  "name": "你个老六",
  "aliases": [
    "你个老六"
  ],
  "category": "事件与人物",
  "mechanism": "源自《CS:GO》等FPS游戏，指游离团队、不按常规打法的玩家；游戏主播把\"你这个老六\"当口头禅，使其进入日常网络语言。",
  "period": "约2020年前后",
  "original_meaning": "游戏术语，指不按团队常规配合、自由行动的第六人。",
  "current_meaning": "形容某个人风格奇特、阴险、不按套路、让人觉得可笑或无语，常带调侃意味。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 136
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m134",
  "reading_summary": "六条均为同一个生气颜文字加你个老六模板，周边只换日期/艺人标签。可识别调侃称呼，却没有任何偷袭、坑队友或阴险行为内容，不能把模板六次当六个不同语义场景。",
  "senses": [
    {
      "key": "address",
      "meaning": "以你个老六作带佯怒或调侃语气的称呼句式",
      "usage_function": "玩笑埋怨、模板化评论"
    },
    {
      "key": "specific_gamer",
      "meaning": "原表声称称非常规行动、伏击或不配合的玩家",
      "usage_function": "游戏评价；本包未直接证实"
    }
  ],
  "boundary_notes": [
    "颜文字可以是表演性生气，不证明实际愤怒或被称者阴险。",
    "m016老六包含排名、角色排行等本义，本句式不能和其全义直接合并。",
    "该包第六项日期排序看似不按源ID顺序，但依原包顺序读取/绑定，不自行丢弃或改序。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "保留调侃称呼构式，阴险等特征改为部分语境指控，不是命中即可认定。",
      "reason": "本组六条没有被评行为，只有固定表情模板。"
    },
    {
      "field": "original_meaning",
      "proposal": "原表第六人游戏解释与整句你个老六称呼句法分开，并标来源待核。",
      "reason": "六条并非游戏描述，不能验证具体FPS定位。"
    },
    {
      "field": "mechanism",
      "proposal": "CS:GO及主播首创、约2020扩散均待核。",
      "reason": "模板复用只证明晚期使用，不证明历史方向。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m134:current_meaning（你个老六调侃称呼；待B义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5227896286742863

```json
{
  "source_id": "5227896286742863",
  "url": "https://m.weibo.cn/detail/5227896286742863",
  "published_at": "2025-10-31T11:44:00+00:00",
  "published_date_shanghai": "2025-10-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "2262f754a74d36b5dcea94e7850a8fdd627b611d174170f4675133f224eadb00",
  "frozen_body_chars": 36,
  "excerpt_start": 0,
  "excerpt_end": 36,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "(ꐦÒ‸Ó)你个老六  //@武香江_08:1029💜#陈奕恒 四永一#",
  "id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
  "kind": "saved_context",
  "excerpt_sha256": "2262f754a74d36b5dcea94e7850a8fdd627b611d174170f4675133f224eadb00",
  "candidate_origins": [
    {
      "definition_id": "m016",
      "owner_ids": [
        "m016"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m071",
      "owner_ids": [
        "m071"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    },
    {
      "definition_id": "m134",
      "owner_ids": [
        "m134"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m121-m135.json",
      "packet_sha256": "e2edb499eec68be6c7e5a83c96bf887ca2f6af700344674bcd24ebf96fa39a37"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m016": [
    {
      "source_id": "5227896286742863",
      "reading": "网络义",
      "reason": "你个老六配生气表情，指人揶揄，具体行为不明。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
      "compiler_variant_id": "reading-c0e11a7c5305dd09ba4f639d64a6a2d5e07f1845d13eb93e2b51f2b36a043d50"
    }
  ],
  "m134": [
    {
      "source_id": "5227896286742863",
      "reading": "网络义",
      "reason": "生气颜文字加你个老六转发陈奕恒日期帖，为揶揄模板；被评行为未见。",
      "supports_sense_keys": [
        "address"
      ],
      "evidence_id": "ctx-a5ad5b7d0ab00ef18fef6745b7941f92aa257e6cb2db322f64f929212e8c06ef",
      "compiler_variant_id": "reading-8442af621a6580e0ac0e9a5a7630977c3fa947caf984a2bd2184c0794792a828"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 06. m018 → m051

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m051",
  "type": "near_meaning",
  "source_sense": "affectionate",
  "target_sense": "affectionate",
  "claim": "在赞美漂亮可爱的对象时，公主和小仙女能充当相近亲昵称号。",
  "rationale": "样本原有公主来的怎么这么美及小仙女来的好明媚；替换测试（构造）：好漂亮，公主来的／好漂亮，小仙女来的，均表达亲昵夸美。",
  "counterexample_or_limit": "真实皇族公主不是神话仙女；公主特权反讽和小仙女性别攻击不据此等同，受宠也不总等于美。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "medium",
  "catalog_basis": [
    "m018.current_meaning: 可表达宠爱、礼貌和鼓励；也可讽刺娇气、特权感强、要求别人迁就的人。",
    "m051.current_meaning: 贬指被认为自私、双标、索取无度且特权意识强的女性；网络骂战中常被泛化用于无差别攻击女性群体。"
  ],
  "source_ids": [
    "5282680992171351",
    "5282675071911903"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-9d40da99db6461ad47ec28ed8c8f9c6026a689a043739cfb2f76890034039709",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m018",
  "ordinal": 0
}
```

### source端原条目与原研读：m018

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m018",
  "name": "公主",
  "aliases": [
    "公主"
  ],
  "category": "身份与群体标签",
  "mechanism": "身份称谓被用于亲昵称呼、服务话术和反讽，产生不同评价方向。",
  "period": "“公主，请××”于2023年广泛传播；讽刺娇气的用法更早已有。",
  "original_meaning": "君主女儿等女性皇族的封号。",
  "current_meaning": "可表达宠爱、礼貌和鼓励；也可讽刺娇气、特权感强、要求别人迁就的人。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 20
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m018",
  "reading_summary": "皇家封号与受宠、美丽者的亲昵称谓有区别；本轮支持夸美和被朋友宠爱，不支持娇气特权反讽。菲菲公主、尚公主还应按具体作品识别。",
  "senses": [
    {
      "key": "literal",
      "meaning": "女性皇族封号及相关作品角色称名",
      "usage_function": "身份、作品指称"
    },
    {
      "key": "affectionate",
      "meaning": "被宠爱、美丽或值得好好对待的人",
      "usage_function": "亲昵、祝福、鼓励"
    },
    {
      "key": "negative",
      "meaning": "讽刺要求特权、要别人迁就者",
      "usage_function": "反讽评价，本轮未核实"
    }
  ],
  "boundary_notes": [
    "公主裙及用户名不等于公主标签。",
    "不能与娇妻/小仙女整体等价，受宠和婚恋依附不是同一特征。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "affectionate",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m051

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m051",
  "name": "小仙女",
  "aliases": [
    "小仙女"
  ],
  "category": "身份与群体标签",
  "mechanism": "将原本美好的神话形象反讽化，结合性别议题转化为群体贬损标签。",
  "period": "2017年前后曾作为自称走红；2021年后贬义化用法集中爆发。",
  "original_meaning": "神话传说中年轻美丽的仙女；早期常用于夸赞女孩可爱。",
  "current_meaning": "贬指被认为自私、双标、索取无度且特权意识强的女性；网络骂战中常被泛化用于无差别攻击女性群体。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 53
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m051",
  "reading_summary": "小仙女既保留美丽可爱的亲昵义，也在部分语境反讽。本轮两个明确赞美女性例，多个用户名，不能接受原表把网络现义只写群体羞辱。",
  "senses": [
    {
      "key": "literal",
      "meaning": "神话中年轻仙女及其角色称名",
      "usage_function": "文艺指称"
    },
    {
      "key": "affectionate",
      "meaning": "美丽、可爱、受喜爱的人",
      "usage_function": "夸赞、亲昵自称/他称"
    },
    {
      "key": "negative",
      "meaning": "反讽被认为自私、双标或索取特权的人",
      "usage_function": "性别化贬评，本组无充分具体例"
    }
  ],
  "boundary_notes": [
    "小仙女昵称不自动携带负面词义。",
    "小仙女与公主的正向称美可局部近似，现实神话身份和特权反讽不全等。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "加入仍在使用的正向亲昵称谓，不把贬义当唯一网络义。",
      "reason": "好明媚、美人配鲜花及亲昵称号清单均为反例。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "affectionate",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5282680992171351

```json
{
  "source_id": "5282680992171351",
  "url": "https://m.weibo.cn/detail/5282680992171351",
  "published_at": "2026-03-31T15:59:00+00:00",
  "published_date_shanghai": "2026-03-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "9f5d1c24fe0f5cbd29a5b3cdde25a061c1dabd16e0d42128f23c862984fe39e5",
  "frozen_body_chars": 16,
  "excerpt_start": 0,
  "excerpt_end": 16,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "啊啊啊啊啊，公主来的，怎么这么美",
  "id": "ctx-13994b3ac6a0588b79e7ed052dad2206870c5aed14393756a019d6bd79090dac",
  "kind": "saved_context",
  "excerpt_sha256": "9f5d1c24fe0f5cbd29a5b3cdde25a061c1dabd16e0d42128f23c862984fe39e5",
  "candidate_origins": [
    {
      "definition_id": "m018",
      "owner_ids": [
        "m018"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m018": [
    {
      "source_id": "5282680992171351",
      "reading": "网络义",
      "reason": "公主来的与怎么这么美，亲昵夸赞。",
      "supports_sense_keys": [
        "affectionate"
      ],
      "evidence_id": "ctx-13994b3ac6a0588b79e7ed052dad2206870c5aed14393756a019d6bd79090dac",
      "compiler_variant_id": "reading-97447120888a5b971701c7a9af4af551e97b5b5e55aabfcd6c52891806aaf54f"
    }
  ],
  "m051": []
}
```

#### 显式source_id：5282675071911903

```json
{
  "source_id": "5282675071911903",
  "url": "https://m.weibo.cn/detail/5282675071911903",
  "published_at": "2026-03-31T15:35:00+00:00",
  "published_date_shanghai": "2026-03-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "9ad984b219b99f383634099b7fed64f6e12181e08f300a83a351702e36a06627",
  "frozen_body_chars": 80,
  "excerpt_start": 0,
  "excerpt_end": 80,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "好明媚//@niuniu有点懒:小仙女来的🧚‍♀️//@L_妹妹:美人配鲜花🌷//@oyuuuuune:春天太美好了💗🤲 //@来杯冰美适:香迷糊了………………",
  "id": "ctx-9c4565d831367f1b43b2eb7e83e8b62088e77fe5ceec0831c4ae909f75164142",
  "kind": "saved_context",
  "excerpt_sha256": "9ad984b219b99f383634099b7fed64f6e12181e08f300a83a351702e36a06627",
  "candidate_origins": [
    {
      "definition_id": "m051",
      "owner_ids": [
        "m051"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m046-m060.json",
      "packet_sha256": "b7028b79c34fbf4ba0edeb04df592e790c2d5a878621a38b1d5b527951e61102"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m018": [],
  "m051": [
    {
      "source_id": "5282675071911903",
      "reading": "网络义",
      "reason": "好明媚、美人配鲜花、小仙女来的，明确夸美。",
      "supports_sense_keys": [
        "affectionate"
      ],
      "evidence_id": "ctx-9c4565d831367f1b43b2eb7e83e8b62088e77fe5ceec0831c4ae909f75164142",
      "compiler_variant_id": "reading-be7d77b13aeadcfd04f4c86d2489236f06830cc288d94485b58f18c23dd62ac0"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 07. m019 → m031

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m031",
  "type": "near_meaning",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "在发帖人把他人的回应归因为不满或恼怒的限定语境，破防了和急了可承担相近讥讽；不预设争论胜负。",
  "rationale": "替换测试（AI构造，非原帖）：对此他破防了／对此他急了。m031作者将拉黑归因为没中圈套而急，m019作者对粉丝不满用破防作讥评；证据只表明发帖人的情绪归因，不证明对象实际情绪或争论失败。局部可替换性是待审语义假设。",
  "counterexample_or_limit": "赶截止日期急了不一定破防；感动破防不等于争论急眼，不能合并普通情绪义。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "medium",
  "catalog_basis": [
    "m019.current_meaning: 可表示感动、伤心或心理受冲击；“这就破防了”可嘲讽对方脆弱、恼怒。",
    "m031.current_meaning: 争论中用于嘲讽对方被戳中痛处而恼羞成怒（常作“他急了”）；常作为拒绝讲理、单方面激怒对方的万能堵嘴话术。"
  ],
  "source_ids": [
    "5326891721688862",
    "5357689627476303",
    "5282676849772929"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-b53a96e29cf150818bab7455f1ac6d15f6cc53f301be1829ecbab24708bb063c",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m019",
  "ordinal": 0
}
```

### source端原条目与原研读：m019

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m019",
  "name": "破防",
  "aliases": [
    "破防"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "将防御被突破映射到心理防线被突破。",
  "period": "2021年进入年度流行语榜单。",
  "original_meaning": "突破防御；游戏中指防御被攻破。",
  "current_meaning": "可表示感动、伤心或心理受冲击；“这就破防了”可嘲讽对方脆弱、恼怒。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 21
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m019",
  "reading_summary": "心理防线被突破既可感动难过，也可气急败坏。样本有追星情绪、自嘲套房谐梗及对粉丝的挑衅，不可全解释为作者攻击。",
  "senses": [
    {
      "key": "literal",
      "meaning": "防御被攻破",
      "usage_function": "游戏/军事状态"
    },
    {
      "key": "emotional",
      "meaning": "心理防线被触动，感动、悲伤或难承受",
      "usage_function": "自述情感冲击"
    },
    {
      "key": "network",
      "meaning": "认为对方因争论/刺激而恼怒失态",
      "usage_function": "挑衅、嘲笑反应"
    }
  ],
  "boundary_notes": [
    "感动破防不等于红温或急了。",
    "昵称出现不是该帖发生破防。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m031

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m031",
  "name": "急了",
  "aliases": [
    "急了"
  ],
  "category": "网络亚文化",
  "mechanism": "将对方的一切反驳归结为“情绪失控”，以此规避逻辑讨论并宣告精神胜利。",
  "period": "起源待核实；2021年后在游戏与论坛骂战中高频出现。",
  "original_meaning": "汉字本义为焦急、急躁，描述正常的情绪状态。",
  "current_meaning": "争论中用于嘲讽对方被戳中痛处而恼羞成怒（常作“他急了”）；常作为拒绝讲理、单方面激怒对方的万能堵嘴话术。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 33
  },
  "editor": "刘峻玮",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m031",
  "reading_summary": "焦急的常规情绪与他急了的争论话术可重叠。样本一例明确把拉黑归为圈套落空恼怒，另有作业、招聘焦急及叙事惹急。",
  "senses": [
    {
      "key": "literal",
      "meaning": "开始焦急、急躁或被惹恼",
      "usage_function": "日常情绪描述"
    },
    {
      "key": "network",
      "meaning": "断言对方因被戳中/失败而情绪失控",
      "usage_function": "讥讽反应或争论封堵"
    }
  ],
  "boundary_notes": [
    "用了急了不必是在拒绝讲理；需有对抗归因。",
    "第三人称描述愤怒可以有讽意，但不都为固定梗。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "把万能堵嘴话术改为可能的语用功能，保留普通情绪义。",
      "reason": "本组多条是工作/作业/剧情的正常焦急描述。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5326891721688862

```json
{
  "source_id": "5326891721688862",
  "url": "https://m.weibo.cn/detail/5326891721688862",
  "published_at": "2026-07-31T15:56:00+00:00",
  "published_date_shanghai": "2026-07-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "e1bcf4e546f8f3dfa4eae9f346af403eb6d1d39f801e57a65f5e67c2a0c7d1ba",
  "frozen_body_chars": 18,
  "excerpt_start": 0,
  "excerpt_end": 18,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "小孩糖你们又咋了啥事破防成这样啊 ​",
  "id": "ctx-0f0ecd18fe4dd49c4e9a0b6c2a98c2781eae281025c9f5ce8cc991ef3ae6fcd5",
  "kind": "saved_context",
  "excerpt_sha256": "e1bcf4e546f8f3dfa4eae9f346af403eb6d1d39f801e57a65f5e67c2a0c7d1ba",
  "candidate_origins": [
    {
      "definition_id": "m019",
      "owner_ids": [
        "m019"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m019": [
    {
      "source_id": "5326891721688862",
      "reading": "网络义",
      "reason": "问别的粉丝因何破防，是嘲讽式评价反应。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-0f0ecd18fe4dd49c4e9a0b6c2a98c2781eae281025c9f5ce8cc991ef3ae6fcd5",
      "compiler_variant_id": "reading-e1686ee0516a5210d950bcbecb1f1950aa833a9baf59ad4155e74691663db3e6"
    }
  ],
  "m031": []
}
```

#### 显式source_id：5357689627476303

```json
{
  "source_id": "5357689627476303",
  "url": "https://m.weibo.cn/detail/5357689627476303",
  "published_at": "2026-10-24T15:36:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "a48febc2e56c3751a3a5515d849490a237defc7193116fe3bec663c4a7630618",
  "frozen_body_chars": 37,
  "excerpt_start": 0,
  "excerpt_end": 37,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "9//@映玥航行:奇文99💙💗奇文好好磕啊💙💗唯粉姐姐破防的样子好美啊💙💗",
  "id": "ctx-d75977b8f6f378b6ec667ccf628929c13ab0e25d031802a63f21d72a171cd9f5",
  "kind": "saved_context",
  "excerpt_sha256": "a48febc2e56c3751a3a5515d849490a237defc7193116fe3bec663c4a7630618",
  "candidate_origins": [
    {
      "definition_id": "m019",
      "owner_ids": [
        "m019"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m019": [
    {
      "source_id": "5357689627476303",
      "reading": "网络义",
      "reason": "夸唯粉姐姐破防的样子美，明显反讽。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-d75977b8f6f378b6ec667ccf628929c13ab0e25d031802a63f21d72a171cd9f5",
      "compiler_variant_id": "reading-cdf3ff27e5ba22e4d95aee6cb9aeb7a0c30bfe790adc543051d2641b06970704"
    }
  ],
  "m031": []
}
```

#### 显式source_id：5282676849772929

```json
{
  "source_id": "5282676849772929",
  "url": "https://m.weibo.cn/detail/5282676849772929",
  "published_at": "2026-03-31T15:42:00+00:00",
  "published_date_shanghai": "2026-03-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "28661a1554bf9c2bdba222f4283b7fe131bbaaa9d67659874a241c06d1b71dcf",
  "frozen_body_chars": 103,
  "excerpt_start": 0,
  "excerpt_end": 103,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "在小红书上为男的“解决问题”被拉黑了。我猜理由是没中他圈套急了。跟我装受害者演苦情戏没演成还一直暗示自己长得好看。实则长发男都长他那样。bro有一丢丢姿色别真拿自己当碟子菜了。你连盘花生嘣豆儿都算不上哈 ​",
  "id": "ctx-45a5158c0e84389187e4083e4dc6922ec449a340c0a18ba0308095d2c64932d9",
  "kind": "saved_context",
  "excerpt_sha256": "28661a1554bf9c2bdba222f4283b7fe131bbaaa9d67659874a241c06d1b71dcf",
  "candidate_origins": [
    {
      "definition_id": "m031",
      "owner_ids": [
        "m031"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m031-m045.json",
      "packet_sha256": "94b86771eba0c5b11e6821584181683c335e25445c7a225834783b9f2befeaee"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m019": [],
  "m031": [
    {
      "source_id": "5282676849772929",
      "reading": "网络义",
      "reason": "把被拉黑解释为对方圈套未中急了，带胜负归因。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-45a5158c0e84389187e4083e4dc6922ec449a340c0a18ba0308095d2c64932d9",
      "compiler_variant_id": "reading-547e7e37ce93d616af5a1effc8908a1ad5118520779057d11d1efe4e80310448"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 08. m023 → m068

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m068",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "绿茶的表里不一标签重复，细节和性别范围并不都已核。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m023.name: 绿茶",
    "m023.current_meaning: 指被认为表面清纯、实际善于算计或操纵关系的人，常针对女性；喝茶语境仍正常。",
    "m068.name: 绿茶",
    "m068.current_meaning: 表面清纯、实有心机的女性"
  ],
  "source_ids": [
    "5358057815280578"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-e535eed210265b8c624c97ed40865f567d7f40a94a85f1b55155c2fa81893a89",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m023",
  "ordinal": 0
}
```

### source端原条目与原研读：m023

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m023",
  "name": "绿茶",
  "aliases": [
    "绿茶"
  ],
  "category": "谐音与缩写",
  "mechanism": "以茶的清新形象与被指控的心机形成反差，常为更长贬称的缩略。",
  "period": "2021年已有贬损用法报道；准确起源待核实。",
  "original_meaning": "一类茶及其饮品。",
  "current_meaning": "指被认为表面清纯、实际善于算计或操纵关系的人，常针对女性；喝茶语境仍正常。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 25
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m023",
  "reading_summary": "茶类名称与表面纯真实则算计的标签分开。本组大量仅小说名/用户名，只有被绿茶坑了明确用来指人；不能推该人事实有心机或性别确定。",
  "senses": [
    {
      "key": "literal",
      "meaning": "绿茶茶类及饮品",
      "usage_function": "食品称名"
    },
    {
      "key": "network",
      "meaning": "被认为表面纯真而善于算计、操控关系者",
      "usage_function": "人设标签、指责或玩笑"
    }
  ],
  "boundary_notes": [
    "书名带绿茶可借人设营销，不等于文本已展示所有特征。",
    "用户名绿茶发言大赏不是当前发言自承心机。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m068

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m068",
  "name": "绿茶",
  "aliases": [
    "绿茶"
  ],
  "category": "网络亚文化",
  "mechanism": "绿茶婊一词流行",
  "period": "2013后",
  "original_meaning": "一种茶叶",
  "current_meaning": "表面清纯、实有心机的女性",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 70
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m068",
  "reading_summary": "与m023重复绿茶条及完全相同的六个候选。贬人表里不一的用法可见，但真实饮品/用户名应排除，网络标签不应只限定女性，2013后未独立核实。",
  "senses": [
    {
      "key": "literal",
      "meaning": "绿茶茶类及饮品",
      "usage_function": "食品称名"
    },
    {
      "key": "network",
      "meaning": "被认为表面纯真而善于算计、操控关系者",
      "usage_function": "人设标签、指责或玩笑"
    }
  ],
  "boundary_notes": [
    "书名带绿茶可借人设营销，不等于文本已展示所有特征。",
    "用户名绿茶发言大赏不是当前发言自承心机。",
    "同源小说/账户例不因重复条目而成为更多独立证据。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "将女性改为常指女性但也可用于他者的评价标签，区分指控与事实。",
      "reason": "本组被绿茶坑了并未明确性别，原表m023也给较宽定义。"
    },
    {
      "field": "period",
      "proposal": "2013后注明尚待独立历史资料核验。",
      "reason": "本组候选不是起源材料。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5358057815280578

```json
{
  "source_id": "5358057815280578",
  "url": "https://m.weibo.cn/detail/5358057815280578",
  "published_at": "2026-10-25T15:59:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "a039a14aa777dd8b24eb9e086ebd5a174c431a87725ab73d3d66b7ffcd2c5d80",
  "frozen_body_chars": 54,
  "excerpt_start": 0,
  "excerpt_end": 54,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "睡了一天 看了尚公主 做了美甲 跟爸妈大哭一场 又被绿茶坑了battle一小时下周坚持吧 掰着指头倒计时 ​",
  "id": "ctx-683125408e781a6be43f8dc785c44cfb930e6b315cca2bb55f789a038b9e586a",
  "kind": "saved_context",
  "excerpt_sha256": "a039a14aa777dd8b24eb9e086ebd5a174c431a87725ab73d3d66b7ffcd2c5d80",
  "candidate_origins": [
    {
      "definition_id": "m023",
      "owner_ids": [
        "m023"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m068",
      "owner_ids": [
        "m068"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m023": [
    {
      "source_id": "5358057815280578",
      "reading": "网络义",
      "reason": "又被绿茶坑了把某人贴为心机标签；未证其事实。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-683125408e781a6be43f8dc785c44cfb930e6b315cca2bb55f789a038b9e586a",
      "compiler_variant_id": "reading-2f8dc57ef08d71ebb0d62f9cbc4d13d9fdde37b311ba44d190c4f422af156432"
    }
  ],
  "m068": [
    {
      "source_id": "5358057815280578",
      "reading": "网络义",
      "reason": "又被绿茶坑了把某人贴为心机标签；未证其事实。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-683125408e781a6be43f8dc785c44cfb930e6b315cca2bb55f789a038b9e586a",
      "compiler_variant_id": "reading-d29f829367bf3152b1281fb258ad6ba450d9fce79c8211021eb834170a4ed121"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 09. m023 → m024

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m024",
  "type": "near_meaning",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "在指控表面无辜却暗中算计的情境，绿茶与白莲花的人设评价局部可替换。",
  "rationale": "替换测试（构造）：她当面装无辜、背后设计坑我，真是绿茶／白莲花。被绿茶坑了与塑纯洁白莲花的用例提供心机和伪装无辜的指控框架；不根据植物类别连边。",
  "counterexample_or_limit": "绿茶可特别侧重关系操控；白莲花可侧重道德清白人设。纯真、花茶、作品名不互换，也不证明被评者真有这些行为。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "medium",
  "catalog_basis": [
    "m023.current_meaning: 指被认为表面清纯、实际善于算计或操纵关系的人，常针对女性；喝茶语境仍正常。",
    "m024.current_meaning: 讽刺假装无辜、清高、善良的人；部分语境指过度理想化、善良得不合现实的人。"
  ],
  "source_ids": [
    "5358057815280578",
    "5358056617803777"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-259484a9ff0fb7a70ba81253714c230386e94754ca7efd7acdf71a9cc278ff91",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m023",
  "ordinal": 1
}
```

### source端原条目与原研读：m023

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m023",
  "name": "绿茶",
  "aliases": [
    "绿茶"
  ],
  "category": "谐音与缩写",
  "mechanism": "以茶的清新形象与被指控的心机形成反差，常为更长贬称的缩略。",
  "period": "2021年已有贬损用法报道；准确起源待核实。",
  "original_meaning": "一类茶及其饮品。",
  "current_meaning": "指被认为表面清纯、实际善于算计或操纵关系的人，常针对女性；喝茶语境仍正常。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 25
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m023",
  "reading_summary": "茶类名称与表面纯真实则算计的标签分开。本组大量仅小说名/用户名，只有被绿茶坑了明确用来指人；不能推该人事实有心机或性别确定。",
  "senses": [
    {
      "key": "literal",
      "meaning": "绿茶茶类及饮品",
      "usage_function": "食品称名"
    },
    {
      "key": "network",
      "meaning": "被认为表面纯真而善于算计、操控关系者",
      "usage_function": "人设标签、指责或玩笑"
    }
  ],
  "boundary_notes": [
    "书名带绿茶可借人设营销，不等于文本已展示所有特征。",
    "用户名绿茶发言大赏不是当前发言自承心机。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m024

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m024",
  "name": "白莲花",
  "aliases": [
    "白莲花"
  ],
  "category": "网络亚文化",
  "mechanism": "将纯洁象征反转为“表面纯洁、实际虚伪”，最初出处说法不一。",
  "period": "2021年以前已形成网络贬义；首次出处待核实。",
  "original_meaning": "白色莲花，也有纯洁、高洁的文化象征。",
  "current_meaning": "讽刺假装无辜、清高、善良的人；部分语境指过度理想化、善良得不合现实的人。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 26
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m024",
  "reading_summary": "白色莲花的纯洁象征可反转为伪装无辜；样本澄清视频把自己塑成白莲花支持此义，另有书名、剧名和用户名。",
  "senses": [
    {
      "key": "literal",
      "meaning": "白色莲花及纯洁象征；相关专名",
      "usage_function": "花卉、文化或作品称名"
    },
    {
      "key": "network",
      "meaning": "被评价装无辜、假纯洁或虚伪善良者",
      "usage_function": "揭伪式讽刺、人设称谓"
    }
  ],
  "boundary_notes": [
    "真正善良与伪装善良不等价；原表过度善良子义尚未在本组核实。",
    "白莲花度假村为作品名，不证明任何人物是贬称对象。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5358057815280578

```json
{
  "source_id": "5358057815280578",
  "url": "https://m.weibo.cn/detail/5358057815280578",
  "published_at": "2026-10-25T15:59:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "a039a14aa777dd8b24eb9e086ebd5a174c431a87725ab73d3d66b7ffcd2c5d80",
  "frozen_body_chars": 54,
  "excerpt_start": 0,
  "excerpt_end": 54,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "睡了一天 看了尚公主 做了美甲 跟爸妈大哭一场 又被绿茶坑了battle一小时下周坚持吧 掰着指头倒计时 ​",
  "id": "ctx-683125408e781a6be43f8dc785c44cfb930e6b315cca2bb55f789a038b9e586a",
  "kind": "saved_context",
  "excerpt_sha256": "a039a14aa777dd8b24eb9e086ebd5a174c431a87725ab73d3d66b7ffcd2c5d80",
  "candidate_origins": [
    {
      "definition_id": "m023",
      "owner_ids": [
        "m023"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m068",
      "owner_ids": [
        "m068"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m023": [
    {
      "source_id": "5358057815280578",
      "reading": "网络义",
      "reason": "又被绿茶坑了把某人贴为心机标签；未证其事实。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-683125408e781a6be43f8dc785c44cfb930e6b315cca2bb55f789a038b9e586a",
      "compiler_variant_id": "reading-2f8dc57ef08d71ebb0d62f9cbc4d13d9fdde37b311ba44d190c4f422af156432"
    }
  ],
  "m024": []
}
```

#### 显式source_id：5358056617803777

```json
{
  "source_id": "5358056617803777",
  "url": "https://m.weibo.cn/detail/5358056617803777",
  "published_at": "2026-10-25T15:55:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "203d4619f28541e53862d194c28a82121ff68b05aff79a25edede4cd51289b7a",
  "frozen_body_chars": 284,
  "excerpt_start": 0,
  "excerpt_end": 284,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "zwz的“澄清”视频（他现在已经删了）太不要脸了果然是洗白高手短短几句话就避重就轻把自己塑造成白莲花最后还说别人是水军 开始洗粉了这么说吧 如果他账号定位是导购 那没毛病但问题是你现在说的话是对网友说的 不是对一个两个客户说的线下对单个客户 你可以瞎吹 你可以不负责任的乱说 没有人会找你追责 也很难追责 4S店的销售和售后就是例子但现在你说的话上网了 网上不全是你的客户 而且网络上还有专业人士业内人士你说的话如果经不起这些人的考验 他们轻而易举就能反驳你 让你翻车你如果还想继续做所有人的导购 就赶紧道歉认错 解释清楚但如果你想维护面子 那就像现在这样 提纯粉丝吧",
  "id": "ctx-8e6f035057f280188b44ae98dd9d61676bb1b53cc7c2e6d83bf3cda80d370d34",
  "kind": "saved_context",
  "excerpt_sha256": "203d4619f28541e53862d194c28a82121ff68b05aff79a25edede4cd51289b7a",
  "candidate_origins": [
    {
      "definition_id": "m024",
      "owner_ids": [
        "m024"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m069",
      "owner_ids": [
        "m069"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m023": [],
  "m024": [
    {
      "source_id": "5358056617803777",
      "reading": "网络义",
      "reason": "批澄清视频避重就轻塑造纯洁无辜形象。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-8e6f035057f280188b44ae98dd9d61676bb1b53cc7c2e6d83bf3cda80d370d34",
      "compiler_variant_id": "reading-f1999f4c73d2dfc7db88a03c9e30701137fb617e2c0db995a009c6b3ec1b811f"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 10. m024 → m069

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m069",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "白莲花假纯洁义重复，两个条目正文证据相同。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m024.name: 白莲花",
    "m024.current_meaning: 讽刺假装无辜、清高、善良的人；部分语境指过度理想化、善良得不合现实的人。",
    "m069.name: 白莲花",
    "m069.current_meaning: 表面纯洁、实则虚伪的人"
  ],
  "source_ids": [
    "5358056617803777"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-8e6c5b7d0111d239ecc09213dcccfb2e23d6e79b34471ff3973342f9b8da53c9",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m024",
  "ordinal": 0
}
```

### source端原条目与原研读：m024

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m024",
  "name": "白莲花",
  "aliases": [
    "白莲花"
  ],
  "category": "网络亚文化",
  "mechanism": "将纯洁象征反转为“表面纯洁、实际虚伪”，最初出处说法不一。",
  "period": "2021年以前已形成网络贬义；首次出处待核实。",
  "original_meaning": "白色莲花，也有纯洁、高洁的文化象征。",
  "current_meaning": "讽刺假装无辜、清高、善良的人；部分语境指过度理想化、善良得不合现实的人。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 26
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m024",
  "reading_summary": "白色莲花的纯洁象征可反转为伪装无辜；样本澄清视频把自己塑成白莲花支持此义，另有书名、剧名和用户名。",
  "senses": [
    {
      "key": "literal",
      "meaning": "白色莲花及纯洁象征；相关专名",
      "usage_function": "花卉、文化或作品称名"
    },
    {
      "key": "network",
      "meaning": "被评价装无辜、假纯洁或虚伪善良者",
      "usage_function": "揭伪式讽刺、人设称谓"
    }
  ],
  "boundary_notes": [
    "真正善良与伪装善良不等价；原表过度善良子义尚未在本组核实。",
    "白莲花度假村为作品名，不证明任何人物是贬称对象。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m069

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m069",
  "name": "白莲花",
  "aliases": [
    "白莲花"
  ],
  "category": "反讽与评价",
  "mechanism": "网络讽刺\"出淤泥而不染\"的假纯洁",
  "period": "2015后",
  "original_meaning": "一种花",
  "current_meaning": "表面纯洁、实则虚伪的人",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 71
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m069",
  "reading_summary": "与m024重复白莲花资料及同一六例；澄清视频避重就轻是清楚的假无辜义，作品名和用户名则不能作攻击用法。2015后只是待核表述。",
  "senses": [
    {
      "key": "literal",
      "meaning": "白色莲花及纯洁象征；相关专名",
      "usage_function": "花卉、文化或作品称名"
    },
    {
      "key": "network",
      "meaning": "被评价装无辜、假纯洁或虚伪善良者",
      "usage_function": "揭伪式讽刺、人设称谓"
    }
  ],
  "boundary_notes": [
    "真正善良与伪装善良不等价；原表过度善良子义尚未在本组核实。",
    "白莲花度假村为作品名，不证明任何人物是贬称对象。",
    "与圣母不作全义等价：假无辜未必滥同情，真善良未必虚伪。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "period",
      "proposal": "2015后改注明待核。",
      "reason": "无起源/首次流行证据。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5358056617803777

```json
{
  "source_id": "5358056617803777",
  "url": "https://m.weibo.cn/detail/5358056617803777",
  "published_at": "2026-10-25T15:55:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "203d4619f28541e53862d194c28a82121ff68b05aff79a25edede4cd51289b7a",
  "frozen_body_chars": 284,
  "excerpt_start": 0,
  "excerpt_end": 284,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "zwz的“澄清”视频（他现在已经删了）太不要脸了果然是洗白高手短短几句话就避重就轻把自己塑造成白莲花最后还说别人是水军 开始洗粉了这么说吧 如果他账号定位是导购 那没毛病但问题是你现在说的话是对网友说的 不是对一个两个客户说的线下对单个客户 你可以瞎吹 你可以不负责任的乱说 没有人会找你追责 也很难追责 4S店的销售和售后就是例子但现在你说的话上网了 网上不全是你的客户 而且网络上还有专业人士业内人士你说的话如果经不起这些人的考验 他们轻而易举就能反驳你 让你翻车你如果还想继续做所有人的导购 就赶紧道歉认错 解释清楚但如果你想维护面子 那就像现在这样 提纯粉丝吧",
  "id": "ctx-8e6f035057f280188b44ae98dd9d61676bb1b53cc7c2e6d83bf3cda80d370d34",
  "kind": "saved_context",
  "excerpt_sha256": "203d4619f28541e53862d194c28a82121ff68b05aff79a25edede4cd51289b7a",
  "candidate_origins": [
    {
      "definition_id": "m024",
      "owner_ids": [
        "m024"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m069",
      "owner_ids": [
        "m069"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m024": [
    {
      "source_id": "5358056617803777",
      "reading": "网络义",
      "reason": "批澄清视频避重就轻塑造纯洁无辜形象。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-8e6f035057f280188b44ae98dd9d61676bb1b53cc7c2e6d83bf3cda80d370d34",
      "compiler_variant_id": "reading-f1999f4c73d2dfc7db88a03c9e30701137fb617e2c0db995a009c6b3ec1b811f"
    }
  ],
  "m069": [
    {
      "source_id": "5358056617803777",
      "reading": "网络义",
      "reason": "批澄清视频避重就轻塑造纯洁无辜形象。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-8e6f035057f280188b44ae98dd9d61676bb1b53cc7c2e6d83bf3cda80d370d34",
      "compiler_variant_id": "reading-b99f2287fe1906453964372af6a0c5a12991d1868a6d6989e1c3e6a2608d3e4f"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 11. m026 → m087

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m087",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m087:current_meaning（对应network，待另一组义项键对齐）",
  "claim": "巨婴的成年不成熟/依赖标签重复，不意味着医学诊断。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m026.name: 巨婴",
    "m026.current_meaning: 指成年却被认为过度依赖、自我中心、缺乏责任感的人；是评价标签，非临床诊断。",
    "m087.name: 巨婴",
    "m087.current_meaning: 心智不成熟的成年人"
  ],
  "source_ids": [
    "5357509310418525"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-1f7f20b9c9c95455ca20bdcaea07d92a8b5243e92a2a80e7015a7f85410cc8d6",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m026",
  "ordinal": 0
}
```

### source端原条目与原研读：m026

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m026",
  "name": "巨婴",
  "aliases": [
    "巨婴"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "将婴儿的依赖性映射到成年人，批评其成熟度与责任感。",
  "period": "2018年进入《咬文嚼字》年度流行语榜单。",
  "original_meaning": "字面为体型巨大的婴儿。",
  "current_meaning": "指成年却被认为过度依赖、自我中心、缺乏责任感的人；是评价标签，非临床诊断。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 28
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m026",
  "reading_summary": "成年者被比为婴儿的依赖、自我中心是主义；也见角色幼态玩笑，不能作为诊断或仅以未成年真实婴儿判断。",
  "senses": [
    {
      "key": "literal",
      "meaning": "体型大的婴儿",
      "usage_function": "字面描述"
    },
    {
      "key": "network",
      "meaning": "被认为过度依赖、不担责任或自我中心的成年人",
      "usage_function": "批评不成熟，也可夸张玩笑"
    }
  ],
  "boundary_notes": [
    "向别人求助本身不证明巨婴，语料只显示作者的评价。",
    "与妈宝男交集在依赖，但巨婴不限定依赖母亲或男性。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m087

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m087",
  "name": "巨婴",
  "aliases": [
    "巨婴"
  ],
  "category": "反讽与评价",
  "mechanism": "讽刺成年人像婴儿一样",
  "period": "2018",
  "original_meaning": "巨大的婴儿",
  "current_meaning": "心智不成熟的成年人",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 89
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m087",
  "reading_summary": "明确例子把事事问人、期待别人代劳的成年人贬为巨婴，短剧文案也拿它概括被长期迁就的人物。电竞改词与圈内短句可能兼为绰号，不能核定特定人物或心理状况；自嘲和用户名另分。",
  "senses": [
    {
      "key": "m087-large-infant",
      "meaning": "字面上体型很大的婴儿。",
      "usage_function": "普通组合义，本包没有明确实例，不据此建立医学诊断。"
    },
    {
      "key": "m087-dependent-adult",
      "meaning": "把成年人评价为过分依赖别人、缺少自理或责任意识、像婴儿需要迁就。",
      "usage_function": "通常是批评性类比，也可自嘲或作虚构人物标签，不是临床诊断。"
    },
    {
      "key": "m087-nickname-pending",
      "meaning": "在特定电竞/粉圈话语中可能用作人物绰号或亲昵婴儿化称呼；本包具体指称与态度待核。",
      "usage_function": "依赖圈内所指的称呼，不能仅凭词面认定真在指责不成熟。"
    }
  ],
  "boundary_notes": [
    "心智不成熟在此是说话人的评价，不是对被称者的医学或心理事实判断。",
    "泥塑巨婴、令和巨婴缺所指场景，不把喜欢/自嘲一律判为现实攻击。",
    "原表注明另有同名条目，但本任务未读取对方定义或ID，暂不提出duplicate_entry；请父agent依据两条原定义再审。",
    "2018源流未核；不能因为同为贬称把它与其他人物评价词连近义。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "被评价为过度依赖、缺乏自理/责任意识的成年人，说明是类比评价而非诊断。",
      "reason": "最具体用例批评连手机软件操作也事事求助，泛称心智不成熟过宽。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m087:current_meaning（对应network，待另一组义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5357509310418525

```json
{
  "source_id": "5357509310418525",
  "url": "https://m.weibo.cn/detail/5357509310418525",
  "published_at": "2026-10-24T03:40:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619",
  "frozen_body_chars": 126,
  "excerpt_start": 0,
  "excerpt_end": 126,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "我真的特别讨厌巨婴，什么都问人我根本不会告诉别人怎么用豆瓣，智能手机普及多少年了，连80岁老太都能玩溜，天天初恋追星的借口用了7年吗？这是数理化还是高精尖技术看不懂？各个不都自诩有学历的吗？别人凭什么有义务花时间去一步步告诉你怎么操作，你踏马没有脑子？",
  "id": "ctx-72ef59f2d71f30c4ce8c7dc1e0903672d77972607a8361e1dbff632cbebcba00",
  "kind": "saved_context",
  "excerpt_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619",
  "candidate_origins": [
    {
      "definition_id": "m026",
      "owner_ids": [
        "m026"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m087",
      "owner_ids": [
        "m087"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m076-m090.json",
      "packet_sha256": "8356e0016809bc99f3f8f9a78f3af890305cf55a488213da278032ad85c51278"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m026": [
    {
      "source_id": "5357509310418525",
      "reading": "网络义",
      "reason": "批别人什么都问人、要求逐步教操作，明确依赖批评。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-72ef59f2d71f30c4ce8c7dc1e0903672d77972607a8361e1dbff632cbebcba00",
      "compiler_variant_id": "reading-85348bd34ce075def60252087a1e2914015826bf0e3c34bd2d23f593dae5b4f3"
    }
  ],
  "m087": [
    {
      "source_id": "5357509310418525",
      "reading": "网络义",
      "reason": "明确讨厌什么都问人、要求别人逐步教用豆瓣者，以巨婴批评依赖和索取帮助；是文中评价，不是客观诊断。",
      "supports_sense_keys": [
        "m087-dependent-adult"
      ],
      "source_binding": {
        "source_id": "5357509310418525",
        "url": "https://m.weibo.cn/detail/5357509310418525",
        "published_at": "2026-10-24T03:40:00+00:00",
        "published_date_shanghai": "2026-10-24",
        "published_precision": "minute",
        "sample_source": "weibo-search/native FEEDS",
        "frozen_body_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619",
        "frozen_body_chars": 126,
        "excerpt_start": 0,
        "excerpt_end": 126,
        "excerpt_is_full_frozen_body": true,
        "packet_path": "artifacts/semantic-review-20261029/packet-m076-m090.json",
        "excerpt_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619"
      },
      "evidence_id": "ctx-72ef59f2d71f30c4ce8c7dc1e0903672d77972607a8361e1dbff632cbebcba00",
      "compiler_variant_id": "reading-78bc8456894096b2cd5116c958ccf55627805b5356deb001712975872cd86592"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 12. m026 → m057

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m057",
  "type": "near_meaning",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "在成年男性凡事靠母亲代办的情境，巨婴与妈宝男是局部相近的不独立评价。",
  "rationale": "替换测试（构造）：他成年了还凡事让妈妈替他办，真是巨婴／妈宝男。巨婴例批什么都问人、缺独立行动，妈宝男例批心里没断奶，只有明确依赖母亲的限定情境相合。",
  "counterexample_or_limit": "依赖同事/伴侣的巨婴不必妈宝男；母亲影响婚恋选择但生活自理者也未必巨婴。UFC绰号不在此关系中。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "medium",
  "catalog_basis": [
    "m026.current_meaning: 指成年却被认为过度依赖、自我中心、缺乏责任感的人；是评价标签，非临床诊断。",
    "m057.current_meaning: 贬指成年后仍凡事听从母亲安排、缺乏主见与独立人格（尤其在婚恋中不能维护伴侣）的男性。"
  ],
  "source_ids": [
    "5357509310418525",
    "5358055270126340"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-2c20a19ccc4b90c0000b3d8af25d70accf8dc495738fd62ac213890be09091d2",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m026",
  "ordinal": 1
}
```

### source端原条目与原研读：m026

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m026",
  "name": "巨婴",
  "aliases": [
    "巨婴"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "将婴儿的依赖性映射到成年人，批评其成熟度与责任感。",
  "period": "2018年进入《咬文嚼字》年度流行语榜单。",
  "original_meaning": "字面为体型巨大的婴儿。",
  "current_meaning": "指成年却被认为过度依赖、自我中心、缺乏责任感的人；是评价标签，非临床诊断。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 28
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m026",
  "reading_summary": "成年者被比为婴儿的依赖、自我中心是主义；也见角色幼态玩笑，不能作为诊断或仅以未成年真实婴儿判断。",
  "senses": [
    {
      "key": "literal",
      "meaning": "体型大的婴儿",
      "usage_function": "字面描述"
    },
    {
      "key": "network",
      "meaning": "被认为过度依赖、不担责任或自我中心的成年人",
      "usage_function": "批评不成熟，也可夸张玩笑"
    }
  ],
  "boundary_notes": [
    "向别人求助本身不证明巨婴，语料只显示作者的评价。",
    "与妈宝男交集在依赖，但巨婴不限定依赖母亲或男性。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m057

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m057",
  "name": "妈宝男",
  "aliases": [
    "妈宝男"
  ],
  "category": "身份与群体标签",
  "mechanism": "将成年男性与母亲的紧密联系标签化，批评个体在心理与生活上的未断奶状态。",
  "period": "2015年前后已在情感节目中出现；近年来持续作为高频贬称使用。",
  "original_meaning": "新造组合词，字面义为“妈妈宝贝的男性”。",
  "current_meaning": "贬指成年后仍凡事听从母亲安排、缺乏主见与独立人格（尤其在婚恋中不能维护伴侣）的男性。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 59
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m057",
  "reading_summary": "成年男性过度依赖母亲的批评是核心，但还存在运动员绰号与赞美杨戬爱母的戏称。母子亲近不自动等于缺乏独立人格。",
  "senses": [
    {
      "key": "network",
      "meaning": "被认为成年后仍过度听从、依赖母亲而缺少独立判断的男性",
      "usage_function": "婚恋批评"
    },
    {
      "key": "nickname",
      "meaning": "妈宝男作为固定绰号或亲昵爱母角色称呼",
      "usage_function": "人物识别、趣称"
    }
  ],
  "boundary_notes": [
    "运动员迈克尔基耶萨绰号不证明其婚恋性格。",
    "与巨婴仅在过度依赖情境重叠；巨婴可依赖他人而非母亲。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "补固定绰号与爱母趣称，不能仅由命中诊断独立人格。",
      "reason": "UFC人物及杨戬两例有专名/亲昵读法。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5357509310418525

```json
{
  "source_id": "5357509310418525",
  "url": "https://m.weibo.cn/detail/5357509310418525",
  "published_at": "2026-10-24T03:40:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619",
  "frozen_body_chars": 126,
  "excerpt_start": 0,
  "excerpt_end": 126,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "我真的特别讨厌巨婴，什么都问人我根本不会告诉别人怎么用豆瓣，智能手机普及多少年了，连80岁老太都能玩溜，天天初恋追星的借口用了7年吗？这是数理化还是高精尖技术看不懂？各个不都自诩有学历的吗？别人凭什么有义务花时间去一步步告诉你怎么操作，你踏马没有脑子？",
  "id": "ctx-72ef59f2d71f30c4ce8c7dc1e0903672d77972607a8361e1dbff632cbebcba00",
  "kind": "saved_context",
  "excerpt_sha256": "53e328a5699572910bf9426005fc5e5696ee72c348dd2b8758b2b98c17b72619",
  "candidate_origins": [
    {
      "definition_id": "m026",
      "owner_ids": [
        "m026"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m087",
      "owner_ids": [
        "m087"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m076-m090.json",
      "packet_sha256": "8356e0016809bc99f3f8f9a78f3af890305cf55a488213da278032ad85c51278"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m026": [
    {
      "source_id": "5357509310418525",
      "reading": "网络义",
      "reason": "批别人什么都问人、要求逐步教操作，明确依赖批评。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-72ef59f2d71f30c4ce8c7dc1e0903672d77972607a8361e1dbff632cbebcba00",
      "compiler_variant_id": "reading-85348bd34ce075def60252087a1e2914015826bf0e3c34bd2d23f593dae5b4f3"
    }
  ],
  "m057": []
}
```

#### 显式source_id：5358055270126340

```json
{
  "source_id": "5358055270126340",
  "url": "https://m.weibo.cn/detail/5358055270126340",
  "published_at": "2026-10-25T15:49:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "fb83c7f5a0269871f620a0a8e3914c320bd2b252b163be77dda6d2dfe8431f5b",
  "frozen_body_chars": 73,
  "excerpt_start": 0,
  "excerpt_end": 73,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "#女儿新婚七天提离婚背后隐情#本质就是三个字，—妈宝男，其实也是最可悲的一种男人，自己成年了，但心底深处一直没有断奶，这种类型真的不适合结婚。 ​",
  "id": "ctx-dcc5cb32a65c54daa868247cd154d0f6c76db88fa5fb9af8e8c8580c68d6a64d",
  "kind": "saved_context",
  "excerpt_sha256": "fb83c7f5a0269871f620a0a8e3914c320bd2b252b163be77dda6d2dfe8431f5b",
  "candidate_origins": [
    {
      "definition_id": "m057",
      "owner_ids": [
        "m057"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m046-m060.json",
      "packet_sha256": "b7028b79c34fbf4ba0edeb04df592e790c2d5a878621a38b1d5b527951e61102"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m026": [],
  "m057": [
    {
      "source_id": "5358055270126340",
      "reading": "网络义",
      "reason": "成年但心底未断奶明确释出依赖指控。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-dcc5cb32a65c54daa868247cd154d0f6c76db88fa5fb9af8e8c8580c68d6a64d",
      "compiler_variant_id": "reading-d495289ee455d522151d136bd0e584374d8968146a0399ad05a0330abafa084d"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 13. m028 → m070

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m070",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "牛马劳苦自嘲义重复，所配六个来源相同。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m028.name: 牛马",
    "m028.current_meaning: 常自嘲工作辛苦、被压榨；对别人使用也可能贬低其地位、能力或人格。",
    "m070.name: 牛马",
    "m070.current_meaning: 辛苦打工、被使唤的人"
  ],
  "source_ids": [
    "5227949004693831",
    "5271446910673528",
    "5357612897143807",
    "5358057521416625"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-1f0142ebc3418a4a76b8ed5af1673243a2cd5ed7beec57226ec851544e4def57",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m028",
  "ordinal": 0
}
```

### source端原条目与原研读：m028

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m028",
  "name": "牛马",
  "aliases": [
    "牛马"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "由役畜及“做牛做马”的劳役比喻，转化为劳动处境的自我描述。",
  "period": "比喻历史较长；2025年仍有流行表达报道。",
  "original_meaning": "牛和马，也早有被驱使、劳苦的比喻。",
  "current_meaning": "常自嘲工作辛苦、被压榨；对别人使用也可能贬低其地位、能力或人格。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 30
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m028",
  "reading_summary": "做牛做马的劳役比喻延伸到劳动生活自嘲；样本明确干活攒钱、回归工作和家庭劳务，另有老牛老马配对的专名合称。",
  "senses": [
    {
      "key": "literal",
      "meaning": "牛和马及役畜",
      "usage_function": "动物指称"
    },
    {
      "key": "network",
      "meaning": "辛苦劳动、被驱使的人或其生活状态",
      "usage_function": "自嘲劳苦、批评压榨"
    },
    {
      "key": "pair",
      "meaning": "昵称老牛与老马组合的配对称名",
      "usage_function": "圈内人物关系指称"
    }
  ],
  "boundary_notes": [
    "配对合称不是打工义。",
    "韭菜侧重利益被收割，牛马侧重劳动被驱使，不因皆弱势而近义。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m070

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m070",
  "name": "牛马",
  "aliases": [
    "牛马"
  ],
  "category": "网络亚文化",
  "mechanism": "打工人自嘲",
  "period": "2021",
  "original_meaning": "牛和马",
  "current_meaning": "辛苦打工、被使唤的人",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 72
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m070",
  "reading_summary": "与m028重复牛马资料，六例复读仍有工作自嘲、家庭劳务和老牛老马配对名，不能把所有牛马都当辛苦打工。2021不是已核首次出现。",
  "senses": [
    {
      "key": "literal",
      "meaning": "牛和马及役畜",
      "usage_function": "动物指称"
    },
    {
      "key": "network",
      "meaning": "辛苦劳动、被驱使的人或其生活状态",
      "usage_function": "自嘲劳苦、批评压榨"
    },
    {
      "key": "pair",
      "meaning": "昵称老牛与老马组合的配对称名",
      "usage_function": "圈内人物关系指称"
    }
  ],
  "boundary_notes": [
    "配对合称不是打工义。",
    "韭菜侧重利益被收割，牛马侧重劳动被驱使，不因皆弱势而近义。",
    "重复源ID不累加网络义频率，配对合称必须独立排除。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "period",
      "proposal": "2021只能作为原表记录，首次形成待核。",
      "reason": "原表m028已提示做牛做马比喻更久。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5227949004693831

```json
{
  "source_id": "5227949004693831",
  "url": "https://m.weibo.cn/detail/5227949004693831",
  "published_at": "2025-10-31T15:13:00+00:00",
  "published_date_shanghai": "2025-10-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "7f54e8f8ec6e497bae969ccb06281725255ee1791f905644ed59ad3df73a2031",
  "frozen_body_chars": 42,
  "excerpt_start": 0,
  "excerpt_end": 42,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "集美我真觉得我是天选牛马的istj，脑子里只有酷酷干活攒钱这个强烈的目标。。。。 ​",
  "id": "ctx-5158950435ee4926d3d8242b335e473e59d2466cfaff0ebb2a5694bf2a4a6dbf",
  "kind": "saved_context",
  "excerpt_sha256": "7f54e8f8ec6e497bae969ccb06281725255ee1791f905644ed59ad3df73a2031",
  "candidate_origins": [
    {
      "definition_id": "m028",
      "owner_ids": [
        "m028"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m070",
      "owner_ids": [
        "m070"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m028": [
    {
      "source_id": "5227949004693831",
      "reading": "网络义",
      "reason": "天选牛马只想干活攒钱，劳动自嘲。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-5158950435ee4926d3d8242b335e473e59d2466cfaff0ebb2a5694bf2a4a6dbf",
      "compiler_variant_id": "reading-a7729d58f0dd4ceeca5f1e5160eabc2c2bc0693ea00d13c0a52eaafededdee76"
    }
  ],
  "m070": [
    {
      "source_id": "5227949004693831",
      "reading": "网络义",
      "reason": "天选牛马只想干活攒钱，劳动自嘲。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-5158950435ee4926d3d8242b335e473e59d2466cfaff0ebb2a5694bf2a4a6dbf",
      "compiler_variant_id": "reading-86fb0b70648b884ec1d36006572a2c7e2e0d20078aa74054c702253fb18f402f"
    }
  ]
}
```

#### 显式source_id：5271446910673528

```json
{
  "source_id": "5271446910673528",
  "url": "https://m.weibo.cn/detail/5271446910673528",
  "published_at": "2026-02-28T15:59:00+00:00",
  "published_date_shanghai": "2026-02-28",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "3099edf26d2b5809445ff6fb740bb62a38f74a0e7db46efa3a339c5fef830cab",
  "frozen_body_chars": 24,
  "excerpt_start": 0,
  "excerpt_end": 24,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "二月Plog年过得好快明天又要回归牛马生活了 ​",
  "id": "ctx-1f225292916e3b7a145f8fa95c8f797596facaa156312c80a66e79de4b5dcd38",
  "kind": "saved_context",
  "excerpt_sha256": "3099edf26d2b5809445ff6fb740bb62a38f74a0e7db46efa3a339c5fef830cab",
  "candidate_origins": [
    {
      "definition_id": "m028",
      "owner_ids": [
        "m028"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m070",
      "owner_ids": [
        "m070"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m028": [
    {
      "source_id": "5271446910673528",
      "reading": "网络义",
      "reason": "年后回归牛马生活，工作生活自嘲。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-1f225292916e3b7a145f8fa95c8f797596facaa156312c80a66e79de4b5dcd38",
      "compiler_variant_id": "reading-d219098964d56a58b7744b4fcdfb7374c780d7dc53b91ea148aeae1a4964a67a"
    }
  ],
  "m070": [
    {
      "source_id": "5271446910673528",
      "reading": "网络义",
      "reason": "年后回归牛马生活，工作生活自嘲。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-1f225292916e3b7a145f8fa95c8f797596facaa156312c80a66e79de4b5dcd38",
      "compiler_variant_id": "reading-fe0a449404b2a5b092d707c42d0f462ccdec9534feca17c58249c21f36a5b97a"
    }
  ]
}
```

#### 显式source_id：5357612897143807

```json
{
  "source_id": "5357612897143807",
  "url": "https://m.weibo.cn/detail/5357612897143807",
  "published_at": "2026-10-24T10:31:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "f4d309c6db4e6a5e0017a7d55718d5040ced43fb4e63ae87e4b7cba15be37443",
  "frozen_body_chars": 398,
  "excerpt_start": 0,
  "excerpt_end": 398,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "3刷 戒断中……我不明天为什么那么多人说女主普通，看不到她的闪光✨点。她从单亲家庭的小镇做题家，只身来到大城市闯荡，在全球顶尖的4A公司很早就已经拿到2.5万的月薪（屏幕前身为牛马的我们恐怕也只够的到她的零头吧），可以自己买房、付首付、还月供，因为足够优秀才能获得外派到美国总部的机会，年薪更是100万⬆️。从18岁到28岁，短短十年，这简直就是妥妥的事业型大女主啊，就这，还不够优秀？ 这不单单是女主与男二的十年，也是男主与他们的十年。那些说不明白男主为什么会爱了女主十年的人，其实故事的开始的确是男主的一见钟情，见色起意（女主是顶美），但在后来的十年里，男主见证了女主一步步的成长，对她的爱意也在疯狂生长。正是因为女主的优秀，才会有同事在得知她分手后向她表达爱意。这样以为美丽，独立，上进，明媚的女主，怎能让人不爱呢！其实我最贪的还是男主的声音，永远那么气定神闲，不紧不慢，伟大的引导型恋人！",
  "id": "ctx-5c44ca7714deb7703b6d57122820af91e675646227c46c4bee9d68d8ec1f69f1",
  "kind": "saved_context",
  "excerpt_sha256": "f4d309c6db4e6a5e0017a7d55718d5040ced43fb4e63ae87e4b7cba15be37443",
  "candidate_origins": [
    {
      "definition_id": "m028",
      "owner_ids": [
        "m028"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m070",
      "owner_ids": [
        "m070"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m028": [
    {
      "source_id": "5357612897143807",
      "reading": "网络义",
      "reason": "以收入与剧中高薪女主对照，自称牛马。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-5c44ca7714deb7703b6d57122820af91e675646227c46c4bee9d68d8ec1f69f1",
      "compiler_variant_id": "reading-eb06f8013969f38141713a818340ed0fcde9947cb1247f8dbf521eb03b015898"
    }
  ],
  "m070": [
    {
      "source_id": "5357612897143807",
      "reading": "网络义",
      "reason": "以收入与剧中高薪女主对照，自称牛马。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-5c44ca7714deb7703b6d57122820af91e675646227c46c4bee9d68d8ec1f69f1",
      "compiler_variant_id": "reading-501845ac224b2637f88989b9f649f7efd39061b8ff6c2103e384cd66459d2ef7"
    }
  ]
}
```

#### 显式source_id：5358057521416625

```json
{
  "source_id": "5358057521416625",
  "url": "https://m.weibo.cn/detail/5358057521416625",
  "published_at": "2026-10-25T15:58:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "0064ae6c9ae3692776e1dc0fceddf2767eeed25882391505abbf948df6dea1b1",
  "frozen_body_chars": 50,
  "excerpt_start": 0,
  "excerpt_end": 50,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "家里学生还没睡我也不好意思睡队友呼声阵阵男人的心真大牛马明天还要早起被迫熬夜中比喝了奶茶还清醒中 ​",
  "id": "ctx-232308f102c7533a622a20d5673fda33cd6e05646aff194646e87b46bbe82cce",
  "kind": "saved_context",
  "excerpt_sha256": "0064ae6c9ae3692776e1dc0fceddf2767eeed25882391505abbf948df6dea1b1",
  "candidate_origins": [
    {
      "definition_id": "m028",
      "owner_ids": [
        "m028"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m070",
      "owner_ids": [
        "m070"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m028": [
    {
      "source_id": "5358057521416625",
      "reading": "网络义",
      "reason": "家庭照护且明早早起自称牛马，泛化劳务。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-232308f102c7533a622a20d5673fda33cd6e05646aff194646e87b46bbe82cce",
      "compiler_variant_id": "reading-7fddeb5019fef87c275ea10ccb9ce2c54e3a2b2b18acc036b1fdc7f016e724a5"
    }
  ],
  "m070": [
    {
      "source_id": "5358057521416625",
      "reading": "网络义",
      "reason": "家庭照护且明早早起自称牛马，泛化劳务。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-232308f102c7533a622a20d5673fda33cd6e05646aff194646e87b46bbe82cce",
      "compiler_variant_id": "reading-2db011a9c8363c3bbea715d27c4f9b71097c8df51b2d8d09ebdb363970fe361a"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 14. m029 → m067

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m067",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "韭菜利益被收割隐喻重复，不同年代标注不能当独立起源。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m029.name: 韭菜",
    "m029.current_meaning: 指反复被收割利益的投资者、消费者等；可自嘲、同情受害者，也可嘲讽别人易受骗。",
    "m067.name: 韭菜",
    "m067.current_meaning: 被反复收割利益的人"
  ],
  "source_ids": [
    "5271446022523436",
    "5326891628108723",
    "5357654608449310"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-31b897792297f052e0ecd167039d4b9cb7a8e05695cbc1efd6f6e8f0164f3005",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m029",
  "ordinal": 0
}
```

### source端原条目与原研读：m029

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m029",
  "name": "韭菜",
  "aliases": [
    "韭菜"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "利用可反复收割的特征，比喻不断被获取利益的人群。",
  "period": "网络比喻起源待核实；2025年仍有相关报道。",
  "original_meaning": "一种蔬菜。",
  "current_meaning": "指反复被收割利益的投资者、消费者等；可自嘲、同情受害者，也可嘲讽别人易受骗。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 31
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m029",
  "reading_summary": "韭菜植物可反复收割引出利益受损者隐喻；杂志消费、黄金会员和课程流量例都支持利益收割，不证明所有消费者实际被骗。",
  "senses": [
    {
      "key": "literal",
      "meaning": "韭菜植物及食材",
      "usage_function": "饮食、植物称名"
    },
    {
      "key": "network",
      "meaning": "被一再获取金钱等利益的投资者、消费者或粉丝",
      "usage_function": "自嘲、警示或嘲讽"
    }
  ],
  "boundary_notes": [
    "卖课/买杂志不自动等于骗局；这里只认读说话者的指控。",
    "收割劳动与收割消费资金有区别，不与牛马建立笼统同义边。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m067

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m067",
  "name": "韭菜",
  "aliases": [
    "韭菜"
  ],
  "category": "比喻与语义泛化",
  "mechanism": "股市散户被反复收割，泛化到消费领域",
  "period": "2015后",
  "original_meaning": "一种蔬菜",
  "current_meaning": "被反复收割利益的人",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 69
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m067",
  "reading_summary": "与m029同词形且六个source_id及正文相同，逐条复读后仍区分食材与利益收割。原条较简，不能将2015后视作已核起源，也不能将两条资料频数相加。",
  "senses": [
    {
      "key": "literal",
      "meaning": "韭菜植物及食材",
      "usage_function": "饮食、植物称名"
    },
    {
      "key": "network",
      "meaning": "被一再获取金钱等利益的投资者、消费者或粉丝",
      "usage_function": "自嘲、警示或嘲讽"
    }
  ],
  "boundary_notes": [
    "卖课/买杂志不自动等于骗局；这里只认读说话者的指控。",
    "收割劳动与收割消费资金有区别，不与牛马建立笼统同义边。",
    "本条与m029是重复资料关系；相同语境不是额外独立例句。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "period",
      "proposal": "2015后保留为原表时间，注明形成/普及节点未外核。",
      "reason": "六个晚期用例不能定2015起源。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5271446022523436

```json
{
  "source_id": "5271446022523436",
  "url": "https://m.weibo.cn/detail/5271446022523436",
  "published_at": "2026-02-28T15:55:00+00:00",
  "published_date_shanghai": "2026-02-28",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "b512dc4464d9bc2b76a5964c825f0695ff75bd64f5684307d53d148598682b42",
  "frozen_body_chars": 43,
  "excerpt_start": 0,
  "excerpt_end": 43,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "知道你们gc没人看浏览量低所以天天蹭别人gc是吧，为了凑货卖杂志当韭菜也是费了牛劲 ​",
  "id": "ctx-90e0d30c51584feba6c68c675e0431b957846737dfb5dfbddc37ddf939e955f4",
  "kind": "saved_context",
  "excerpt_sha256": "b512dc4464d9bc2b76a5964c825f0695ff75bd64f5684307d53d148598682b42",
  "candidate_origins": [
    {
      "definition_id": "m029",
      "owner_ids": [
        "m029"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m067",
      "owner_ids": [
        "m067"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m029": [
    {
      "source_id": "5271446022523436",
      "reading": "网络义",
      "reason": "买杂志被称当韭菜，消费利益标签。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-90e0d30c51584feba6c68c675e0431b957846737dfb5dfbddc37ddf939e955f4",
      "compiler_variant_id": "reading-b8c8c0c87a3ddc0152a22fcec7218f3b39a43a3d33b214873fa9d9a33b241c3c"
    }
  ],
  "m067": [
    {
      "source_id": "5271446022523436",
      "reading": "网络义",
      "reason": "买杂志被称当韭菜，消费利益标签。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-90e0d30c51584feba6c68c675e0431b957846737dfb5dfbddc37ddf939e955f4",
      "compiler_variant_id": "reading-42b0f55529b8fb03bd112d34919ccd0b28c97a68b71f73e02f2985e653b89ff8"
    }
  ]
}
```

#### 显式source_id：5326891628108723

```json
{
  "source_id": "5326891628108723",
  "url": "https://m.weibo.cn/detail/5326891628108723",
  "published_at": "2026-07-31T15:56:00+00:00",
  "published_date_shanghai": "2026-07-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "5ad3ae8dea809ddc62876b3c69af6cbc6ab2d34055dee6794723ac031b4c1559",
  "frozen_body_chars": 87,
  "excerpt_start": 0,
  "excerpt_end": 87,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "王总黄金骗人的！大骗子！说抖音封了加海鸥，实际加了没反应，抖音会员费都白交了！割韭菜的！大家不要被骗！#黄金黄金#散户小韭菜超话#被骗##被骗##王总黄金##黄金# ​​​",
  "id": "ctx-1be9f4499d94a378961134f5375de1c0540810585800978d3cd2219a6b6c5dfb",
  "kind": "saved_context",
  "excerpt_sha256": "5ad3ae8dea809ddc62876b3c69af6cbc6ab2d34055dee6794723ac031b4c1559",
  "candidate_origins": [
    {
      "definition_id": "m029",
      "owner_ids": [
        "m029"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m067",
      "owner_ids": [
        "m067"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m029": [
    {
      "source_id": "5326891628108723",
      "reading": "网络义",
      "reason": "交黄金会员费后喊割韭菜，表达被骗投诉。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-1be9f4499d94a378961134f5375de1c0540810585800978d3cd2219a6b6c5dfb",
      "compiler_variant_id": "reading-2f54a56cfb75d709cab31b9d52c20bb5083a93e0b735165c562ae4e3b9f421f7"
    }
  ],
  "m067": [
    {
      "source_id": "5326891628108723",
      "reading": "网络义",
      "reason": "交黄金会员费后喊割韭菜，表达被骗投诉。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-1be9f4499d94a378961134f5375de1c0540810585800978d3cd2219a6b6c5dfb",
      "compiler_variant_id": "reading-c4c113c82fa5c6790895fc97660e0153ccd166268e5a9de195cba18017ded36d"
    }
  ]
}
```

#### 显式source_id：5357654608449310

```json
{
  "source_id": "5357654608449310",
  "url": "https://m.weibo.cn/detail/5357654608449310",
  "published_at": "2026-10-24T13:17:00+00:00",
  "published_date_shanghai": "2026-10-24",
  "published_precision": "minute",
  "sample_source": "weibo-search/native FEEDS",
  "frozen_body_sha256": "8923446e04292d12c38e28adc1eed1129610302526643b41be5ddcc89fb45648",
  "frozen_body_chars": 358,
  "excerpt_start": 69,
  "excerpt_end": 358,
  "excerpt_is_full_frozen_body": false,
  "excerpt": "了，就是天书!我的要求就是上课的老师如果听课人数达不到99+，就自动下课，而且我不再给课时费因为在我这么优质的群讲课是荣幸，是你自己的提高，是为你以后的事业更高发展！我十几年如一日的写微博提高技术用精湛的技术治愈患者留住粉丝，你要感谢我给你搭建提供的这么好的平台应该给我钱而不是我给你钱而且腾讯课堂也是要花钱的，也还是我掏钱以助你的事业发展，而且我对自己的讲课要求比你还高你只有不断精进才有源源不断的流量，流量是帮助你更好的进步而不是让你割韭菜的但是现在都是割把韭菜就跑，都是急功近利的短视，所以到处都是中医诊所关门公立医院裁员降薪付出才能得到。我也没多高尚，只是我懂这个道理。",
  "id": "ctx-699cea1e33e5d6fba5451816c8ba7fe270aacaa988662e5e70c26c2275ee184f",
  "kind": "saved_context",
  "excerpt_sha256": "119b6fe15aed729802f378273793d667187d8ccab3c2be9cdfcd06b6ab2779be",
  "candidate_origins": [
    {
      "definition_id": "m029",
      "owner_ids": [
        "m029"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m016-m030.json",
      "packet_sha256": "46ee39d2a2c88800979aa8f56e7249ab6a5ab066682527356398ae780fffb06f"
    },
    {
      "definition_id": "m067",
      "owner_ids": [
        "m067"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m029": [
    {
      "source_id": "5357654608449310",
      "reading": "网络义",
      "reason": "批讲课靠流量割韭菜、割一把就跑。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-699cea1e33e5d6fba5451816c8ba7fe270aacaa988662e5e70c26c2275ee184f",
      "compiler_variant_id": "reading-0c72949872467025d63a923553aa9a54cd2ea5a4c411517c51913551f1fc063c"
    }
  ],
  "m067": [
    {
      "source_id": "5357654608449310",
      "reading": "网络义",
      "reason": "批讲课靠流量割韭菜、割一把就跑。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-699cea1e33e5d6fba5451816c8ba7fe270aacaa988662e5e70c26c2275ee184f",
      "compiler_variant_id": "reading-c5637d6d01edc241369a498f6ecfc8864894438555c1eb6fe5f8eb553fe6ba46"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 15. m045 → m129

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m129",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m129:current_meaning（对应network，待另一组义项键对齐）",
  "claim": "伞兵粗口替写词条的资料重复；本组没有可靠粗口语境。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m045.name: 伞兵",
    "m045.current_meaning: 特定网络语境中借“SB”缩写替代粗口“傻逼”以规避审查；因严重污名化军人荣誉，经专项整治后已大幅减少，但仍有零星变体遗留。",
    "m129.name: 伞兵",
    "m129.current_meaning: 被部分网友用作\"傻逼\"的谐音替代，带有侮辱性和贬义，因污名化军人兵种已被多方批评。"
  ],
  "source_ids": [],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-d87001c22a233e9e956ccd3c8459a407f5f21404aa28817d244598cf04ca2e2d",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m045",
  "ordinal": 0
}
```

### source端原条目与原研读：m045

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m045",
  "name": "伞兵",
  "aliases": [
    "伞兵"
  ],
  "category": "谐音与缩写",
  "mechanism": "借拼音首字母缩写“SB”的巧合，将受人尊敬的军事兵种名称异化为粗口替代词。",
  "period": "2020—2021年在游戏语音与直播弹幕中蔓延，2021年曾遭官媒发文严厉批评与平台封禁。",
  "original_meaning": "空降兵（乘飞机或滑翔机至战区跳伞作战的兵种）。",
  "current_meaning": "特定网络语境中借“SB”缩写替代粗口“傻逼”以规避审查；因严重污名化军人荣誉，经专项整治后已大幅减少，但仍有零星变体遗留。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 47
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m045",
  "reading_summary": "本义空降兵、电竞选手伞兵、蒲公英拟人均与SB替写不同。本组六例没有明确粗口义；词表所谓整治后大幅减少需要独立时序统计。唯一定向伞兵同事例仍有选手指称歧义，未升级粗口确认。",
  "senses": [
    {
      "key": "literal",
      "meaning": "乘机跳伞作战的空降兵；可拟人比喻降落物",
      "usage_function": "军种、形象描写"
    },
    {
      "key": "person",
      "meaning": "电竞选手伞兵/Paraboy的称名",
      "usage_function": "人物指称"
    },
    {
      "key": "network",
      "meaning": "借拼音首字母SB作粗口替代",
      "usage_function": "辱骂义，本组未核实"
    }
  ],
  "boundary_notes": [
    "伞兵paraboy超话五例不得编码辱骂。",
    "m129同名条目只是资料重复，不证明所有词形都粗口。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "补电竞选手专名；大幅减少改为尚无本次统计验证。",
      "reason": "五例明确选手，六例不是代表性时间序列。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m129

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m129",
  "name": "伞兵",
  "aliases": [
    "伞兵"
  ],
  "category": "谐音与缩写",
  "mechanism": "部分网民为规避敏感词，用\"伞兵\"代替\"傻逼\"，属于侮辱性谐音替代词，因污名化军人兵种而引发争议和批评。",
  "period": "约2021年前后",
  "original_meaning": "伞兵是军人兵种，指乘坐降落伞执行任务的士兵。",
  "current_meaning": "被部分网友用作\"傻逼\"的谐音替代，带有侮辱性和贬义，因污名化军人兵种已被多方批评。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 131
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m129",
  "reading_summary": "六条与A组m045候选相同，已按本包独立复读：五条是电竞选手名称/相关话题，一条是蒲公英种子的伞状飞行比喻，没有明确粗口替写。不能因表内把别名说成侮辱就污名化正常使用。",
  "senses": [
    {
      "key": "literal",
      "meaning": "空降兵兵种及借伞下降/飘飞的常规形象比喻",
      "usage_function": "军事或文学描写"
    },
    {
      "key": "player",
      "meaning": "电竞选手伞兵/Paraboy的网名",
      "usage_function": "人物、赛事、粉丝话题"
    },
    {
      "key": "network",
      "meaning": "原表声称作为SB/傻逼的语音或首字母关联替写",
      "usage_function": "侮辱替称；本包未证"
    }
  ],
  "boundary_notes": [
    "蒲公英小伞兵是中性/浪漫比喻，不是所有比喻都为网络粗口。",
    "电竞选手名字可出现在攻击帖子，但仍需证明被用作粗口而非专名。",
    "疾病/兵种等来源风险与一次用例是否有害要分开。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "增加选手专名和正常比喻排除项，粗口义列待核分支。",
      "reason": "全部六例均可按正常指称理解。"
    },
    {
      "field": "mechanism",
      "proposal": "不把规避敏感词认作唯一已证动机；多方批评需具体报道。",
      "reason": "没有原帖在解释创制动机，也未在本轮访问外部报道。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m129:current_meaning（对应network，待另一组义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 16. m055 → m148

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m148",
  "type": "near_meaning",
  "source_sense": "network",
  "target_sense": "catalog:m148:current_meaning（为爱情牺牲现实、长期苦守子义；待B义项键对齐）",
  "claim": "恋爱脑和挖野菜在评价过度恋爱投入、付出而求认可时有语用对应，作为弱局部近义候选，不是全义同义。",
  "rationale": "四条冻结正文显式把恋爱脑和挖野菜套用于同一评价对象；一条实际解释了希望被看到、被肯定的付出困境。替换测试（AI构造）：这种为对方过度付出、压低自己需求的状态，可被嘲为恋爱脑／挖野菜。其余短例不逐项证明苦守多年、牺牲工作或毫无回报，不能把这些构造细节说成原帖事实。词类与句法差异保留，须主审决定近义类型是否足够准确。",
  "counterexample_or_limit": "交友帖自称粘人的恋爱脑不必长期受苦；实际采食野菜与恋爱无关。此边不证明王宝钏电视剧的源流，需B复核目标语境及义项键。 构造替换句仅供语义测试，不是新增原帖，不说明原例逐项满足该场景。",
  "confidence": "low",
  "catalog_basis": [
    "m055.current_meaning: 批评在感情中丧失自我、将爱情置于一切之上的盲目状态；现常被泛化，甚至用于嘲讽关系中正常的关心与付出。",
    "m148.current_meaning: 用来嘲讽恋爱脑，尤其指为爱情放弃现实、长期苦守而毫无回报的人。"
  ],
  "source_ids": [
    "5261049307594771",
    "5227926994034028",
    "5326736336095850",
    "5348908484267901"
  ],
  "external_urls": [],
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-484b841a9851ce8922342d8ac138c9d822aa3764bf3b570621a190164ae6f3b9",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m055",
  "ordinal": 0
}
```

### source端原条目与原研读：m055

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m055",
  "name": "恋爱脑",
  "aliases": [
    "恋爱脑"
  ],
  "category": "反讽与评价",
  "mechanism": "将大脑功能单一化归结为“只谈恋爱”，形成对情感投入者的病理化讽刺。",
  "period": "2022—2023年高频流行，2023年入选多项网络流行语盘点。",
  "original_meaning": "新造组合词，字面指全部思绪都被恋爱占据的大脑状态。",
  "current_meaning": "批评在感情中丧失自我、将爱情置于一切之上的盲目状态；现常被泛化，甚至用于嘲讽关系中正常的关心与付出。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 57
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m055",
  "reading_summary": "恋爱脑是爱情高度占据生活/判断的通俗标签，既批失去理智也有自嘲粘人。挖野菜样本直接以它讥讽过度爱情牺牲，但两者并非所有语境可替换。四条定向补读（含一条重复主包）进一步显示与挖野菜的语用对应。",
  "senses": [
    {
      "key": "network",
      "meaning": "过度以恋爱为中心或容易让恋爱情绪压倒其他考虑",
      "usage_function": "自省、批评、调侃或亲密人设"
    }
  ],
  "boundary_notes": [
    "不是临床病名，正常恋爱投入不必有失判断。",
    "自称粘人不必愿为爱长期受苦，挖野菜只覆盖牺牲现实利益的子情境。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "mechanism",
      "proposal": "说明大脑隐喻爱情中心化，不把病理化讽刺设成所有用法。",
      "reason": "交友自述有点恋爱脑为偏好说明，不是在诊断。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m148

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m148",
  "name": "挖野菜",
  "aliases": [
    "挖野菜"
  ],
  "category": "事件与人物",
  "mechanism": "电视剧《薛平贵与王宝钏》中王宝钏苦守寒窑十八年靠挖野菜充饥，2022年剧集重播后，该桥段被网友拿来嘲讽恋爱脑。",
  "period": "2022-10-01",
  "original_meaning": "剧中王宝钏在寒窑中挖野菜充饥，是艰苦守节的生活细节。",
  "current_meaning": "用来嘲讽恋爱脑，尤其指为爱情放弃现实、长期苦守而毫无回报的人。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 150
  },
  "editor": "",
  "notes": [
    "原表时间单元格为数值 44835，按Excel日期序列转换，待人工确认。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m148",
  "reading_summary": "主包多为字面采集食物与用户名，挖野菜潜力裸句仍不明。另读四定向例明确把挖野菜用作针对被称恋爱脑者的贬评/用典式劝斥，其中一例是受评价者的痛苦引述。仅支持话语标签功能，不把现实婚恋、毫无回报、原剧情和2022传播当已核事实。",
  "senses": [
    {
      "key": "m148-foraging",
      "meaning": "从野外采挖可食用植物的普通动作。",
      "usage_function": "食材获取、劳动或休闲体验；字面叙述不等于已核实活动发生。"
    },
    {
      "key": "m148-romantic-sacrifice-label",
      "meaning": "把过度投入感情或被认为不顾自身回报的人调侃为去挖野菜，以艰苦付出来做负面评价。",
      "usage_function": "警告、讥讽、劝斥恋爱投入，也可被他人引述并感到委屈；这是说话者标签而非人格或关系事实。"
    },
    {
      "key": "m148-story-origin-pending",
      "meaning": "原表指向王宝钏寒窑故事/电视剧桥段及重播传播的源流，本包与补例未独立核实。",
      "usage_function": "可能用典背景，不能凭现代并用关系反推出准确作品、年数或首发日。"
    }
  ],
  "boundary_notes": [
    "恋爱脑是一种评价标签，不是诊断；前夫/亡夫/老公也可能是粉丝或亲昵称呼，不能确认为现实婚姻。",
    "四补例说明词语的语用对应，不证明恋爱脑与挖野菜完全同义，也不证明所有恋爱投入都低价值/无回报。",
    "本次未完整审阅m055原定义及主包，不在此10词稿跨限域建m055关系；父agent可另做双端义项复核。",
    "原表日期源于Excel数值44835的转换，不能将2022-10-01当精确起源日；剧名、十八年和重播机制均待核。",
    "食材推广中的降血糖血脂等不是本稿医学/营养结论，未据推广给出食用建议。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "original_meaning",
      "proposal": "先列普通采野菜动作，将影视桥段分为待核用典来源，不用特定剧情替代字面本义。",
      "reason": "主包有挖魔芋比较、付费挖笋体验和野菜包子的直接普通用法。"
    },
    {
      "field": "current_meaning",
      "proposal": "表述为说话者用来贬评被认为恋爱中过度投入的对象，不断言当事人确实放弃现实或毫无回报。",
      "reason": "补例包括影视/动画评论和被评价者的痛苦引述，均非现实婚恋事实核查。"
    },
    {
      "field": "period",
      "proposal": "日期转换结果与起源主张分别保留待核，避免伪精确到日。",
      "reason": "原表备注已说明日期序列待人工确认。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m148:current_meaning（为爱情牺牲现实、长期苦守子义；待B义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5261049307594771

```json
{
  "source_id": "5261049307594771",
  "url": "https://m.weibo.cn/detail/5261049307594771",
  "published_at": "2026-01-30T23:22:00+00:00",
  "published_date_shanghai": "2026-01-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "cecf739a6c03b62b8fa9c4c5bf254ff2545d5f8890997d245066d42f554c56b9",
  "frozen_body_chars": 57,
  "excerpt_start": 0,
  "excerpt_end": 57,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "恋爱脑，就是小鸟也得去挖野菜！#动画  #安利  #细思极恐#微博VC计划# Lshcgffshyh的微博视频 ​",
  "id": "ctx-b844a96b91fea1832a671ca655c87ef106c027160f77efc6f94af0d3298fd2ba",
  "kind": "saved_context",
  "excerpt_sha256": "cecf739a6c03b62b8fa9c4c5bf254ff2545d5f8890997d245066d42f554c56b9",
  "candidate_origins": [
    {
      "definition_id": "m055",
      "owner_ids": [
        "m055"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m046-m060.json",
      "packet_sha256": "b7028b79c34fbf4ba0edeb04df592e790c2d5a878621a38b1d5b527951e61102"
    },
    {
      "definition_id": "m055",
      "owner_ids": [
        "m055",
        "m148"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m055": [
    {
      "source_id": "5261049307594771",
      "reading": "网络义",
      "reason": "恋爱脑小鸟也得挖野菜，明确关联爱情与受苦讥讽。 补读复核：与主包同一小鸟例，明确两个表达的关联，复读不累加独立证据。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-b844a96b91fea1832a671ca655c87ef106c027160f77efc6f94af0d3298fd2ba",
      "compiler_variant_id": "reading-4f7c90d0c37c00aaf4bcb699f63d0aa99d52b169bea4b0d29cc6633fbd3dbc1d"
    }
  ],
  "m148": [
    {
      "source_id": "5261049307594771",
      "definition_ids": [
        "m148"
      ],
      "reading": "网络义",
      "reason": "动画话语说恋爱脑就是小鸟也得挖野菜，将该标签套到动物角色，不是报告真实鸟类采集行为。",
      "supports_sense_keys": [
        "m148-romantic-sacrifice-label"
      ],
      "core_relation_evidence": false,
      "overlaps_primary": false,
      "source_binding": {
        "source_id": "5261049307594771",
        "url": "https://m.weibo.cn/detail/5261049307594771",
        "published_date_shanghai": "2026-01-31",
        "excerpt_is_full_frozen_body": true,
        "excerpt": "恋爱脑，就是小鸟也得去挖野菜！#动画  #安利  #细思极恐#微博VC计划# Lshcgffshyh的微博视频 ​",
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m055 恋爱脑 / also_matches m148",
        "date_precision_shown_in_reading": "day",
        "original_minute_precision_not_read": true,
        "excerpt_chars": 57,
        "excerpt_sha256": "cecf739a6c03b62b8fa9c4c5bf254ff2545d5f8890997d245066d42f554c56b9",
        "full_body_hash_computed_from_displayed_text": "cecf739a6c03b62b8fa9c4c5bf254ff2545d5f8890997d245066d42f554c56b9"
      },
      "evidence_id": "ctx-b844a96b91fea1832a671ca655c87ef106c027160f77efc6f94af0d3298fd2ba",
      "compiler_variant_id": "reading-c5a9a3e861818f97f80605e5fe9852de6f176d660254c6eb5a622e45b66ccab6"
    }
  ]
}
```

#### 显式source_id：5227926994034028

```json
{
  "source_id": "5227926994034028",
  "url": "https://m.weibo.cn/detail/5227926994034028",
  "published_at": "2025-10-31T13:46:00+00:00",
  "published_date_shanghai": "2025-10-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "3cf90958a6b02936852361bbbe37535cc25ba6620423eaa5a9d647ca5f1ac2ed",
  "frozen_body_chars": 43,
  "excerpt_start": 0,
  "excerpt_end": 43,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "恋爱脑全部都给我发配去挖野菜！#电影小倩#微博VC计划# L常炳禄工作室的微博视频 ​",
  "id": "ctx-677693b3a7363c0168a564f39e6b13d62dcfc2dabbbaf224ee02d754ba246e57",
  "kind": "saved_context",
  "excerpt_sha256": "3cf90958a6b02936852361bbbe37535cc25ba6620423eaa5a9d647ca5f1ac2ed",
  "candidate_origins": [
    {
      "definition_id": "m055",
      "owner_ids": [
        "m055",
        "m148"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m055": [
    {
      "source_id": "5227926994034028",
      "reading": "网络义",
      "reason": "把恋爱脑发配挖野菜作为电影玩笑，明确惩罚/受苦式语用联系，但未读视频情节。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-677693b3a7363c0168a564f39e6b13d62dcfc2dabbbaf224ee02d754ba246e57",
      "compiler_variant_id": "reading-bac5f32459e8f7a933871a41abe4fa22027e291ddf99f8e5ef46c09d20717541"
    }
  ],
  "m148": [
    {
      "source_id": "5227926994034028",
      "definition_ids": [
        "m148"
      ],
      "reading": "网络义",
      "reason": "把恋爱脑发配去挖野菜，明确为对感情投入者的惩戒式贬评，电影标签不证明原剧情或真正采菜。",
      "supports_sense_keys": [
        "m148-romantic-sacrifice-label"
      ],
      "core_relation_evidence": false,
      "overlaps_primary": false,
      "source_binding": {
        "source_id": "5227926994034028",
        "url": "https://m.weibo.cn/detail/5227926994034028",
        "published_date_shanghai": "2025-10-31",
        "excerpt_is_full_frozen_body": true,
        "excerpt": "恋爱脑全部都给我发配去挖野菜！#电影小倩#微博VC计划# L常炳禄工作室的微博视频 ​",
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m055 恋爱脑 / also_matches m148",
        "date_precision_shown_in_reading": "day",
        "original_minute_precision_not_read": true,
        "excerpt_chars": 43,
        "excerpt_sha256": "3cf90958a6b02936852361bbbe37535cc25ba6620423eaa5a9d647ca5f1ac2ed",
        "full_body_hash_computed_from_displayed_text": "3cf90958a6b02936852361bbbe37535cc25ba6620423eaa5a9d647ca5f1ac2ed"
      },
      "evidence_id": "ctx-677693b3a7363c0168a564f39e6b13d62dcfc2dabbbaf224ee02d754ba246e57",
      "compiler_variant_id": "reading-989efa0deab8b588d9319e812b6717491fe3b79f1bac004f3a3cd9158ef708fd"
    }
  ]
}
```

#### 显式source_id：5326736336095850

```json
{
  "source_id": "5326736336095850",
  "url": "https://m.weibo.cn/detail/5326736336095850",
  "published_at": "2026-07-31T05:39:00+00:00",
  "published_date_shanghai": "2026-07-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "7de052ddf2bfffac6d7373c80a089c7023dc9c39b0778e4ccaf6f5ca7d18118b",
  "frozen_body_chars": 19,
  "excerpt_start": 0,
  "excerpt_end": 19,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "这慕容清峄挖野菜去吧恋爱脑程度神了 ​",
  "id": "ctx-7abc98e0fbbf1929342f9abe8170f0459a7d7a64234461d409633b4d1831113d",
  "kind": "saved_context",
  "excerpt_sha256": "7de052ddf2bfffac6d7373c80a089c7023dc9c39b0778e4ccaf6f5ca7d18118b",
  "candidate_origins": [
    {
      "definition_id": "m055",
      "owner_ids": [
        "m055",
        "m148"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m055": [
    {
      "source_id": "5326736336095850",
      "reading": "网络义",
      "reason": "人物恋爱脑程度神了所以挖野菜去，关联爱情执着和受苦戏谑。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-7abc98e0fbbf1929342f9abe8170f0459a7d7a64234461d409633b4d1831113d",
      "compiler_variant_id": "reading-bc55c7e790be698f28610f45a69e9e84427b8d4b35e000270171135b676f5821"
    }
  ],
  "m148": [
    {
      "source_id": "5326736336095850",
      "definition_ids": [
        "m148"
      ],
      "reading": "网络义",
      "reason": "对慕容清峄说挖野菜去吧并紧接恋爱脑程度神了，直接关联恋爱投入的贬评；不认定真实人格或爱情结果。",
      "supports_sense_keys": [
        "m148-romantic-sacrifice-label"
      ],
      "core_relation_evidence": false,
      "overlaps_primary": false,
      "source_binding": {
        "source_id": "5326736336095850",
        "url": "https://m.weibo.cn/detail/5326736336095850",
        "published_date_shanghai": "2026-07-31",
        "excerpt_is_full_frozen_body": true,
        "excerpt": "这慕容清峄挖野菜去吧恋爱脑程度神了 ​",
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m055 恋爱脑 / also_matches m148",
        "date_precision_shown_in_reading": "day",
        "original_minute_precision_not_read": true,
        "excerpt_chars": 19,
        "excerpt_sha256": "7de052ddf2bfffac6d7373c80a089c7023dc9c39b0778e4ccaf6f5ca7d18118b",
        "full_body_hash_computed_from_displayed_text": "7de052ddf2bfffac6d7373c80a089c7023dc9c39b0778e4ccaf6f5ca7d18118b"
      },
      "evidence_id": "ctx-7abc98e0fbbf1929342f9abe8170f0459a7d7a64234461d409633b4d1831113d",
      "compiler_variant_id": "reading-1793fee37cceb3f6623ea29197214f51d74137a87cb6e21dabff685ed44dfb0a"
    }
  ]
}
```

#### 显式source_id：5348908484267901

```json
{
  "source_id": "5348908484267901",
  "url": "https://m.weibo.cn/detail/5348908484267901",
  "published_at": "2026-09-30T10:03:00+00:00",
  "published_date_shanghai": "2026-09-30",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "474e6b0f3f35b71c237af40a45423cd0eae2a586ce0185faa1d1c70d42701f5f",
  "frozen_body_chars": 149,
  "excerpt_start": 0,
  "excerpt_end": 149,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "我说我想前夫 没说我想亡夫啊而且那是气话，因为我现在爱我老公得要治好恋爱脑只能全切呀我想和老公有以后想好好的，但是大眼一直在整我，我也想让我老公看到我的产出和老公漂亮的现场可是我一想到自己这样像被一个人评价的“挖野菜”我就想哭，我气得鼻子都酸了，我怕不被老公看见怕不被老公肯定所以这些都是气话啊啊啊",
  "id": "ctx-05547b787c9c688ce532367d0fa869833ddc99ce54290cc39073a34cd310d0cc",
  "kind": "saved_context",
  "excerpt_sha256": "474e6b0f3f35b71c237af40a45423cd0eae2a586ce0185faa1d1c70d42701f5f",
  "candidate_origins": [
    {
      "definition_id": "m055",
      "owner_ids": [
        "m055",
        "m148"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m055": [
    {
      "source_id": "5348908484267901",
      "reading": "网络义",
      "reason": "害怕不被偶像看到肯定，自称恋爱脑并痛苦于被评挖野菜；这是同一付出姿态的两种标签，不是作者赞同所有批评。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-05547b787c9c688ce532367d0fa869833ddc99ce54290cc39073a34cd310d0cc",
      "compiler_variant_id": "reading-2a075b8b66073412419394f142ffad894d47298f588c4b05a6f7253547a03ee5"
    }
  ],
  "m148": [
    {
      "source_id": "5348908484267901",
      "definition_ids": [
        "m148"
      ],
      "reading": "引用讨论",
      "reason": "作者引述自己被别人评价挖野菜并想哭，结合恋爱脑、怕不被看见肯定等投入话语，支持会令受评者受伤的关系标签；不确证现实婚姻，也不把他人评价写成作者主动骂人。",
      "supports_sense_keys": [
        "m148-romantic-sacrifice-label"
      ],
      "core_relation_evidence": false,
      "overlaps_primary": false,
      "source_binding": {
        "source_id": "5348908484267901",
        "url": "https://m.weibo.cn/detail/5348908484267901",
        "published_date_shanghai": "2026-09-30",
        "excerpt_is_full_frozen_body": true,
        "excerpt": "我说我想前夫 没说我想亡夫啊而且那是气话，因为我现在爱我老公得要治好恋爱脑只能全切呀我想和老公有以后想好好的，但是大眼一直在整我，我也想让我老公看到我的产出和老公漂亮的现场可是我一想到自己这样像被一个人评价的“挖野菜”我就想哭，我气得鼻子都酸了，我怕不被老公看见怕不被老公肯定所以这些都是气话啊啊啊",
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m055 恋爱脑 / also_matches m148",
        "date_precision_shown_in_reading": "day",
        "original_minute_precision_not_read": true,
        "excerpt_chars": 149,
        "excerpt_sha256": "474e6b0f3f35b71c237af40a45423cd0eae2a586ce0185faa1d1c70d42701f5f",
        "full_body_hash_computed_from_displayed_text": "474e6b0f3f35b71c237af40a45423cd0eae2a586ce0185faa1d1c70d42701f5f"
      },
      "evidence_id": "ctx-05547b787c9c688ce532367d0fa869833ddc99ce54290cc39073a34cd310d0cc",
      "compiler_variant_id": "reading-4b9dda60dd2585e017d49809815fa28146a5b8f79f25839156ad9e3a705451ed"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 17. m066 → m096

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m096",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m096:current_meaning（对应network，待另一组义项键对齐）",
  "claim": "嘉豪作为故作深沉少年人设的重复记录；具体创作来源尚未核实。",
  "rationale": "AI对读两个原始定义的词形和限定义项，判为资料层重复，不把同类别、同侮辱功能当证据。high仅指重复识别把握，不代表网络起源获证。",
  "catalog_basis": [
    "m066.name: 嘉豪",
    "m066.current_meaning: 中二装X少年的代称",
    "m096.name: 嘉豪",
    "m096.current_meaning: 指代班级显眼包，自我感觉优越、故作深沉爱装的中学生形象"
  ],
  "source_ids": [
    "5315657654865514",
    "5338126252771202"
  ],
  "external_urls": [],
  "counterexample_or_limit": "只建议资料去重或明确义项映射，不自动删除原定义，不合并不同本义/专名，不把重复样本当独立频数。跨组目标需另一审阅者对齐义项键。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-a40e70994cacf5cd4f04937dbf04269a7bc3b3af37aac71cb4e330669546633e",
  "input": "artifacts/semantic-review-20261029/review-a.json",
  "input_sha256": "1235857cd039b62b9cc42e7ecab06009a893ce2231fede96075bdc5fdc821923",
  "source_definition": "m066",
  "ordinal": 0
}
```

### source端原条目与原研读：m066

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m066",
  "name": "嘉豪",
  "aliases": [
    "嘉豪"
  ],
  "category": "身份与群体标签",
  "mechanism": "抖音\"政阳不是羊\"教室模仿Alan Walker虚空打碟，标签被误打成\"嘉豪\"",
  "period": "2024",
  "original_meaning": "常见男生名字",
  "current_meaning": "中二装X少年的代称",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 68
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m066",
  "reading_summary": "嘉豪在本轮确实被说成一个梗，并用于某类男性/造型玩笑；但具体黑口罩、虚空打碟、误标签成因均未由正文证实。姓名尊重话术本身也被转用于艺声。",
  "senses": [
    {
      "key": "literal",
      "meaning": "常见人名嘉豪",
      "usage_function": "人物/账户指称"
    },
    {
      "key": "network",
      "meaning": "原表所称中二、故作深沉爱装的少年人设标签",
      "usage_function": "调侃造型/表现，具体特征待更多上下文"
    }
  ],
  "boundary_notes": [
    "嘉豪是真名时不得按梗攻击。",
    "嘉欣同帖只证明配对使用线索，不证明衍生先后或性别角色定义。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "mechanism",
      "proposal": "政阳不是羊、误打标签的精确因果改为待核。",
      "reason": "正文没有原视频/创作者说明，m096也只是另一词表说法。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m096

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m096",
  "name": "嘉豪",
  "aliases": [
    "嘉豪"
  ],
  "category": "网络亚文化",
  "mechanism": "黑衣黑口罩中学生短视频爆火，衍生“嘉豪宇宙”",
  "period": "2024-2025",
  "original_meaning": "普通男生人名",
  "current_meaning": "指代班级显眼包，自我感觉优越、故作深沉爱装的中学生形象",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 98
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m096",
  "reading_summary": "嘉豪出现于未展开的配图指称、泛化句男人至死是嘉豪，以及借尊重真名为铺垫、改称艺声的转折玩笑。可见名字被标签化/套用，但黑衣口罩、中学生、爱装等具体人设均未在文字中展开。",
  "senses": [
    {
      "key": "m096-personal-name",
      "meaning": "嘉豪可作为个人名字或账号名的一部分；不能因同名推定人设。",
      "usage_function": "普通称名，与梗化标签应分开。"
    },
    {
      "key": "m096-type-label",
      "meaning": "把嘉豪从个人名字泛化为某种人物类型的标签或梗称。",
      "usage_function": "套句概括、替换人名的玩笑；本包能见标签化，不能据此确定全部人设属性。"
    }
  ],
  "boundary_notes": [
    "男人至死是嘉豪是发帖者的泛化戏语，不是关于男性群体的事实结论。",
    "艺声例先提出尊重名字再转说应叫艺声，不能只截前半当严肃反梗宣言，也不能以此确定艺声实际性格。",
    "原表同名条目需保留来源行并全项目去重，本次不臆测另一ID、不外读另一原定义。",
    "m096一例连提嘉豪/嘉欣，m097主包却主要是李嘉欣/钟嘉欣等人名；未说明两端人设与对照维度，不据都来了/也该来了建立衍生、同指或性别对照边。",
    "黑衣黑口罩、中学生、2024–2025、嘉豪宇宙的传播链未由已读文字独立核实。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "把可观察的人名标签化与具体爱装中学生形象分开；后者标待核，不给实际同名者附加性格。",
      "reason": "两例有套句/换名机制，未描述衣着年龄或行为细节。"
    },
    {
      "field": "mechanism/period",
      "proposal": "视频形象与年份待核，禁止借配图链接假装已看原视频。",
      "reason": "三个短句依赖缺失指示对象，无可读原始来源。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m096:current_meaning（对应network，待另一组义项键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5315657654865514

```json
{
  "source_id": "5315657654865514",
  "url": "https://m.weibo.cn/detail/5315657654865514",
  "published_at": "2026-06-30T15:56:00+00:00",
  "published_date_shanghai": "2026-06-30",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "c83b853ee5d7cf9f277c217dd1b50e9fe68c81a91f11ec24af13f03c2272e91a",
  "frozen_body_chars": 11,
  "excerpt_start": 0,
  "excerpt_end": 11,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "男人至死是嘉豪…… ​",
  "id": "ctx-cafee25a59522b440f38412371ebe27c43d574cfa2128d68eefa251c3b12959f",
  "kind": "saved_context",
  "excerpt_sha256": "c83b853ee5d7cf9f277c217dd1b50e9fe68c81a91f11ec24af13f03c2272e91a",
  "candidate_origins": [
    {
      "definition_id": "m066",
      "owner_ids": [
        "m066"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    },
    {
      "definition_id": "m096",
      "owner_ids": [
        "m096"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m091-m105.json",
      "packet_sha256": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m066": [
    {
      "source_id": "5315657654865514",
      "reading": "网络义",
      "reason": "男人至死是嘉豪，把姓名泛化为男性人设。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-cafee25a59522b440f38412371ebe27c43d574cfa2128d68eefa251c3b12959f",
      "compiler_variant_id": "reading-8f300f89cecbdc01dc8e570626c929e5338053ef8066b13964dbfe9cf2311f39"
    }
  ],
  "m096": [
    {
      "source_id": "5315657654865514",
      "reading": "网络义",
      "reason": "男人至死是嘉豪把专名放进泛指类型判断，可支持人名标签化套句；具体属性仍未知，不认可性别概括。",
      "supports_sense_keys": [
        "m096-type-label"
      ],
      "source_binding": {
        "source_id": "5315657654865514",
        "url": "https://m.weibo.cn/detail/5315657654865514",
        "published_at": "2026-06-30T15:56:00+00:00",
        "published_date_shanghai": "2026-06-30",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "c83b853ee5d7cf9f277c217dd1b50e9fe68c81a91f11ec24af13f03c2272e91a",
        "frozen_body_chars": 11,
        "excerpt_start": 0,
        "excerpt_end": 11,
        "excerpt_is_full_frozen_body": true,
        "matched_literal": "嘉豪",
        "matched_start": 5,
        "matched_end": 7,
        "excerpt": "男人至死是嘉豪…… ​",
        "packet": "artifacts/semantic-review-20261029/packet-m091-m105.json",
        "packet_sha256": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3",
        "excerpt_sha256": "c83b853ee5d7cf9f277c217dd1b50e9fe68c81a91f11ec24af13f03c2272e91a",
        "selection_is_semantic_judgement": false
      },
      "evidence_id": "ctx-cafee25a59522b440f38412371ebe27c43d574cfa2128d68eefa251c3b12959f",
      "compiler_variant_id": "reading-8bac60429dea58666d690ef19323fbf3b526fb9e7a93dc8295522cc601ffb0ba"
    }
  ]
}
```

#### 显式source_id：5338126252771202

```json
{
  "source_id": "5338126252771202",
  "url": "https://m.weibo.cn/detail/5338126252771202",
  "published_at": "2026-08-31T15:58:00+00:00",
  "published_date_shanghai": "2026-08-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "513ef86050b5d92fceb8baa841135428ac26cd7c8e574305dca5224250373c32",
  "frozen_body_chars": 71,
  "excerpt_start": 0,
  "excerpt_end": 71,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "艺声有你超话  我觉得嘉豪这个梗一点都不好笑，你们一点都没有考虑到万一真的有人叫嘉豪呢，能不能对别人的名字尊重一点？所以我觉得应该叫艺声 ​",
  "id": "ctx-e381478b082497c7b5ed266e3bca4797cdfc854167e77e92c95d56ed529d16e5",
  "kind": "saved_context",
  "excerpt_sha256": "513ef86050b5d92fceb8baa841135428ac26cd7c8e574305dca5224250373c32",
  "candidate_origins": [
    {
      "definition_id": "m066",
      "owner_ids": [
        "m066"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m061-m075.json",
      "packet_sha256": "bf9b659f443ca9d821c2eedea1908007dab7d106982c824eafbbc2d63081e2c3"
    },
    {
      "definition_id": "m096",
      "owner_ids": [
        "m096"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m091-m105.json",
      "packet_sha256": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m066": [
    {
      "source_id": "5338126252771202",
      "reading": "引用讨论",
      "reason": "明确嘉豪这个梗与真姓名区别，末句转艺声为玩笑；不证明起源。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-e381478b082497c7b5ed266e3bca4797cdfc854167e77e92c95d56ed529d16e5",
      "compiler_variant_id": "reading-a2d610cb76b995251a96b7516cc152d47c9e8e4f2793f4e029708af5a5b1c9a2"
    }
  ],
  "m096": [
    {
      "source_id": "5338126252771202",
      "reading": "引用讨论",
      "reason": "明确谈嘉豪这个梗并提出可能有人真叫嘉豪，最后转称艺声形成换名笑点，支持真名/标签之分，不证艺声性格。",
      "supports_sense_keys": [
        "m096-personal-name",
        "m096-type-label"
      ],
      "source_binding": {
        "source_id": "5338126252771202",
        "url": "https://m.weibo.cn/detail/5338126252771202",
        "published_at": "2026-08-31T15:58:00+00:00",
        "published_date_shanghai": "2026-08-31",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "513ef86050b5d92fceb8baa841135428ac26cd7c8e574305dca5224250373c32",
        "frozen_body_chars": 71,
        "excerpt_start": 0,
        "excerpt_end": 71,
        "excerpt_is_full_frozen_body": true,
        "matched_literal": "嘉豪",
        "matched_start": 12,
        "matched_end": 14,
        "excerpt": "艺声有你超话  我觉得嘉豪这个梗一点都不好笑，你们一点都没有考虑到万一真的有人叫嘉豪呢，能不能对别人的名字尊重一点？所以我觉得应该叫艺声 ​",
        "packet": "artifacts/semantic-review-20261029/packet-m091-m105.json",
        "packet_sha256": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3",
        "excerpt_sha256": "513ef86050b5d92fceb8baa841135428ac26cd7c8e574305dca5224250373c32",
        "selection_is_semantic_judgement": false
      },
      "evidence_id": "ctx-e381478b082497c7b5ed266e3bca4797cdfc854167e77e92c95d56ed529d16e5",
      "compiler_variant_id": "reading-616de6606f582656881df4cce6b4f4dcaa9a621fa89fb071ca882127565a13e1"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 18. m083 → m084

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m084",
  "type": "near_meaning",
  "source_sense": "m083-self-contradiction",
  "target_sense": "m084-reversal",
  "claim": "在明确先拒绝或否定、后来接受或喜欢的叙事中，真香与自我打脸可概括同一立场反转。",
  "rationale": "补读5249954526269549以打脸以及真香现场紧接前期找女人结婚/后期只能跟我结婚；5250063746211445从最讨厌男扮女装到无法移开视线后称真香打脸。具体前后变化而非简单同帖出现支撑局部近似；本稿已读两端完整条目。",
  "catalog_basis": [
    "m083.current_meaning含自我矛盾",
    "m084.current_meaning含嘴上拒绝、自我打脸"
  ],
  "source_ids": [
    "5249954526269549",
    "5250063746211445"
  ],
  "external_urls": [],
  "counterexample_or_limit": "打脸可指外部驳斥、违背购物计划或身体击打，未必后来喜欢；真香又可只赞商品好用或食物香。改说自我打脸会弱化接受/喜欢的结局，改说真香会强化它。两例是作品推荐的叙述，不验证作品原文或王境泽起源；书名与标签并列两补例不作核心证据。",
  "confidence": "medium",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-af83e05c063264a8d6cad490392982c9c1c89322345ba5869d84a337cc1b6456",
  "input": "artifacts/semantic-review-20261029/recovery-b076-090.json",
  "input_sha256": "29736dad977a2d65b1fc2b4f909820068ad53ec12e61ff8c333aabdd2ec5c87b",
  "source_definition": "m083",
  "ordinal": 0
}
```

### source端原条目与原研读：m083

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m083",
  "name": "打脸",
  "aliases": [
    "打脸"
  ],
  "category": "网络亚文化",
  "mechanism": "被事实反驳像被打耳光",
  "period": "2015",
  "original_meaning": "扇耳光",
  "current_meaning": "言行被事实推翻、自我矛盾",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 85
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m083",
  "reading_summary": "本包支持被证据/后来表现反驳，以及自己后来的行为违背先前说法；两者并非都先拒后接受。另需分出打人不打脸俗语里的脸部击打和小说爽点标签。补读两段具体剧情可支持与真香的限定义项近似，不以共现本身造边。",
  "senses": [
    {
      "key": "m083-hit-face",
      "meaning": "击打脸部。",
      "usage_function": "普通身体动作，亦进入打人不打脸等劝诫俗语；引用不意味着实际动手。"
    },
    {
      "key": "m083-refutation",
      "meaning": "某人的说法、判断或自我形象被证据、结果或他人表现反驳而难堪。",
      "usage_function": "形容驳倒质疑、挫败傲慢，也可作小说反击爽点标签。"
    },
    {
      "key": "m083-self-contradiction",
      "meaning": "自己后来的言行推翻或违反自己先前的表态、预期。",
      "usage_function": "自嘲反复改变决定或旁观角色立场反转；未必由拒绝变喜欢。"
    }
  ],
  "boundary_notes": [
    "打人不打脸属俗语引用，不能当现实暴力事件。",
    "打脸虐渣推荐标签不独证某段角色改变偏好；小说描述的攻击也不等于博主意图。",
    "普通击打、他人驳斥及自我反转均不与真香全域等同。",
    "原表2015未核，网络义的隐喻可解释不等于来源时间已证。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "分列外部事实/表现反驳与自我违背先前表态两义，注明其与真香只在先拒后接受上重合。",
      "reason": "CP期待证实、反复买衣服和补读恋爱剧情涉及不同主语及反转方式。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "m083-self-contradiction",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m084

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m084",
  "name": "真香",
  "aliases": [
    "真香"
  ],
  "category": "网络亚文化",
  "mechanism": "王境泽\"真香\"打脸名场面",
  "period": "2018",
  "original_meaning": "饭菜很香",
  "current_meaning": "嘴上拒绝、身体很诚实，自我打脸",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 86
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m084",
  "reading_summary": "需要分开食物真香、先否定后认可的真香，以及未见先前拒绝的好用/值得赞语。包内商品广告从心动到真香没有拒绝阶段；关于曾经调侃者改观的叙述和两条定向补例支持反转义，但不核实文章中全部事实或起源。",
  "senses": [
    {
      "key": "m084-fragrant",
      "meaning": "气味香、食物好吃或吃得香的日常赞叹。",
      "usage_function": "感官或进食评价，不需先有拒绝。"
    },
    {
      "key": "m084-reversal",
      "meaning": "先前拒绝、否定或不看好，后来接受、喜欢或认可。",
      "usage_function": "自嘲或调侃立场改变，突出此前表态与后来选择相反。"
    },
    {
      "key": "m084-approval",
      "meaning": "对非食物对象的好用、好看、划算或体验满意作肯定评价，不必叙明先前拒绝。",
      "usage_function": "推荐、种草和体验赞叹；不自动归为自我打脸。"
    }
  ],
  "boundary_notes": [
    "王境泽名场面及2018来自原表，未打开原视频或来源核验。",
    "被引用的评论真香只支持文章采用这一叙述，不证明人物经历和成绩全部真实。",
    "标题、拟结尾建议和广告分别是命名、构思与营销，不作现实态度转变事实。",
    "仅在m083自我反转的受限语境提一条近义候选，未新增反向重复边或衍生来源边。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "保留先拒后认可义，另列非食物好用/值得的肯定义，分开日常香味/好吃。",
      "reason": "耳机广告从一开始心动到体验满意，无拒绝；煲仔饭例是进食赞叹。"
    },
    {
      "field": "mechanism",
      "proposal": "王境泽名场面与2018保留原记录并注明源流待核。",
      "reason": "本包使用片段与补例均不是该起源的独立史料。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "m084-reversal",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5249954526269549

```json
{
  "source_id": "5249954526269549",
  "url": "https://m.weibo.cn/detail/5249954526269549",
  "published_at": "2025-12-31T08:36:00+00:00",
  "published_date_shanghai": "2025-12-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "5a4cc781fd0afc117605feeae3288083cd06459cbe186e0620b52780f6cbcc68",
  "frozen_body_chars": 266,
  "excerpt_start": 0,
  "excerpt_end": 266,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "下午好呀~📚《黄金笼 》by夜很贫瘠 (🌸简体番+七夕番外 番外全)占有🐟️很强的隐忍风批哥哥 x 混血美人病弱钓系弟弟谷壳/年上/微墙纸/He--来看，谷壳经典名著！strong哥的追爱之旅！打脸以及真香现场，前期：你应该找个女人结婚，后期：你只能跟我结婚！前期哥超能装，面对弟弟的告白，表面冷静克制，毫不在意，一巴掌掀翻在地,其实内心疯狂挣扎，自己能把自己逼疯了(真疯，需要吃药的那种）直到看弟弟和别人亲近，装不住了，开始疯出表面，直接把弟弟抓回来关进小嗨屋，弟弟的巴掌打在脸上跟兴奋剂一样。“消气了吗。” “没消气再打...”",
  "id": "ctx-3815441bf499463cb1473ed6436967eb6ea46fea8c0221ee34da2224b12801d2",
  "kind": "saved_context",
  "excerpt_sha256": "5a4cc781fd0afc117605feeae3288083cd06459cbe186e0620b52780f6cbcc68",
  "candidate_origins": [
    {
      "definition_id": "m083",
      "owner_ids": [
        "m083",
        "m084"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m083": [
    {
      "source_id": "5249954526269549",
      "definition_ids": [
        "m083",
        "m084"
      ],
      "source_file": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "url": "https://m.weibo.cn/detail/5249954526269549",
      "published_at": "2025-12-31T08:36:00+00:00",
      "frozen_body_sha256": "5a4cc781fd0afc117605feeae3288083cd06459cbe186e0620b52780f6cbcc68",
      "frozen_body_chars": 266,
      "excerpt_start": 0,
      "excerpt_end": 266,
      "reading": "引用讨论",
      "reason": "黄金笼推荐先用打脸以及真香现场，随后明说前期让弟弟找女人、后期只能跟哥哥结婚，具体反转支持两词局部近似；后文巴掌打在脸上另属击打，不拿它证明近义。",
      "supports_sense_keys": [
        "m083-self-contradiction"
      ],
      "evidence_id": "ctx-3815441bf499463cb1473ed6436967eb6ea46fea8c0221ee34da2224b12801d2",
      "compiler_variant_id": "reading-db98d9055f2101eb6c6835a9d3f5bc6778c0f6c68a1d034a88a94c8d15845981"
    }
  ],
  "m084": [
    {
      "source_id": "5249954526269549",
      "definition_ids": [
        "m083",
        "m084"
      ],
      "source_file": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "url": "https://m.weibo.cn/detail/5249954526269549",
      "published_at": "2025-12-31T08:36:00+00:00",
      "frozen_body_sha256": "5a4cc781fd0afc117605feeae3288083cd06459cbe186e0620b52780f6cbcc68",
      "frozen_body_chars": 266,
      "excerpt_start": 0,
      "excerpt_end": 266,
      "reading": "引用讨论",
      "reason": "黄金笼推荐先用打脸以及真香现场，随后明说前期让弟弟找女人、后期只能跟哥哥结婚，具体反转支持两词局部近似；后文巴掌打在脸上另属击打，不拿它证明近义。",
      "supports_sense_keys": [
        "m084-reversal"
      ],
      "evidence_id": "ctx-3815441bf499463cb1473ed6436967eb6ea46fea8c0221ee34da2224b12801d2",
      "compiler_variant_id": "reading-cfe0dd858a00b1a401425268c2204cea8af4a680f7dbf968d4b27cf5fc11800e"
    }
  ]
}
```

#### 显式source_id：5250063746211445

```json
{
  "source_id": "5250063746211445",
  "url": "https://m.weibo.cn/detail/5250063746211445",
  "published_at": "2025-12-31T15:50:00+00:00",
  "published_date_shanghai": "2025-12-31",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "29c99946f99da52cf645f55d6e2d929df68e8ff95fa4228e40bda63993a88d87",
  "frozen_body_chars": 350,
  "excerpt_start": 57,
  "excerpt_end": 350,
  "excerpt_is_full_frozen_body": false,
  "excerpt": "💞命运开的玩笑，往往是感情的开始： 童星龙马小时候拍广告，对一起工作的搭档“女生”一见钟情💘，念念不忘。十年后重逢，他意外发现一个惊天大秘密：“等等…你是南的？！” 他瞳孔地震当场石化…… 🤓濑名泉水天然呆宅男漫画家，打小拥有一副可爱外表，因家族背景被迫拍婚礼广告假扮女孩，让龙马陷入了十年认知颠覆… 👦一条龙马顶流偶像，对泉水从难以接受“我最讨厌男扮女装”，到无法移开视线经常脑内循环泉水笑容…✅自我攻略达成：30%→100% 💞 🤣真香打脸，迎“南”而上💕。看完不得不感慨一句：白月光的鲨殇力不可小觑！ 🎬：《恋爱舞台 love stage》，古早番📊 全10集，🉑一口气爽快追完～",
  "id": "ctx-fbc3b43f7d7bb32483dd85831ab6b7ac94fa3e3b88d80463921349e72fc2a57c",
  "kind": "saved_context",
  "excerpt_sha256": "70c83236198c723d3a68184fec68e246a0aec50a756aaf53f74720f7496cef41",
  "candidate_origins": [
    {
      "definition_id": "m083",
      "owner_ids": [
        "m083",
        "m084"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m083": [
    {
      "source_id": "5250063746211445",
      "definition_ids": [
        "m083",
        "m084"
      ],
      "source_file": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "url": "https://m.weibo.cn/detail/5250063746211445",
      "published_at": "2025-12-31T15:50:00+00:00",
      "frozen_body_sha256": "29c99946f99da52cf645f55d6e2d929df68e8ff95fa4228e40bda63993a88d87",
      "frozen_body_chars": 350,
      "excerpt_start": 57,
      "excerpt_end": 350,
      "reading": "引用讨论",
      "reason": "恋爱舞台推荐从最讨厌男扮女装、难以接受写到无法移开视线，再称真香打脸；同一角色先拒后喜欢而非单纯并列是关系依据，不核验作品原文。",
      "supports_sense_keys": [
        "m083-self-contradiction"
      ],
      "evidence_id": "ctx-fbc3b43f7d7bb32483dd85831ab6b7ac94fa3e3b88d80463921349e72fc2a57c",
      "compiler_variant_id": "reading-bb6e8f540fc8a7d6591d9c087ecddb4ee32f1aa18be464f513579c304f98d763"
    }
  ],
  "m084": [
    {
      "source_id": "5250063746211445",
      "definition_ids": [
        "m083",
        "m084"
      ],
      "source_file": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "url": "https://m.weibo.cn/detail/5250063746211445",
      "published_at": "2025-12-31T15:50:00+00:00",
      "frozen_body_sha256": "29c99946f99da52cf645f55d6e2d929df68e8ff95fa4228e40bda63993a88d87",
      "frozen_body_chars": 350,
      "excerpt_start": 57,
      "excerpt_end": 350,
      "reading": "引用讨论",
      "reason": "恋爱舞台推荐从最讨厌男扮女装、难以接受写到无法移开视线，再称真香打脸；同一角色先拒后喜欢而非单纯并列是关系依据，不核验作品原文。",
      "supports_sense_keys": [
        "m084-reversal"
      ],
      "evidence_id": "ctx-fbc3b43f7d7bb32483dd85831ab6b7ac94fa3e3b88d80463921349e72fc2a57c",
      "compiler_variant_id": "reading-41e11bbe264983475f1832e7c11b8941e212211dfad959b2a456e8d72a6c9ca3"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 19. m116 → m117

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "source": "m116",
  "target": "m117",
  "source_sense": "m116-quotation",
  "target_sense": "m117-quotation",
  "type": "paired_quotation",
  "confidence": "high",
  "status": "candidate",
  "claim": "在已读文字中，两句被作为一组学腔调的台词或游戏中的成组语音引用。",
  "reason": "5237040109323673明确儿子看切片、天天学着腔调后接两句；5357867104472283明确前面说第一句到第二句就发笑，且就这两句突然来语音、就是想玩梗。两种文字线索均超出单纯同帖并列。",
  "source_ids": [
    "5237040109323673",
    "5357867104472283"
  ],
  "evidence_roles": [
    {
      "source_id": "5237040109323673",
      "scope": "supplementary_new",
      "role": "explicit_paired_imitation"
    },
    {
      "source_id": "5357867104472283",
      "scope": "primary_m117_and_supplementary_overlap",
      "role": "explicit_paired_game_quotation_count_once"
    }
  ],
  "limitations": [
    "仅限成组引用，不是同义、相互衍生、共同来源已核实或所有场景必须搭配。",
    "不确认具体电影/游戏原作、原演员、1991或2025年份、首创与最初传播。",
    "三条其他裸并列补充/主包例不独立升级关系；同一游戏评论跨阅读材料仅算一个源。",
    "父agent已有判断已读，但本候选依据实际正文线索；一致判断不构成人类独立验证，仍须逐边复核。"
  ]
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-4761b981182c17db45b31c6a2c3746c57c037767254c258526220c435616f1b1",
  "input": "artifacts/semantic-review-20261029/recovery-b106-120.json",
  "input_sha256": "af90464ab4c878a64c46f8e058881a4973691bbd852e5d81e9dc783c0a79df6a",
  "source_definition": "m116",
  "ordinal": 0
}
```

### source端原条目与原研读：m116

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m116",
  "name": "我要验牌",
  "aliases": [
    "我要验牌"
  ],
  "category": "事件与人物",
  "mechanism": "赌侠 2 台词，三国杀玩家翻红，全网二创",
  "period": "原片 1991，2025 爆火",
  "original_meaning": "电影赌桌台词，查验扑克牌",
  "current_meaning": "整活口头禅，检查、核验、挑漏洞，搭配“给我擦皮鞋”连用",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 118
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m116",
  "reading_summary": "我要验牌既可字面要求查验牌，也被借作对数字、身份或身体表现求核看的调侃。和给我擦皮鞋的成组模仿有两条明确文字线索：儿子学切片腔调，以及游戏剧情两句突然带语音并被称玩梗；裸并列不单独作关系证据。具体原片、角色、1991/2025均待核。",
  "senses": [
    {
      "key": "m116-card-check",
      "meaning": "字面要求检查牌的内容或状态。",
      "usage_function": "牌局中的查验请求；本包提及三国杀也不能自动证明发生实际验牌。"
    },
    {
      "key": "m116-playful-inspection",
      "meaning": "把验牌借用于对某项说法、次数、身份或外在表现要求看看/核实。",
      "usage_function": "表达不信、好奇或调侃式查验；不必每次都意在找漏洞，具体对象须靠语境。"
    },
    {
      "key": "m116-quotation",
      "meaning": "将我要验牌作为可模仿的台词，或与给我擦皮鞋成组引用。",
      "usage_function": "学腔调、移用语音和制造识梗笑点；关系仅限被文字说明的成组引用，不证明源流。"
    }
  ],
  "boundary_notes": [
    "你是小弟弟还是小妹妹与扯衣服的例子有窥看/身份调侃可能，不能代替当事人自我认同，更不推断真实身体、年龄或现场动作。",
    "四次最多的疑问体现核查态度，不核验所述次数。",
    "裸两句并列、同事三句清单或广告转发中的并排，不单独证明特定影视出处。",
    "原表赌侠2、1991、2025、三国杀翻红待核；同名记录未读另端不建duplicate_entry。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "区分检查/怀疑的情境借用与直接台词模仿；搭配关系仅表述已见成组引用。",
      "reason": "数字质疑、身份玩笑与学腔调具有不同功能，不可都释成挑漏洞。"
    },
    {
      "field": "mechanism/period",
      "proposal": "原片名、角色归属、1991及2025爆火标为原表源流待核。",
      "reason": "两条强成组例都未说明原片，且本次不访问媒体。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "m116-quotation",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m117

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m117",
  "name": "给我擦皮鞋",
  "aliases": [
    "给我擦皮鞋"
  ],
  "category": "事件与人物",
  "mechanism": "出自赌侠 2，和“我要验牌”配套台词",
  "period": "原片 1991，2025 爆火",
  "original_meaning": "电影赌神嚣张台词，命令对方擦鞋",
  "current_meaning": "抽象玩梗，夸张装逼、挑衅的搞笑台词",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 119
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m117",
  "reading_summary": "给我擦皮鞋有家人帮忙的真实擦鞋叙述，不能全标嚣张命令；也有网络中摆强势架子的命令式话语和明确游戏台词模仿。和我要验牌的候选仅在m116存一条，补例去重计数。",
  "senses": [
    {
      "key": "m117-shoe-care",
      "meaning": "替说话人擦拭皮鞋的实际动作，可作请求、命令或陈述的一部分。",
      "usage_function": "描述家务照料或服务，不天然含羞辱。"
    },
    {
      "key": "m117-dominance-taunt",
      "meaning": "以让别人给自己擦鞋的命令摆出高人一等姿态或进行挑衅。",
      "usage_function": "可用于调侃/嘲弄，也可能贬辱；是否真实命令及伤害意图须另看情境。"
    },
    {
      "key": "m117-quotation",
      "meaning": "把给我擦皮鞋当作被模仿/移用的台词，特定语境和我要验牌成组出现。",
      "usage_function": "学腔调、引用声音或剧情逗趣，不等于作者亲自要求现实对象服从。"
    }
  ],
  "boundary_notes": [
    "会给我擦皮鞋的会使全句成为家人照顾的陈述，不可截出词形当命令。",
    "林宥嘉给我擦皮鞋（拖孩）可能演出玩笑或实际互动，未看媒体不能确证。",
    "对不明对象的滚出来命令带贬斥姿态，不确认现实身份或把视频转发等同作者实际威胁。",
    "原表赌侠2、电影赌神角色归属、1991/2025仍待核；游戏评论仅证明用户识别两句玩梗。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "original_meaning/current_meaning",
      "proposal": "分列普通擦鞋服务、强势挑衅及台词引用，删去所有命中都搞笑装逼的泛化。",
      "reason": "一例赞家人照料，另一例在转述游戏语音，功能不同。"
    },
    {
      "field": "mechanism/period",
      "proposal": "把具体原片、角色和年代标为待核，不由paired_quotation候选反推。",
      "reason": "已读文字没有原片证据。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "m117-quotation",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5237040109323673

```json
{
  "source_id": "5237040109323673",
  "url": "https://m.weibo.cn/detail/5237040109323673",
  "published_at": "2025-11-25T17:18:00+00:00",
  "published_date_shanghai": "2025-11-26",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
  "frozen_body_chars": 28,
  "excerpt_start": 0,
  "excerpt_end": 28,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "儿子不知哪看过切片，天天学着腔调：我要验牌。给我擦皮鞋。",
  "id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
  "kind": "saved_context",
  "excerpt_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
  "candidate_origins": [
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116",
        "m117"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m116": [
    {
      "source_id": "5237040109323673",
      "definition_ids": [
        "m116",
        "m117"
      ],
      "reading": "引用讨论",
      "reason": "儿子不知哪看过切片、天天学着腔调后接两句，明确成组模仿的文字线索，独立支持paired_quotation；不知哪说明原片未指认。",
      "supports_sense_keys": [
        "m116-quotation"
      ],
      "core_relation_evidence": true,
      "overlaps_primary": false,
      "source_binding": {
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m116 我要验牌 / also_matches m117",
        "source_id": "5237040109323673",
        "url": "https://m.weibo.cn/detail/5237040109323673",
        "published_date_shanghai": "2025-11-26",
        "date_precision_shown_in_reading": "day",
        "excerpt_is_full_frozen_body": true,
        "excerpt_chars": 28,
        "excerpt_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
        "excerpt": "儿子不知哪看过切片，天天学着腔调：我要验牌。给我擦皮鞋。",
        "original_minute_precision_not_read": true,
        "full_body_hash_computed_from_displayed_text": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506"
      },
      "evidence_id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
      "compiler_variant_id": "reading-f8f13bddafe4fc89ce7fab180c05f333ec8258c9582876c741ee96395d838d32"
    }
  ],
  "m117": [
    {
      "source_id": "5237040109323673",
      "definition_ids": [
        "m116",
        "m117"
      ],
      "reading": "引用讨论",
      "reason": "儿子不知哪看过切片、天天学着腔调后接两句，明确成组模仿的文字线索，独立支持paired_quotation；不知哪说明原片未指认。",
      "supports_sense_keys": [
        "m117-quotation"
      ],
      "core_relation_evidence": true,
      "overlaps_primary": false,
      "source_binding": {
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m116 我要验牌 / also_matches m117",
        "source_id": "5237040109323673",
        "url": "https://m.weibo.cn/detail/5237040109323673",
        "published_date_shanghai": "2025-11-26",
        "date_precision_shown_in_reading": "day",
        "excerpt_is_full_frozen_body": true,
        "excerpt_chars": 28,
        "excerpt_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
        "excerpt": "儿子不知哪看过切片，天天学着腔调：我要验牌。给我擦皮鞋。",
        "original_minute_precision_not_read": true,
        "full_body_hash_computed_from_displayed_text": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506"
      },
      "evidence_id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
      "compiler_variant_id": "reading-ffaa109287ca4da80836fda02a4f26cc403c099a88c9b7cec4286cc81206059e"
    }
  ]
}
```

#### 显式source_id：5357867104472283

```json
{
  "source_id": "5357867104472283",
  "url": "https://m.weibo.cn/detail/5357867104472283",
  "published_at": "2026-10-25T03:22:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
  "frozen_body_chars": 142,
  "excerpt_start": 0,
  "excerpt_end": 142,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "前面说“我要验牌”还能勉强绷住，到“给我擦皮鞋”实在是蚌埠住了哈哈哈哈哈，小瓜超得意，而且你们居然真擦啊，连鞋擦都备好了，还好我有好好穿鞋进去没光脚据点首通特殊剧情本来没语音的，就这两句突然来语音了，燕子就是想玩梗，偷牌揭穿之后怎么还要打架清场的，江南西府四大恶霸据点都挺好玩 ​​​",
  "id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
  "kind": "saved_context",
  "excerpt_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
  "candidate_origins": [
    {
      "definition_id": "m117",
      "owner_ids": [
        "m117"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    },
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116",
        "m117"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m116": [
    {
      "source_id": "5357867104472283",
      "definition_ids": [
        "m116",
        "m117"
      ],
      "reading": "引用讨论",
      "reason": "同m117主包末例，文字明确游戏特殊剧情两句突然有语音并称玩梗，支持成组迁移引用；同源在补例重读不是第二份独立证据。",
      "supports_sense_keys": [
        "m116-quotation"
      ],
      "core_relation_evidence": true,
      "overlaps_primary": true,
      "source_binding": {
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m116 我要验牌 / also_matches m117",
        "source_id": "5357867104472283",
        "url": "https://m.weibo.cn/detail/5357867104472283",
        "published_date_shanghai": "2026-10-25",
        "date_precision_shown_in_reading": "day",
        "excerpt_is_full_frozen_body": true,
        "excerpt_chars": 142,
        "excerpt_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
        "excerpt": "前面说“我要验牌”还能勉强绷住，到“给我擦皮鞋”实在是蚌埠住了哈哈哈哈哈，小瓜超得意，而且你们居然真擦啊，连鞋擦都备好了，还好我有好好穿鞋进去没光脚据点首通特殊剧情本来没语音的，就这两句突然来语音了，燕子就是想玩梗，偷牌揭穿之后怎么还要打架清场的，江南西府四大恶霸据点都挺好玩 ​​​",
        "same_source_primary_definition_ids": [
          "m117"
        ],
        "primary_packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "primary_frozen_body_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d"
      },
      "evidence_id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
      "compiler_variant_id": "reading-840de8c35d77582b23b9dacd9f97aa2183769f842b1985b072fc58f7c3494a2e"
    }
  ],
  "m117": [
    {
      "source_id": "5357867104472283",
      "reading": "引用讨论",
      "reason": "评论游戏剧情明确两句突然有语音、就是想玩梗、第二句令人笑，是成组引用的直接文字线索；原片和年份仍无证明。此源与补例相同，仅计一次独立证据。",
      "supports_sense_keys": [
        "m117-quotation"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5357867104472283",
        "url": "https://m.weibo.cn/detail/5357867104472283",
        "published_at": "2026-10-25T03:22:00+00:00",
        "published_date_shanghai": "2026-10-25",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
        "frozen_body_chars": 142,
        "excerpt_start": 0,
        "excerpt_end": 142,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
        "matched_literal": "给我擦皮鞋"
      },
      "evidence_id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
      "compiler_variant_id": "reading-261febd0078c517953fb2135ab10cf9357c5a997a63561679353c9e6c90aa372",
      "compiler_explicit_resolution": {
        "definition_id": "m117",
        "source_id": "5357867104472283",
        "keep": {
          "input": "artifacts/semantic-review-20261029/recovery-b106-120.json",
          "field": "evidence_reviews",
          "position": 5
        },
        "reviewer": "ai-parent",
        "reason": "两次研读对同一完整正文的引用性质判断相容；保留较完整主包判读，重复补读只作为审计，不增加词内独立证据。"
      }
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 20. m123 → m116

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m116",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "catalog:m116:current_meaning（检查核验子义，待键对齐）",
  "claim": "两个原表条目重复收录我要验牌的核验玩笑义。",
  "rationale": "同词形且一条说检查核验挑漏洞，一条说要求证据/验证真实性；这是资料重叠识别，非起源验证。",
  "catalog_basis": [
    "m123.name: 我要验牌",
    "m123.current_meaning: 泛指不服气、要较真、要求展示证据或验证真实性的万能质疑句式，也可用于朋友AA、日常争论等场景。",
    "m123.mechanism: 电影《赌侠2：上海滩赌圣》中\"法国赌神\"的魔性法式中文腔和浮夸表演被网友翻出二次创作；游戏圈\"验牌\"场景进一步强化其\"要求核验、较真\"的用法。",
    "m116.name: 我要验牌",
    "m116.current_meaning: 整活口头禅，检查、核验、挑漏洞，搭配“给我擦皮鞋”连用",
    "m116.mechanism: 赌侠 2 台词，三国杀玩家翻红，全网二创"
  ],
  "source_ids": [
    "5293271551050408",
    "5337657501549189"
  ],
  "external_urls": [],
  "counterexample_or_limit": "两个资料的翻红年代不同；本义查牌和泛化核验需分义，不因重复条目相加频数或自动删除。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-cf67ef0d386fc594a86414434972d45fe417573cc46663615329842f98d26a69",
  "input": "artifacts/semantic-review-20261029/recovery-b121-135.json",
  "input_sha256": "8a94afb42358ecd3755e774deeb5d66d21adc8e1ad1a893002fa6dc4eb294f80",
  "source_definition": "m123",
  "ordinal": 0
}
```

### source端原条目与原研读：m123

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m123",
  "name": "我要验牌",
  "aliases": [
    "我要验牌"
  ],
  "category": "事件与人物",
  "mechanism": "电影《赌侠2：上海滩赌圣》中\"法国赌神\"的魔性法式中文腔和浮夸表演被网友翻出二次创作；游戏圈\"验牌\"场景进一步强化其\"要求核验、较真\"的用法。",
  "period": "台词出自1991年电影；\n网络翻红约2023年",
  "original_meaning": "电影中\"法国赌神\"的台词，原意是要求查看牌面。",
  "current_meaning": "泛指不服气、要较真、要求展示证据或验证真实性的万能质疑句式，也可用于朋友AA、日常争论等场景。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 125
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m123",
  "reading_summary": "我要验牌已从查牌句式被移用于身份、次数或展示的质疑玩笑，本包有小弟弟还是小妹妹及4次的明确非牌局框架。给我擦皮鞋一句可识别台词式复诵，但不凭并列证实原片、演员和翻红年份。 四条定向补例单列；其中儿童学腔调和游戏特设语音是成组模仿的明确文字线索。",
  "senses": [
    {
      "key": "literal",
      "meaning": "要求查验扑克牌或牌局内容",
      "usage_function": "游戏内查验"
    },
    {
      "key": "network",
      "meaning": "借验牌框架要求核实身份、内容或说法",
      "usage_function": "质疑、起哄、玩笑索证"
    },
    {
      "key": "quotation",
      "meaning": "将我要验牌作为固定台词复诵或模仿",
      "usage_function": "二创引用；特定原片待核"
    }
  ],
  "boundary_notes": [
    "身份核实玩笑可能含性别化/身体化暗示，但没图不能断言要求暴露身体。",
    "三国杀一例包含游戏名称，不能简单把所有牌局相关的验牌都归泛化义。",
    "与给我擦皮鞋的单句相连不能独立验证历史同源；本次不提shared_origin。",
    "补例可支持paired_quotation；这只是观察到的成组引用关系，不是对原电影、角色或首创年份的外部验证。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "将万能质疑句式改为可作戏谑性核验诉求，区分真实游戏查验与非牌局挪用。",
      "reason": "几条仅起哄或索看，未必真较真、不服气，更未必与AA有关。"
    },
    {
      "field": "period",
      "proposal": "1991原片和2023翻红标为待核，并注明m116给2025翻红的表内差异。",
      "reason": "两个表内时间不一致；晚期用例不能裁定最初翻红节点。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m116

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m116",
  "name": "我要验牌",
  "aliases": [
    "我要验牌"
  ],
  "category": "事件与人物",
  "mechanism": "赌侠 2 台词，三国杀玩家翻红，全网二创",
  "period": "原片 1991，2025 爆火",
  "original_meaning": "电影赌桌台词，查验扑克牌",
  "current_meaning": "整活口头禅，检查、核验、挑漏洞，搭配“给我擦皮鞋”连用",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 118
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m116",
  "reading_summary": "我要验牌既可字面要求查验牌，也被借作对数字、身份或身体表现求核看的调侃。和给我擦皮鞋的成组模仿有两条明确文字线索：儿子学切片腔调，以及游戏剧情两句突然带语音并被称玩梗；裸并列不单独作关系证据。具体原片、角色、1991/2025均待核。",
  "senses": [
    {
      "key": "m116-card-check",
      "meaning": "字面要求检查牌的内容或状态。",
      "usage_function": "牌局中的查验请求；本包提及三国杀也不能自动证明发生实际验牌。"
    },
    {
      "key": "m116-playful-inspection",
      "meaning": "把验牌借用于对某项说法、次数、身份或外在表现要求看看/核实。",
      "usage_function": "表达不信、好奇或调侃式查验；不必每次都意在找漏洞，具体对象须靠语境。"
    },
    {
      "key": "m116-quotation",
      "meaning": "将我要验牌作为可模仿的台词，或与给我擦皮鞋成组引用。",
      "usage_function": "学腔调、移用语音和制造识梗笑点；关系仅限被文字说明的成组引用，不证明源流。"
    }
  ],
  "boundary_notes": [
    "你是小弟弟还是小妹妹与扯衣服的例子有窥看/身份调侃可能，不能代替当事人自我认同，更不推断真实身体、年龄或现场动作。",
    "四次最多的疑问体现核查态度，不核验所述次数。",
    "裸两句并列、同事三句清单或广告转发中的并排，不单独证明特定影视出处。",
    "原表赌侠2、1991、2025、三国杀翻红待核；同名记录未读另端不建duplicate_entry。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "区分检查/怀疑的情境借用与直接台词模仿；搭配关系仅表述已见成组引用。",
      "reason": "数字质疑、身份玩笑与学腔调具有不同功能，不可都释成挑漏洞。"
    },
    {
      "field": "mechanism/period",
      "proposal": "原片名、角色归属、1991及2025爆火标为原表源流待核。",
      "reason": "两条强成组例都未说明原片，且本次不访问媒体。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m116:current_meaning（检查核验子义，待键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5293271551050408

```json
{
  "source_id": "5293271551050408",
  "url": "https://m.weibo.cn/detail/5293271551050408",
  "published_at": "2026-04-29T21:22:00+00:00",
  "published_date_shanghai": "2026-04-30",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "316bd687a07b5a25ef80f7a121cf0d1d00b69a086b847d303822760cadac148c",
  "frozen_body_chars": 17,
  "excerpt_start": 0,
  "excerpt_end": 17,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "你是小弟弟还是小妹妹呀我要验牌 ​",
  "id": "ctx-7a7f30ac8541294f1774c39bb2081439319ed211cd6636e934c361425f6af60c",
  "kind": "saved_context",
  "excerpt_sha256": "316bd687a07b5a25ef80f7a121cf0d1d00b69a086b847d303822760cadac148c",
  "candidate_origins": [
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    },
    {
      "definition_id": "m123",
      "owner_ids": [
        "m123"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m121-m135.json",
      "packet_sha256": "e2edb499eec68be6c7e5a83c96bf887ca2f6af700344674bcd24ebf96fa39a37"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m123": [
    {
      "source_id": "5293271551050408",
      "reading": "网络义",
      "reason": "小弟弟还是小妹妹指向身份/性别玩笑核验，不是查扑克牌。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-7a7f30ac8541294f1774c39bb2081439319ed211cd6636e934c361425f6af60c",
      "compiler_variant_id": "reading-2a9281463e388177c822fdbd3bb910d731b537ef8ed74c2d1c95f6bc20099d09"
    }
  ],
  "m116": [
    {
      "source_id": "5293271551050408",
      "reading": "网络义",
      "reason": "先问小弟弟还是小妹妹再说我要验牌，把查验借用于所问身份的调侃；不据此确定对方性别或身体。",
      "supports_sense_keys": [
        "m116-playful-inspection"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5293271551050408",
        "url": "https://m.weibo.cn/detail/5293271551050408",
        "published_at": "2026-04-29T21:22:00+00:00",
        "published_date_shanghai": "2026-04-30",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "316bd687a07b5a25ef80f7a121cf0d1d00b69a086b847d303822760cadac148c",
        "frozen_body_chars": 17,
        "excerpt_start": 0,
        "excerpt_end": 17,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "316bd687a07b5a25ef80f7a121cf0d1d00b69a086b847d303822760cadac148c",
        "matched_literal": "我要验牌"
      },
      "evidence_id": "ctx-7a7f30ac8541294f1774c39bb2081439319ed211cd6636e934c361425f6af60c",
      "compiler_variant_id": "reading-da7e5578f8872fba1b2bd45d99860af68cbed619e2a059dba215f6d563c206b0"
    }
  ]
}
```

#### 显式source_id：5337657501549189

```json
{
  "source_id": "5337657501549189",
  "url": "https://m.weibo.cn/detail/5337657501549189",
  "published_at": "2026-08-30T08:56:00+00:00",
  "published_date_shanghai": "2026-08-30",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "7a0a9324ab09d886edd1779e4325fef61340fc9c4f6c04bbea41b8201c126524",
  "frozen_body_chars": 15,
  "excerpt_start": 0,
  "excerpt_end": 15,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "4次？吕一最多？我要验牌。 ​",
  "id": "ctx-45f44a220c242846addac54fac490310b4588c3e558a717286bf281fd19bf510",
  "kind": "saved_context",
  "excerpt_sha256": "7a0a9324ab09d886edd1779e4325fef61340fc9c4f6c04bbea41b8201c126524",
  "candidate_origins": [
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    },
    {
      "definition_id": "m123",
      "owner_ids": [
        "m123"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m121-m135.json",
      "packet_sha256": "e2edb499eec68be6c7e5a83c96bf887ca2f6af700344674bcd24ebf96fa39a37"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m123": [
    {
      "source_id": "5337657501549189",
      "reading": "网络义",
      "reason": "4次、吕一最多的疑问后要求验牌，针对次数说法索证；到底什么事件未明。",
      "supports_sense_keys": [
        "network"
      ],
      "evidence_id": "ctx-45f44a220c242846addac54fac490310b4588c3e558a717286bf281fd19bf510",
      "compiler_variant_id": "reading-7a0ccd75a64bb501065c898ae1720fb55d0700ba8da8ecee8fbe51220ea5eec9"
    }
  ],
  "m116": [
    {
      "source_id": "5337657501549189",
      "reading": "网络义",
      "reason": "对4次、吕一最多连发疑问后要求验牌，表达对次数/排名说法的质疑，非字面纸牌检查。",
      "supports_sense_keys": [
        "m116-playful-inspection"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5337657501549189",
        "url": "https://m.weibo.cn/detail/5337657501549189",
        "published_at": "2026-08-30T08:56:00+00:00",
        "published_date_shanghai": "2026-08-30",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "7a0a9324ab09d886edd1779e4325fef61340fc9c4f6c04bbea41b8201c126524",
        "frozen_body_chars": 15,
        "excerpt_start": 0,
        "excerpt_end": 15,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "7a0a9324ab09d886edd1779e4325fef61340fc9c4f6c04bbea41b8201c126524",
        "matched_literal": "我要验牌"
      },
      "evidence_id": "ctx-45f44a220c242846addac54fac490310b4588c3e558a717286bf281fd19bf510",
      "compiler_variant_id": "reading-00ee2deb001fa9148248758c7909b36a22870cbf78ae6fa9edb37d31be0cb8c5"
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 21. m123 → m117

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m117",
  "type": "paired_quotation",
  "source_sense": "quotation",
  "target_sense": "catalog:m117:current_meaning（擦皮鞋台词模仿义，待键对齐）",
  "claim": "我要验牌与给我擦皮鞋在两条有显式模仿/配音线索的冻结文本中作为一组被引用或移用。",
  "rationale": "一条明说孩子看切片、学腔调，另一条说明游戏只为这两句加入语音并安排擦鞋情节；超出只有同帖或清单并列的弱证据。",
  "catalog_basis": [
    "m123.name: 我要验牌",
    "m123.current_meaning: 泛指不服气、要较真、要求展示证据或验证真实性的万能质疑句式，也可用于朋友AA、日常争论等场景。",
    "m123.mechanism: 电影《赌侠2：上海滩赌圣》中\"法国赌神\"的魔性法式中文腔和浮夸表演被网友翻出二次创作；游戏圈\"验牌\"场景进一步强化其\"要求核验、较真\"的用法。",
    "m117.name: 给我擦皮鞋",
    "m117.current_meaning: 抽象玩梗，夸张装逼、挑衅的搞笑台词",
    "m117.mechanism: 出自赌侠 2，和“我要验牌”配套台词"
  ],
  "source_ids": [
    "5237040109323673",
    "5357867104472283"
  ],
  "external_urls": [],
  "counterexample_or_limit": "仅支持已读文本中的成组引用，不接受原表电影、年份和唯一源流断言；仍为candidate，目标义项键待主审对齐。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-dc111402d7850bdcc4b3d3ce501c2b87e1e081cc8989d1d2c9f68588ce00b551",
  "input": "artifacts/semantic-review-20261029/recovery-b121-135.json",
  "input_sha256": "8a94afb42358ecd3755e774deeb5d66d21adc8e1ad1a893002fa6dc4eb294f80",
  "source_definition": "m123",
  "ordinal": 1
}
```

### source端原条目与原研读：m123

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m123",
  "name": "我要验牌",
  "aliases": [
    "我要验牌"
  ],
  "category": "事件与人物",
  "mechanism": "电影《赌侠2：上海滩赌圣》中\"法国赌神\"的魔性法式中文腔和浮夸表演被网友翻出二次创作；游戏圈\"验牌\"场景进一步强化其\"要求核验、较真\"的用法。",
  "period": "台词出自1991年电影；\n网络翻红约2023年",
  "original_meaning": "电影中\"法国赌神\"的台词，原意是要求查看牌面。",
  "current_meaning": "泛指不服气、要较真、要求展示证据或验证真实性的万能质疑句式，也可用于朋友AA、日常争论等场景。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 125
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m123",
  "reading_summary": "我要验牌已从查牌句式被移用于身份、次数或展示的质疑玩笑，本包有小弟弟还是小妹妹及4次的明确非牌局框架。给我擦皮鞋一句可识别台词式复诵，但不凭并列证实原片、演员和翻红年份。 四条定向补例单列；其中儿童学腔调和游戏特设语音是成组模仿的明确文字线索。",
  "senses": [
    {
      "key": "literal",
      "meaning": "要求查验扑克牌或牌局内容",
      "usage_function": "游戏内查验"
    },
    {
      "key": "network",
      "meaning": "借验牌框架要求核实身份、内容或说法",
      "usage_function": "质疑、起哄、玩笑索证"
    },
    {
      "key": "quotation",
      "meaning": "将我要验牌作为固定台词复诵或模仿",
      "usage_function": "二创引用；特定原片待核"
    }
  ],
  "boundary_notes": [
    "身份核实玩笑可能含性别化/身体化暗示，但没图不能断言要求暴露身体。",
    "三国杀一例包含游戏名称，不能简单把所有牌局相关的验牌都归泛化义。",
    "与给我擦皮鞋的单句相连不能独立验证历史同源；本次不提shared_origin。",
    "补例可支持paired_quotation；这只是观察到的成组引用关系，不是对原电影、角色或首创年份的外部验证。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "将万能质疑句式改为可作戏谑性核验诉求，区分真实游戏查验与非牌局挪用。",
      "reason": "几条仅起哄或索看，未必真较真、不服气，更未必与AA有关。"
    },
    {
      "field": "period",
      "proposal": "1991原片和2023翻红标为待核，并注明m116给2025翻红的表内差异。",
      "reason": "两个表内时间不一致；晚期用例不能裁定最初翻红节点。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "quotation",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m117

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m117",
  "name": "给我擦皮鞋",
  "aliases": [
    "给我擦皮鞋"
  ],
  "category": "事件与人物",
  "mechanism": "出自赌侠 2，和“我要验牌”配套台词",
  "period": "原片 1991，2025 爆火",
  "original_meaning": "电影赌神嚣张台词，命令对方擦鞋",
  "current_meaning": "抽象玩梗，夸张装逼、挑衅的搞笑台词",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 119
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m117",
  "reading_summary": "给我擦皮鞋有家人帮忙的真实擦鞋叙述，不能全标嚣张命令；也有网络中摆强势架子的命令式话语和明确游戏台词模仿。和我要验牌的候选仅在m116存一条，补例去重计数。",
  "senses": [
    {
      "key": "m117-shoe-care",
      "meaning": "替说话人擦拭皮鞋的实际动作，可作请求、命令或陈述的一部分。",
      "usage_function": "描述家务照料或服务，不天然含羞辱。"
    },
    {
      "key": "m117-dominance-taunt",
      "meaning": "以让别人给自己擦鞋的命令摆出高人一等姿态或进行挑衅。",
      "usage_function": "可用于调侃/嘲弄，也可能贬辱；是否真实命令及伤害意图须另看情境。"
    },
    {
      "key": "m117-quotation",
      "meaning": "把给我擦皮鞋当作被模仿/移用的台词，特定语境和我要验牌成组出现。",
      "usage_function": "学腔调、引用声音或剧情逗趣，不等于作者亲自要求现实对象服从。"
    }
  ],
  "boundary_notes": [
    "会给我擦皮鞋的会使全句成为家人照顾的陈述，不可截出词形当命令。",
    "林宥嘉给我擦皮鞋（拖孩）可能演出玩笑或实际互动，未看媒体不能确证。",
    "对不明对象的滚出来命令带贬斥姿态，不确认现实身份或把视频转发等同作者实际威胁。",
    "原表赌侠2、电影赌神角色归属、1991/2025仍待核；游戏评论仅证明用户识别两句玩梗。"
  ],
  "support_status": "saved_context_support",
  "proposed_corrections": [
    {
      "field": "original_meaning/current_meaning",
      "proposal": "分列普通擦鞋服务、强势挑衅及台词引用，删去所有命中都搞笑装逼的泛化。",
      "reason": "一例赞家人照料，另一例在转述游戏语音，功能不同。"
    },
    {
      "field": "mechanism/period",
      "proposal": "把具体原片、角色和年代标为待核，不由paired_quotation候选反推。",
      "reason": "已读文字没有原片证据。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "catalog:m117:current_meaning（擦皮鞋台词模仿义，待键对齐）",
  "parse_status": "未解析/占位/未给定sense；保持原值，不自动对齐。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

#### 显式source_id：5237040109323673

```json
{
  "source_id": "5237040109323673",
  "url": "https://m.weibo.cn/detail/5237040109323673",
  "published_at": "2025-11-25T17:18:00+00:00",
  "published_date_shanghai": "2025-11-26",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
  "frozen_body_chars": 28,
  "excerpt_start": 0,
  "excerpt_end": 28,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "儿子不知哪看过切片，天天学着腔调：我要验牌。给我擦皮鞋。",
  "id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
  "kind": "saved_context",
  "excerpt_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
  "candidate_origins": [
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116",
        "m117"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m123": [
    {
      "source_id": "5237040109323673",
      "reading": "引用讨论",
      "reason": "补例：家长明说儿子看过切片并天天学着腔调连说我要验牌、给我擦皮鞋，支持成组模仿，不知道原切片出处。",
      "supports_sense_keys": [
        "quotation"
      ],
      "evidence_id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
      "compiler_variant_id": "reading-e381b263db827d96baee8b28cd58b81e4377e7e7741c785385bd9dac24c1b204"
    }
  ],
  "m117": [
    {
      "source_id": "5237040109323673",
      "definition_ids": [
        "m116",
        "m117"
      ],
      "reading": "引用讨论",
      "reason": "儿子不知哪看过切片、天天学着腔调后接两句，明确成组模仿的文字线索，独立支持paired_quotation；不知哪说明原片未指认。",
      "supports_sense_keys": [
        "m117-quotation"
      ],
      "core_relation_evidence": true,
      "overlaps_primary": false,
      "source_binding": {
        "reading_artifact": "artifacts/semantic-review-20261029/parent-extra-reading.md",
        "reading_artifact_sha256": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435",
        "section": "m116 我要验牌 / also_matches m117",
        "source_id": "5237040109323673",
        "url": "https://m.weibo.cn/detail/5237040109323673",
        "published_date_shanghai": "2025-11-26",
        "date_precision_shown_in_reading": "day",
        "excerpt_is_full_frozen_body": true,
        "excerpt_chars": 28,
        "excerpt_sha256": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506",
        "excerpt": "儿子不知哪看过切片，天天学着腔调：我要验牌。给我擦皮鞋。",
        "original_minute_precision_not_read": true,
        "full_body_hash_computed_from_displayed_text": "5a7a0caf36b1d95fe89e59774bafdffdf2aa813b09cea6c4b31078202cdb8506"
      },
      "evidence_id": "ctx-632c8e695df0b97962bb72fd78f999c5d63aeaad491bd7d3293ed0eb165ae453",
      "compiler_variant_id": "reading-ffaa109287ca4da80836fda02a4f26cc403c099a88c9b7cec4286cc81206059e"
    }
  ]
}
```

#### 显式source_id：5357867104472283

```json
{
  "source_id": "5357867104472283",
  "url": "https://m.weibo.cn/detail/5357867104472283",
  "published_at": "2026-10-25T03:22:00+00:00",
  "published_date_shanghai": "2026-10-25",
  "published_precision": "minute",
  "sample_source": "weibo-year/date-search",
  "frozen_body_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
  "frozen_body_chars": 142,
  "excerpt_start": 0,
  "excerpt_end": 142,
  "excerpt_is_full_frozen_body": true,
  "excerpt": "前面说“我要验牌”还能勉强绷住，到“给我擦皮鞋”实在是蚌埠住了哈哈哈哈哈，小瓜超得意，而且你们居然真擦啊，连鞋擦都备好了，还好我有好好穿鞋进去没光脚据点首通特殊剧情本来没语音的，就这两句突然来语音了，燕子就是想玩梗，偷牌揭穿之后怎么还要打架清场的，江南西府四大恶霸据点都挺好玩 ​​​",
  "id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
  "kind": "saved_context",
  "excerpt_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
  "candidate_origins": [
    {
      "definition_id": "m117",
      "owner_ids": [
        "m117"
      ],
      "role": "primary",
      "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
      "packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018"
    },
    {
      "definition_id": "m116",
      "owner_ids": [
        "m116",
        "m117"
      ],
      "role": "supplementary",
      "packet": "artifacts/semantic-review-20261029/parent-extra-contexts.json",
      "packet_sha256": "019a897584f936b678887f268f26e8594e20ac0de6a5a48bd73da9e2b3793f19"
    }
  ]
}
```

对应两端已写的逐源判读（若存在；不是新判读）：

```json
{
  "m123": [
    {
      "source_id": "5357867104472283",
      "reading": "引用讨论",
      "reason": "补例：描述游戏据点本来无语音，唯独两句突然有语音，且有真的擦鞋、偷牌揭穿情节，明确把这一组表达移入游戏演出；不验证最早电影来源。",
      "supports_sense_keys": [
        "quotation"
      ],
      "evidence_id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
      "compiler_variant_id": "reading-96b3ba47c94964fdbc75fd4efc02c036db79d623ecc11df814de534735e5d937"
    }
  ],
  "m117": [
    {
      "source_id": "5357867104472283",
      "reading": "引用讨论",
      "reason": "评论游戏剧情明确两句突然有语音、就是想玩梗、第二句令人笑，是成组引用的直接文字线索；原片和年份仍无证明。此源与补例相同，仅计一次独立证据。",
      "supports_sense_keys": [
        "m117-quotation"
      ],
      "source_binding": {
        "packet": "artifacts/semantic-review-20261029/packet-m106-m120.json",
        "source_id": "5357867104472283",
        "url": "https://m.weibo.cn/detail/5357867104472283",
        "published_at": "2026-10-25T03:22:00+00:00",
        "published_date_shanghai": "2026-10-25",
        "published_precision": "minute",
        "sample_source": "weibo-year/date-search",
        "frozen_body_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
        "frozen_body_chars": 142,
        "excerpt_start": 0,
        "excerpt_end": 142,
        "excerpt_is_full_frozen_body": true,
        "excerpt_sha256": "ae4c831688298cabd0c5509d57c98b3f15f028b2df846a340b04839edb67ad0d",
        "matched_literal": "给我擦皮鞋"
      },
      "evidence_id": "ctx-44eec0c8cf84ea0a50bfd47e321fb07e93403da7c571243a2fc5b11a171d456f",
      "compiler_variant_id": "reading-261febd0078c517953fb2135ab10cf9357c5a997a63561679353c9e6c90aa372",
      "compiler_explicit_resolution": {
        "definition_id": "m117",
        "source_id": "5357867104472283",
        "keep": {
          "input": "artifacts/semantic-review-20261029/recovery-b106-120.json",
          "field": "evidence_reviews",
          "position": 5
        },
        "reviewer": "ai-parent",
        "reason": "两次研读对同一完整正文的引用性质判断相容；保留较完整主包判读，重复补读只作为审计，不增加词内独立证据。"
      }
    }
  ]
}
```

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 22. m124 → m002

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m002",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "m124与m002在唐的原表疾病借称义上资料重复。",
  "rationale": "双方名称及当前义显式重叠；高把握仅针对表内资料重复，不代表该网络义已有本包证据。",
  "catalog_basis": [
    "m124.name: 唐",
    "m124.current_meaning: 意为\"蠢、傻、离谱、操作下饭\"，常与\"唐完了\"等连用，带有明显侮辱性，属于以疾病骂人的烂梗。",
    "m124.mechanism: 作为侮辱性网络用语被青少年和社交平台传播，将\"唐\"与\"唐氏综合征\"联系起来，用来形容愚蠢、离谱的人或行为，因用疾病骂人而被视为烂梗。",
    "m002.name: 唐／唐人",
    "m002.current_meaning: 特定语境中辱骂他人愚蠢、迟钝或行为异常，具有残障污名化性质；正常用法仍存在。",
    "m002.mechanism: 截短“唐氏综合征”名称，以疾病标签攻击他人的智力、外貌或行为。"
  ],
  "source_ids": [],
  "external_urls": [],
  "counterexample_or_limit": "唐人还可历史/华人常规指称，不能两条全义合并；主包无网络例，不能由重复记录生成使用频率或临床判断。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-1af6327ab6789b73e27124ea99d864c2bffa350fa5b0f99d40880309f60408cc",
  "input": "artifacts/semantic-review-20261029/recovery-b121-135.json",
  "input_sha256": "8a94afb42358ecd3755e774deeb5d66d21adc8e1ad1a893002fa6dc4eb294f80",
  "source_definition": "m124",
  "ordinal": 0
}
```

### source端原条目与原研读：m124

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m124",
  "name": "唐",
  "aliases": [
    "唐",
    "唐完了"
  ],
  "category": "身份与群体标签",
  "mechanism": "作为侮辱性网络用语被青少年和社交平台传播，将\"唐\"与\"唐氏综合征\"联系起来，用来形容愚蠢、离谱的人或行为，因用疾病骂人而被视为烂梗。",
  "period": "约2023年前后",
  "original_meaning": "本义为中国朝代名。",
  "current_meaning": "意为\"蠢、傻、离谱、操作下饭\"，常与\"唐完了\"等连用，带有明显侮辱性，属于以疾病骂人的烂梗。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 126
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m124",
  "reading_summary": "与m002共享唐这一词形及原表的疾病借称义，但本包六例实际都是朝代、书名、人名和唐扬炸鸡，没有唐完了或骂人用法。独立读本包后不能借A的词表比较替代语境支持。",
  "senses": [
    {
      "key": "literal",
      "meaning": "唐朝及唐字在书名、人名、食品名中的常规构件",
      "usage_function": "历史、专名与食物指称"
    },
    {
      "key": "network",
      "meaning": "原表声称用唐借指愚蠢/离谱的人或行为，带疾病污名联想",
      "usage_function": "贬评或自嘲；本包未证"
    }
  ],
  "boundary_notes": [
    "姓唐、唐纳德的译名构件与唐朝均不能解释为疾病攻击。",
    "识别疾病污名话语不认可其把疾病等同愚蠢的前提。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "original_meaning",
      "proposal": "除朝代外列人名、译名和唐扬食物名为必要排除项。",
      "reason": "本包多数命中不为朝代本身，单字歧义极高。"
    },
    {
      "field": "mechanism",
      "proposal": "传播群体、形成时间和唐氏借称链注明待核；不将每次命中判为侮辱。",
      "reason": "本包六例无目标侮辱用法。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m002

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m002",
  "name": "唐／唐人",
  "aliases": [
    "唐／唐人",
    "唐",
    "唐人",
    "唐完了"
  ],
  "category": "身份与群体标签",
  "mechanism": "截短“唐氏综合征”名称，以疾病标签攻击他人的智力、外貌或行为。",
  "period": "起源待核实；2025年已有明确报道。",
  "original_meaning": "唐为朝代名、姓氏；唐人可指唐代人。侮辱用法借用疾病名称，非由朝代义直接演变。",
  "current_meaning": "特定语境中辱骂他人愚蠢、迟钝或行为异常，具有残障污名化性质；正常用法仍存在。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 4
  },
  "editor": "",
  "notes": []
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m002",
  "reading_summary": "朝代/姓名唐与以唐氏综合征污名化人的唐必须分开；这轮六条均不支持侮辱义，原表并不能代替外部证明。另四个定向例仍为普通唐人、唐人街或钱唐人，未提升侮辱义。",
  "senses": [
    {
      "key": "literal",
      "meaning": "朝代名、姓氏或专名构件；唐人可指唐代人",
      "usage_function": "历史、人名等通常指称"
    },
    {
      "key": "network",
      "meaning": "借疾病名称讥讽人的智力、行为或外貌",
      "usage_function": "贬损标签，待本组语境核实"
    }
  ],
  "boundary_notes": [
    "唐艺昕、唐纳德、新唐书、唐扬炸鸡均不能编码为梗义。",
    "m124共享唐词形，但唐人范围更宽，不是整条完全等价。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": []
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

## 23. m129 → m045

### 原提案全文（所有字段原样保留，非最终决定）

```json
{
  "target_id": "m045",
  "type": "duplicate_entry",
  "source_sense": "network",
  "target_sense": "network",
  "claim": "m129与m045重复记载伞兵的粗口替写主张。",
  "rationale": "名称和原表当前义一致，且同包六源完全重叠；只说明资料重复，不能用重复提升粗口义证据。",
  "catalog_basis": [
    "m129.name: 伞兵",
    "m129.current_meaning: 被部分网友用作\"傻逼\"的谐音替代，带有侮辱性和贬义，因污名化军人兵种已被多方批评。",
    "m129.mechanism: 部分网民为规避敏感词，用\"伞兵\"代替\"傻逼\"，属于侮辱性谐音替代词，因污名化军人兵种而引发争议和批评。",
    "m045.name: 伞兵",
    "m045.current_meaning: 特定网络语境中借“SB”缩写替代粗口“傻逼”以规避审查；因严重污名化军人荣誉，经专项整治后已大幅减少，但仍有零星变体遗留。",
    "m045.mechanism: 借拼音首字母缩写“SB”的巧合，将受人尊敬的军事兵种名称异化为粗口替代词。"
  ],
  "source_ids": [],
  "external_urls": [],
  "counterexample_or_limit": "候选语境支持选手/文学比喻，不支持该粗口义；不自动合并所有专名、本义和侮辱义。",
  "confidence": "high",
  "status": "candidate"
}
```

### 提案出处与稳定ID

```json
{
  "id": "proposal-b4b5e43f9e3de89740d8776402af56643d46ba0672706cde92ee9223eee0394f",
  "input": "artifacts/semantic-review-20261029/recovery-b121-135.json",
  "input_sha256": "8a94afb42358ecd3755e774deeb5d66d21adc8e1ad1a893002fa6dc4eb294f80",
  "source_definition": "m129",
  "ordinal": 0
}
```

### source端原条目与原研读：m129

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m129",
  "name": "伞兵",
  "aliases": [
    "伞兵"
  ],
  "category": "谐音与缩写",
  "mechanism": "部分网民为规避敏感词，用\"伞兵\"代替\"傻逼\"，属于侮辱性谐音替代词，因污名化军人兵种而引发争议和批评。",
  "period": "约2021年前后",
  "original_meaning": "伞兵是军人兵种，指乘坐降落伞执行任务的士兵。",
  "current_meaning": "被部分网友用作\"傻逼\"的谐音替代，带有侮辱性和贬义，因污名化军人兵种已被多方批评。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 131
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m129",
  "reading_summary": "六条与A组m045候选相同，已按本包独立复读：五条是电竞选手名称/相关话题，一条是蒲公英种子的伞状飞行比喻，没有明确粗口替写。不能因表内把别名说成侮辱就污名化正常使用。",
  "senses": [
    {
      "key": "literal",
      "meaning": "空降兵兵种及借伞下降/飘飞的常规形象比喻",
      "usage_function": "军事或文学描写"
    },
    {
      "key": "player",
      "meaning": "电竞选手伞兵/Paraboy的网名",
      "usage_function": "人物、赛事、粉丝话题"
    },
    {
      "key": "network",
      "meaning": "原表声称作为SB/傻逼的语音或首字母关联替写",
      "usage_function": "侮辱替称；本包未证"
    }
  ],
  "boundary_notes": [
    "蒲公英小伞兵是中性/浪漫比喻，不是所有比喻都为网络粗口。",
    "电竞选手名字可出现在攻击帖子，但仍需证明被用作粗口而非专名。",
    "疾病/兵种等来源风险与一次用例是否有害要分开。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "增加选手专名和正常比喻排除项，粗口义列待核分支。",
      "reason": "全部六例均可按正常指称理解。"
    },
    {
      "field": "mechanism",
      "proposal": "不把规避敏感词认作唯一已证动机；多方批评需具体报道。",
      "reason": "没有原帖在解释创制动机，也未在本轮访问外部报道。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "source_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### target端原条目与原研读：m045

#### 原目录条目（包括name、aliases、provenance文件/表/行；不是修正后内容）

```json
{
  "id": "m045",
  "name": "伞兵",
  "aliases": [
    "伞兵"
  ],
  "category": "谐音与缩写",
  "mechanism": "借拼音首字母缩写“SB”的巧合，将受人尊敬的军事兵种名称异化为粗口替代词。",
  "period": "2020—2021年在游戏语音与直播弹幕中蔓延，2021年曾遭官媒发文严厉批评与平台封禁。",
  "original_meaning": "空降兵（乘飞机或滑翔机至战区跳伞作战的兵种）。",
  "current_meaning": "特定网络语境中借“SB”缩写替代粗口“傻逼”以规避审查；因严重污名化军人荣誉，经专项整治后已大幅减少，但仍有零星变体遗留。",
  "risk_note": "词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。",
  "source_status": "用户整理资料 · 外部来源尚待逐条核验",
  "provenance": {
    "file": "150个梗.xlsx",
    "sheet": "网络梗汇总表",
    "row": 47
  },
  "editor": "",
  "notes": [
    "原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。"
  ]
}
```

#### 原研读语义字段（未改写）

```json
{
  "id": "m045",
  "reading_summary": "本义空降兵、电竞选手伞兵、蒲公英拟人均与SB替写不同。本组六例没有明确粗口义；词表所谓整治后大幅减少需要独立时序统计。唯一定向伞兵同事例仍有选手指称歧义，未升级粗口确认。",
  "senses": [
    {
      "key": "literal",
      "meaning": "乘机跳伞作战的空降兵；可拟人比喻降落物",
      "usage_function": "军种、形象描写"
    },
    {
      "key": "person",
      "meaning": "电竞选手伞兵/Paraboy的称名",
      "usage_function": "人物指称"
    },
    {
      "key": "network",
      "meaning": "借拼音首字母SB作粗口替代",
      "usage_function": "辱骂义，本组未核实"
    }
  ],
  "boundary_notes": [
    "伞兵paraboy超话五例不得编码辱骂。",
    "m129同名条目只是资料重复，不证明所有词形都粗口。",
    "未单列已核来源的形成时间、最早出处及唯一传播机制均未证实；原表是待审资料。"
  ],
  "support_status": "catalog_only",
  "proposed_corrections": [
    {
      "field": "current_meaning",
      "proposal": "补电竞选手专名；大幅减少改为尚无本次统计验证。",
      "reason": "五例明确选手，六例不是代表性时间序列。"
    }
  ]
}
```

原提案sense字段与机械解析状态：

```json
{
  "field": "target_sense",
  "original_value": "network",
  "parse_status": "精确匹配该端现有sense key；此仅为key解析，不是语义接受。"
}
```

### 仅由原提案显式引用解析出的冻结源片段

以下不补引用、不作语义支持推断；同源多个已存区间全部展示，不擅选一个。

### 仅由原提案显式external_urls引用的已存外证

原提案没有显式external_urls；不把词级外证或其他页面补成该提案的引用。

