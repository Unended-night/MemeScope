# Cross C batch 3
Review: recovery-b106-120.json; SHA256: af90464ab4c878a64c46f8e058881a4973691bbd852e5d81e9dc783c0a79df6a
Packet: packet-m106-m120.json

Review metadata: {"scope": "m106-m120 only; original definitions and each supplied primary excerpt actually read, plus only m116/m117 supplementary section", "review_date_shanghai": "2026-10-29", "source_packet": "artifacts/semantic-review-20261029/packet-m106-m120.json", "source_packet_sha256": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018", "review_protocol": "artifacts/semantic-review-20261029/REVIEW_PROTOCOL.md", "review_protocol_sha256": "acadfa36f5c095d3a0eacee63c1e716b7802b038a33fc189f1cc001dc95e9be0", "part_files": ["artifacts/semantic-review-20261029/recovery-b106-120-part1.json", "artifacts/semantic-review-20261029/recovery-b106-120-part2.json", "artifacts/semantic-review-20261029/recovery-b106-120-part3.json"], "input_sha256": {"artifacts/semantic-review-20261029/packet-m106-m120.json": "c232a7c4313c15102c8fd22774dde42bb238409b4134f05ba5eb1c00fbb35018", "artifacts/semantic-review-20261029/REVIEW_PROTOCOL.md": "acadfa36f5c095d3a0eacee63c1e716b7802b038a33fc189f1cc001dc95e9be0", "artifacts/semantic-review-20261029/parent-extra-reading.md": "e8985f24fd34a5af21a32ae7d324b7f28fa6573d9d10dd8d4903499acec2f435", "artifacts/semantic-review-20261029/parent-extra-reviews.json": "35879ceb0684738209cab839ab567207b30acefdbd2f47281df1750771ecfae5", "artifacts/semantic-review-20261029/recovery-b106-120-part1.json": "a1aae7d0a82b2e2e03e93d52da8eccf7d31536210cb5fca10056bcdb9dc8f56a", "artifacts/semantic-review-20261029/recovery-b106-120-part2.json": "208015ddd1b9b0fa47944a6244446e3456609b36770312e08ebdd8f64bf0b9f8", "artifacts/semantic-review-20261029/recovery-b106-120-part3.json": "1110a3d31f09a95df02a594f65d3524dc52cf6583d651d734294f00162af4ce5"}, "counts": {"primary_context_instances": 90, "primary_unique_source_ids": 90, "primary_full_frozen_body_instances": 80, "primary_excerpt_only_instances": 10, "supplementary_context_instances": 4, "supplementary_unique_source_ids": 4, "supplementary_overlap_primary_source_ids": ["5357867104472283"], "supplementary_unique_new_source_ids": ["5237040109323673", "5282568246920744", "5303997150004706"], "supplementary_unique_new_source_ids_count": 3, "all_unique_source_ids": 93, "relation_candidates": 1, "support_status_counts": {"saved_context_support": 12, "unresolved": 1, "catalog_only": 2}}, "corpus_unique_real_posts": 68964, "corpus_window_shanghai": ["2025-10-26", "2026-10-25"], "observation_snapshot": "2026-10-27T16:43:17.983773+08:00", "limits": ["AI实际语义研读；不是人类独立审核，不声称已测得准确率。", "每词至多6个日期/源ID顺序的分位候选，非随机或语义代表性样本；机械命中数不是语义频率。", "实际阅读所给片段，不声称阅读未展示的原长帖；完整冻结正文也可能平台截断。", "没有外部检索、打开原URL、看图片/视频/声音，史源、人物和年代不明者保留待核。", "90包内阅读实例/90唯一源；补例4条但1条与主包同源，新增独立源仅3，合计93唯一源。", "父agent的相关理由和候选已读取，AI答案一致不等于独立人类验证；本稿关系仍为candidate。", "saved_context_support只证明至少一个相关网络扩展获得片段支持；不保证原表每一义项或史源，也不验证所述事件事实。", "m111只证角色/玩家代指，未证原表语音二创；m118未证事件义；m107登场呼喊与所指未明。", "成组引用两核心源均明确文本线索；相同游戏帖在补读与主包之间只算一次独立证据。"]}

## m106
CATALOG {"name": "中国人能飞", "original_meaning": "视频原台词", "current_meaning": "抽象整活梗，无严谨原意，魔性洗脑口号，夸张搞笑", "mechanism": "短视频魔性台词，鬼畜剪辑传播", "period": "2026"}
reading_summary "中国人能飞在游戏接话和续火花改写中构成夸张、非字面的接梗；出行愿望、旅行定位或演唱会话题也可能按具体飞行场景理解。原表所谓无严谨原意不应抹去这些可解释用法，具体原视频和2026源流仍待核。"
senses [{"key": "m106-literal-flight", "meaning": "按字面说中国人能够飞行，或希望自己能飞行；是否借助交通/运动器械依语境。", "usage_function": "陈述或假设飞行能力、表达赶路愿望；不自动判为固定梗。"}, {"key": "m106-playful-retort", "meaning": "把中国人能飞当作夸张、突兀的接话口号，或依句式改说某群体也飞。", "usage_function": "利用飞的共同字面把话题接到不合常规对象上，制造荒诞或轻松气氛；具体来源待核。"}]
boundary_notes ["仅有旅行地点不证明滑翔伞或任何实际飞行项目，未看媒体。", "话题华晨宇这是真的中国人能飞只说明关联演出话题，不足复原表演或原梗出处。", "原表短视频台词、鬼畜传播与2026未获独立源流证明；不因同为魔性口号向别词连边。"]
proposed_corrections [{"field": "current_meaning", "proposal": "分列夸张接话/句式套用与按场景理解的飞行愿望，删除无严谨原意的全称判断。", "reason": "游戏里问能飞精灵而答中国人能飞、续火花改写可具体解释；路上希望能飞也有明确情境。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5326782980951870", "reading": "网络义", "reason": "对幻兽帕鲁里没有能飞精灵的抱怨答中国人能飞，切换精灵/人作为突兀接话，支持玩笑功能。", "supports_sense_keys": ["m106-playful-retort"]}
SOURCE 5326782980951870 full=True offset=0:35
小咩玩幻兽帕鲁中:没有能飞的精灵了，哪有能飞的精灵啊我:中国人能飞 ​
evidence_reviews[1] {"source_id": "5326891579088619", "reading": "网络义", "reason": "续火花之后接中国人能飞、楼擦女也飞，对原句作群体替换和递进，显示句式套用而非飞行报告。", "supports_sense_keys": ["m106-playful-retort"]}
SOURCE 5326891579088619 full=True offset=0:424
【楼擦】有时候好希望可以再多了解你一些，你真的是很美好的人啊…哦你们知道江西人很可爱吗。知道你们就完了【楼擦】续火花，续火花，中国人能飞，楼擦女也飞【楼擦】河北人你到底能不能多依赖我一点 我讨厌你 你咋能这么坏 但是你回避的时候也好可爱呀嘿嘿。我现在和楼厕都要有八天的火花了【楼擦】 陕西人❤️山西人【楼擦】好失望好难受，为什么现在会这么痛苦，明明以前那么幸福，现在每天都在哭【楼擦】你果然和别人一样，说着让我放心依赖你，相信你。自己心里还在怀念其他人，放不下过去，我恨你，我远离你【楼擦】山东人最乖了 山东人就是我的小天使派来拯救我的 我要和她在一起一辈子【楼擦】b区那个无感 一个张桂源很想你。我们袒露心声这么久原来连朋友都算不上吗 我好想你。你快同意我的好友申请【楼擦】四川人我不会离开你的 你跟我耍小脾气 你送我小猪 还是怎么样 我都不会离开你 睡不着我就哄你 我陪你 我会一直在你身边的 我会越来越爱你 黑龙江人最爱你了ᯠ_   ̫ _ᯄ
evidence_reviews[2] {"source_id": "5338116368107270", "reading": "本义", "reason": "反复赶路遇红灯后说能飞就好了，是摆脱道路耗时的假设愿望；可以兼有玩梗，但本句不独证来源。", "supports_sense_keys": ["m106-literal-flight"]}
SOURCE 5338116368107270 full=True offset=0:52
#8月#第一天在去枣庄的路上，最后一天也是去枣庄路上。一路红灯，也没耽误油门踩到底。中国人能飞就好了 ​
evidence_reviews[3] {"source_id": "5348984162097030", "reading": "不足以判断", "reason": "仅中国人能飞加右书名号，可能标题或独立口号，缺被指内容，不能复原功能。", "supports_sense_keys": []}
SOURCE 5348984162097030 full=True offset=0:8
中国人能飞》 ​
evidence_reviews[4] {"source_id": "5358025873558089", "reading": "引用讨论", "reason": "只在演唱会话题名中含该句，正文是歌词，无法确认具体飞行表演或台词模仿。", "supports_sense_keys": []}
SOURCE 5358025873558089 full=True offset=0:88
#华晨宇这是真的中国人能飞##华晨宇演唱会保洁提前下班#别问可不可以只说愿不愿意  结果就随它去你看  只要翻山越岭地寻觅明天开在花季——@华晨宇yu《走，一起去看日出吧》 ​
evidence_reviews[5] {"source_id": "5358057609759294", "reading": "不足以判断", "reason": "短句加土耳其费特希耶定位，可能旅行体验或口号，未给动作且不看配图，保留待核。", "supports_sense_keys": []}
SOURCE 5358057609759294 full=True offset=0:18
中国人能飞～ 2土耳其·费特希耶 ​

## m107
CATALOG {"name": "牛来", "original_meaning": "原视频台词空耳", "current_meaning": "抽象口头禅，登场、出场时喊，烘托搞笑氛围", "mechanism": "抽象短视频口播空耳", "period": "2024"}
reading_summary "六例没有清楚的独立登场口号。朵牛来袭、很牛来的、骑着牛来、 生了个牛来均应检查词界；另两例像作品名或代称，但对象不明。不能据这些字串证明原表空耳或登场义。"
senses [{"key": "m107-call-pending", "meaning": "原表所说以牛来作登场/出场时喊的搞笑口头禅；本包未确证。", "usage_function": "拟作出场烘托，原台词、空耳对象和具体用法均待核。"}, {"key": "m107-title-pending", "meaning": "牛来在书名号和票房话语中作为作品/内容名称或代称出现，所指待核。", "usage_function": "命名或回指某作品，不等于独立登场呼喊。"}, {"key": "m107-composition", "meaning": "牛与后续来的普通句法相邻字串，如骑着牛来；不必组成词项。", "usage_function": "表达来、产生等动作或口语句尾结构，防止机械截词。"}]
boundary_notes ["很牛来的里牛是厉害评价、来的是句尾表达，不能把其中两字另立为本梗。", "朵牛、牛来那个票房的具体指称未知，不猜特定电影或人物。", "2024及原视频空耳没有可核原台词；本包全网覆盖不足，不宣称此梗不存在。"]
proposed_corrections [{"field": "current_meaning", "proposal": "登场口头禅标待核，同时记录作品名/代称和跨词误命中。", "reason": "六例没有清楚的登场喊话，作品称呼也没有原台词说明。"}, {"field": "mechanism", "proposal": "原视频空耳补注原语句与出处均未提供，不强判谐音关系。", "reason": "仅有原表概述不能说明听成牛来的究竟是什么。"}]
support_status "unresolved"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5238823694114181", "reading": "不足以判断", "reason": "命中朵牛来袭中间两字，应先按朵牛/来袭分析；朵牛所指待核，未见独立牛来口号。", "supports_sense_keys": []}
SOURCE 5238823694114181 full=True offset=0:110
又出来搞笑了。//@蛋饼耶耶-://@看到请叫我鼠标:晚期那几根毛能干啥//@匿名碎片S:如果你知道晚期做任务做了喷漆的零头的一半，大概就知道他们为什么pf了，朵牛来袭//@我不会搞得你痛:我们真实的朵文长这样 评论配图
evidence_reviews[1] {"source_id": "5282135113730003", "reading": "本义", "reason": "自夸配bgm很牛来的，后又说是神来的，平行句法显示牛/来的，不是出场呼喊。", "supports_sense_keys": ["m107-composition"]}
SOURCE 5282135113730003 full=True offset=0:93
我觉得我配bgm真的很牛来的不不不我的意思是我看的小说配上我选的bgm是神来的比如 读心术就要配躲雨 不悔就要配妖鬼其他的我还没想好  山主和神明最近看完的就这些#胡小欢遨游书海中# ​
evidence_reviews[2] {"source_id": "5282633804153270", "reading": "本义", "reason": "农村孩子骑着牛来偷偷听课，牛是坐骑、来是移动动词，字串跨句法成分。", "supports_sense_keys": ["m107-composition"]}
SOURCE 5282633804153270 full=True offset=0:73
老巴孙群说，他小时候上半天课，可是作为班干部 ，要执勤，就是去学校驱赶附近蔬菜队的农村孩子骑着牛来偷偷听课学习。#合肥# L老巴频道的微博视频 ​
evidence_reviews[3] {"source_id": "5338124076975212", "reading": "引用讨论", "reason": "从八仙到牛来再到目不转睛，三者均用书名号，支持标题式命名，未说明牛来的作品或台词。", "supports_sense_keys": ["m107-title-pending"]}
SOURCE 5338124076975212 full=True offset=0:35
//@路迢迢水长长:从《八仙》到《牛来》再到《目不转睛》，大连强得可怕
evidence_reviews[4] {"source_id": "5338125620740876", "reading": "不足以判断", "reason": "生了个牛来可拆作生出一头牛的结果结构，也可能带比喻；缺前文，不认作固定牛来喊词。", "supports_sense_keys": []}
SOURCE 5338125620740876 full=True offset=0:24
//@当我爱上一个天使的缺点gnay:生了个牛来
evidence_reviews[5] {"source_id": "5357689800753865", "reading": "不足以判断", "reason": "牛来那个票房以牛来回指被比较的作品/对象，但没有片名展开，无法将其归为出场口号。", "supports_sense_keys": []}
SOURCE 5357689800753865 full=False offset=55:324
为大家不喜欢了但实际上观众还是喜欢他的就这种类似的“感人”小片段我都不知道刷到多少回了一直在打感情牌，然后莫名其妙的就燃起来了，好像就变成什么正名之战了一大堆人开始给这个电影站台证明周星驰还宝刀未老之类的后来更可笑了电影方弄了一个周星驰所有电影的有一个回忆长廊，让他在里面走旁白配的是周星驰感动但周星驰一直都是那一张脸没什么表情的，带一点礼貌性的尴尬的笑的脸跟他在所有的场合一样，没有看出来任何感动，全靠旁白在说在营销，全靠配乐他这个票房和牛来那个票房我已经分不清哪个更抽象了但我知道他俩都有很大很大的场外因素不知道下一次这套还玩不玩得转

## m108
CATALOG {"name": "傻福", "original_meaning": "人物昵称", "current_meaning": "骂人用语", "mechanism": "骂人用语", "period": "2023"}
reading_summary "傻福可用作对被认为愚蠢者的贬称，也常在不善交际、付出受挫时自嘲；傻人有傻福中的福气普通义不同。原表人物昵称缺对象，另有同名条目也不在本范围擅连。"
senses [{"key": "m108-dumb-luck", "meaning": "傻人所得的意外好运，常处于傻人有傻福俗语。", "usage_function": "解释侥幸或安慰、逗趣，不是在骂某人为傻福。"}, {"key": "m108-fool-label", "meaning": "把人称作傻、笨或做了不明智事情的人的口语标签。", "usage_function": "可贬斥别人，也可自嘲笨拙、过分投入或受骗，不自动认定攻击意图。"}, {"key": "m108-nickname-pending", "meaning": "原表人物昵称所指不明，待核。", "usage_function": "若是专名须凭人物上下文确认，不能反推所有用例来自同一人物。"}]
boundary_notes ["不得从傻福自行补出另一粗口的谐音、首创者或原人物。", "用户名@傻福骂我先给钱不是本帖独立用词。", "原表同名记录只作资料提示，未读对方稿不提duplicate_entry候选；2023待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "分开贬称/自嘲和俗语好运义，不一律写骂人用语。", "reason": "两例明确指自己笨拙或不明智，另有一例句法含混、一例为获奖好运，不能统统判为攻击别人。"}, {"field": "original_meaning", "proposal": "人物昵称标具体指称待核。", "reason": "原表未给人物名，候选无独立指认。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227937620296078", "reading": "本义", "reason": "猜时间获奖金后说傻人有傻福，福指侥幸好运，不是称人为傻福。", "supports_sense_keys": ["m108-dumb-luck"]}
SOURCE 5227937620296078 full=False offset=203:606
时提高效率得了。弄得这么难堪，我很讨厌这种感觉。但是过了一会儿，我又发现这样很好，折中后我既不用纠结儿子的作业也不用做那个想要挣加班费的“显眼包”，对了！以后忙不过来就报半天。遂释然。下午姐姐突然说要聚餐，那就聚吧。我们聚餐十有八九都去那家烤肉店。笨拙如我，依旧开着导航、依旧走错了路又重新规划，最终曲曲折折到达那附近。直到看到店家的大牌子我才舒口气“是这儿啊”。不知道为什么，那条路就像迷宫一样，我始终分辨不清，感统失调得没治了吧。傻人有傻福，聚餐时领导拿出2张毛爷爷，让大家猜时间，最接近的🉐奖。前一秒我都听到姐姐说了句27（分）了，所以我就猜28（分）。但我不知为啥姐姐自己却说29（分），按秒数的话不会过太快，一分钟我能快速做完一道拼音题啊。所以我中奖了，感觉这奖金拿在手里特别烫手，下周我想给大家点奶茶🥤喝。到了这个部门以后运气出奇的好，用玄学来解释的话，我想可能因为我和领导是三合、六合生肖吧。
evidence_reviews[1] {"source_id": "5238830262914834", "reading": "网络义", "reason": "抱怨打游戏再碰到傻福并许银行卡多钱的愿，傻福指被嫌弃的玩家，非福气。", "supports_sense_keys": ["m108-fool-label"]}
SOURCE 5238830262914834 full=True offset=0:20
打游戏再碰到傻福我银行卡马上多五个零 ​
evidence_reviews[2] {"source_id": "5271443933234773", "reading": "网络义", "reason": "把付出真心却受伤归为自己当傻福，自责投入不智，是自嘲而非对外骂人。", "supports_sense_keys": ["m108-fool-label"]}
SOURCE 5271443933234773 full=True offset=0:34
回旋镖终于是打到身上来了。这是我当傻福的报应付出真心就被这样对待 ​
evidence_reviews[3] {"source_id": "5293548918542203", "reading": "不足以判断", "reason": "心疼他的高富帅人生很像傻福，可能是自嘲心疼不明智，也可能在描述人物设定，句法和所指不够明确，不强归贬称或特定昵称。", "supports_sense_keys": []}
SOURCE 5293548918542203 full=True offset=0:46
老哥哥给我感觉最大虐点就是委屈啊 心疼他的高富帅人生很像傻福 但委屈他的不公遭遇就很真切 ​
evidence_reviews[4] {"source_id": "5326868367809847", "reading": "不足以判断", "reason": "仅转发账号@傻福骂我先给钱含词，正文喜欢和刻板印象未展开本词语义。", "supports_sense_keys": []}
SOURCE 5326868367809847 full=True offset=0:47
我好喜欢。。。//@脸侧痣://@傻福骂我先给钱://@川味猪拱嘴乱我心:这把完全符合刻板印象
evidence_reviews[5] {"source_id": "5358055028164710", "reading": "网络义", "reason": "签售见到摊主不知道说什么，称自己像个傻福，具体指社交笨拙的自嘲。", "supports_sense_keys": ["m108-fool-label"]}
SOURCE 5358055028164710 full=True offset=0:386
这是一份关于见到我的爱播酸奶酸奶_的repo（应该是这样写的吧）酸奶酸奶_是我第一个上舰长的主播，当时只是觉得她出的尤诺和长离真的好好看啊，在之后我慢慢发现我粉上了一位真的很不错的coser up主。其实我很少参加签售，每次见到摊主都不知道说什么感觉自己像个傻福，在脑海里想好的一些话说完了我就想快速离开了，但是酸奶老师会主动找话题和我说点什么，让我多说点话，我真的很开心啊🥳。这次签售其实还是有些遗憾的，本来想学一个简单的手势舞和老大拍一下结果忘学了😧，还想着找点雷霆合照姿势也没找，也许下一次见面会是更好的一次吧，下一次有机会我要出cos啊啊啊啊。最后最后酸奶老师的声音其实非常有辨识度，所以我建议酸奶老师可以适当增加一下直播的频率，让大家记住你的声音。而且酸奶的妆造也很有特点，呃啊啊我不会形容反正就是很好看啊。酸奶酸奶_的cos事业会越做越好的。@酸奶酸奶_YvY

## m109
CATALOG {"name": "奥力给", "original_meaning": "给力哦，倒读，加油打气", "current_meaning": "感叹词，加油、厉害；老八二创后衍生低俗引申义", "mechanism": "双叶湖雷哥首创，冬泳怪鸽视频带爆全网", "period": "2016 起源，2019 大火"}
reading_summary "奥力给/奥利给的独立出现配加油手势、愉快等支持打气或欢呼。三例仅DYG奥力给超话名；没有老八相关或所谓低俗引申的清楚实例。来源人名、首创和年代不能从现用反推。"
senses [{"key": "m109-cheer", "meaning": "表达加油、提振劲头或正向欢呼的感叹语。", "usage_function": "鼓励、自我打气、表示高兴或赞许；奥力给和奥利给均在此类位置出现。"}, {"key": "m109-lowbrow-pending", "meaning": "原表称老八二创后的低俗引申义，但未给具体所指，本包待核。", "usage_function": "不得只因词形就判为低俗；具体指称和表达作用未明。"}]
boundary_notes ["三个超话名出现只证明社群名称包含词形，不算本帖正文独立喊加油。", "本稿只记录同一条目下两种写法的类似用法，不制造两个节点间lexical_variant边。", "双叶湖雷哥首创、冬泳怪鸽推广、给力哦倒读及2016/2019均为原表未核源流。"]
proposed_corrections [{"field": "mechanism", "proposal": "将首创、传播人物及年代逐项标为原表来源待核。", "reason": "现有六例都不叙述这段来源史。"}, {"field": "current_meaning", "proposal": "打气/正向欢呼作为获支持义；低俗引申因所指不清单列待核。", "reason": "加油手势和愉快提供积极语境，未见所谓低俗义对象。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227492665460986", "reading": "引用讨论", "reason": "奥力给只在DYG超话名，正文买人是引援诉求，不能当独立加油用词。", "supports_sense_keys": []}
SOURCE 5227492665460986 full=True offset=0:22
DYG奥力给超话  买人！买人！买人！ ​
evidence_reviews[1] {"source_id": "5238811178042187", "reading": "网络义", "reason": "Dec.后接奥力给和屈臂鼓劲表情，像为新月份打气，没有低俗所指。", "supports_sense_keys": ["m109-cheer"]}
SOURCE 5238811178042187 full=True offset=0:15
Dec.奥力给💪🏻#春日# ​
evidence_reviews[2] {"source_id": "5261273374916657", "reading": "引用讨论", "reason": "超话名含词，实际正文问茶话会与赛后互动区别，未用奥力给表达评价。", "supports_sense_keys": []}
SOURCE 5261273374916657 full=True offset=0:71
DYG奥力给超话 想问问老师们，不是说dyg没有赛后互动吗？为什么前几天那个茶话会可以近距离互动啊？区别是什么啊另外问问茶话会怎么参加啊 ​
evidence_reviews[3] {"source_id": "5293459776735396", "reading": "网络义", "reason": "极氪话题后单独奥利给是简短支持/鼓劲表达，具体支持事件不明，不补低俗解释。", "supports_sense_keys": ["m109-cheer"]}
SOURCE 5293459776735396 full=True offset=0:8
#极氪# 奥利给
evidence_reviews[4] {"source_id": "5326884069966316", "reading": "网络义", "reason": "奥利给与愉快并列，显示正向欢呼心情，不是指某个具体人物或物品。", "supports_sense_keys": ["m109-cheer"]}
SOURCE 5326884069966316 full=True offset=0:12
奥利给，愉快 2上海 ​
evidence_reviews[5] {"source_id": "5358057271592550", "reading": "引用讨论", "reason": "奥力给仍仅超话名；大屏太帅评价不能直接转嫁为本词的独立语义。", "supports_sense_keys": []}
SOURCE 5358057271592550 full=True offset=0:44
DYG奥力给超话共创之夜最喜欢的一个画面，这个大屏也太帅了 L小喵泪目了的微博视频 ​

## m110
CATALOG {"name": "man", "original_meaning": "英文：男人、男子汉", "current_meaning": "口语夸赞，形容人很有男人味、帅气", "mechanism": "英文单词，短视频玩梗", "period": "2024"}
reading_summary "只有徐哥愿替员工处理考核的叙述把man当中文程度评价，强调担当而不单是外貌。其余为英语普通词、Man姐角色称呼、Magic Man名称、艾man平台代称及Man Utd缩写，不能并归男人味梗。"
senses [{"key": "m110-english-noun", "meaning": "英语man可指成年男性，也可在给定英语句中泛指人。", "usage_function": "英语普通名词；须按整句而非中文梗解释。"}, {"key": "m110-masculine-evaluation", "meaning": "在很/多man等中文句式中，评价某人有被说话人视为男子气概的气质或担当。", "usage_function": "赞许形象或行为；是说话人的性别化评价，不意味着勇敢担当只属于男性。"}, {"key": "m110-name-component", "meaning": "Man/man可作为角色、作品/品牌称呼或缩写的一部分。", "usage_function": "识别专名而非把每个字母序列翻译为男人味；具体各专名不互相等同。"}]
boundary_notes ["Man姐明确为角色称呼，不能因为角色霸气就把名字当形容词。", "Magic Man在音乐相关文案中作名称，具体作品/人格定位不额外猜定。", "Man Utd中Man为Manchester的缩写成分，不是man男人。", "原表2024和短视频传播不能说明这种中英夹用始于该年，源流待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "除外貌帅气外，包含被评价为有担当的行为；与英语普通名词和名称/缩写分开。", "reason": "唯一明确程度用法夸主管主动承担工作问题，而非描述身材或外貌。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227947297348586", "reading": "本义", "reason": "报道说明佘诗曼饰演的Man姐离开SNK，Man属于剧中角色称呼，非形容男性魅力。", "supports_sense_keys": ["m110-name-component"]}
SOURCE 5227947297348586 full=False offset=0:600
【On.cc】《新聞女王2》宣傳片曝光　佘詩曼黃宗澤「開戰」火藥味濃「三料視后」佘詩曼、黃宗澤、李施嬅、高海寧、王敏奕等，主演的無綫台慶劇《新聞女王2》快將開播，昨日（30日）播出首條官方宣傳片，女主角佘詩曼（阿佘）亦於社交網上載了其中一條內地官方宣傳片。在第二季中阿佘飾演的Man姐會離開原本的電視台SNK，轉戰新的媒體公司，至於飾演其「宿敵」的李施嬅亦會轉戰新成立的新聞機構，而留下來留守SNK的則是黃宗澤。在宣傳片中，阿佘與黃宗澤有連環「挑機眼神比併」，簡單幾句對白精華片段亦已火藥味十足，阿佘以極度挑機的眼神問道：「你？外人嚟㗎喎，你叫得郁新聞界邊個呀？」配以嘲諷式失笑，盡顯視后功架，黃宗澤則以輕鬆態度還以顏色：「我真係未輸過。」、「就算嚟多十個文慧心，都唔係對我有威脅」二人張力十足的「開戰」場面期待值爆燈。在第二季中阿佘繼續大晒以黑、白色為主的靚爆鏡女強人造型，及喪拋「霸氣金句」，例如「想做王，就要守住自己嘅領土，寸土不讓」、「二流記者追流量，一流記者帶領社會」、「有新聞嘅地方就係戰場」除了說話霸氣，她採訪手法同樣霸氣，上一季，她於火災爆炸現場進行直播成為經典場口，根據預告片，她將登上直昇機、於高空中親自揸機拍攝新聞場面，相當刺激。另外，新加盟的夏文汐亦有在多條宣傳中曝光，其造型貴氣又霸氣，而且眼神中更不時流露着一股帶着魅惑味道的神秘感，相信會為新一季的劇情帶來驚喜。佘詩曼轉戰
evidence_reviews[1] {"source_id": "5250064870016582", "reading": "不足以判断", "reason": "艾man和tie吧、百du并列为签到积分渠道，是平台名称的混写部分，非独立英文man；具体平台未展开。", "supports_sense_keys": []}
SOURCE 5250064870016582 full=True offset=0:128
2025.12.31【渝众不同-这一次，要拿回属于我们的周边】超🌸：11分（11个耗）艾man：1分（1个耗签到）tie吧：2分（2个耗签到）百du送🌸：2分（2个耗）微🈯️：3分（1个耗）星品：2×11=22分总分：11+1+2+2+3+22=41分 ​
evidence_reviews[2] {"source_id": "5271446881306118", "reading": "本义", "reason": "A poet is a man who...及中文诗人是这样的人，英语名词在此泛指人，不是中文程度赞语。", "supports_sense_keys": ["m110-english-noun"]}
SOURCE 5271446881306118 full=True offset=0:130
A poet is a man who puts up aladder to a star and climbs itwhile playing a violin.~ 诗人是这样的人,他架起通向星星的梯子边爬梯子一边拉提琴。 埃德蒙·德·龚古尔 O网页链接 ​
evidence_reviews[3] {"source_id": "5304785309795442", "reading": "本义", "reason": "Mirrors与Magic Man在王嘉尔音乐话语中以名称形式出现，Man是多词名称组成部分。", "supports_sense_keys": ["m110-name-component"]}
SOURCE 5304785309795442 full=True offset=0:107
Mirrors让我们看清现实和欲望，Magic Man用魔法造就音乐海洋！@王嘉尔 //@零下巴度_0603://@王嘉尔TeamJacky研习社:王嘉尔超话想研发什么口味@王嘉尔 🤔🫧？#炫迈全球代言人王嘉尔#
evidence_reviews[4] {"source_id": "5338121891743851", "reading": "网络义", "reason": "主管说你不用多想我来处理后被夸多man，明确以英文词作中文形容评价，赞的是担当与照顾员工。", "supports_sense_keys": ["m110-masculine-evaluation"]}
SOURCE 5338121891743851 full=True offset=0:359
我在八月的最后一天提了离职这份工作让我留恋的只有我的同事们和工作氛围我的主管徐哥真的是一个很好的人平时也不会说我们 即使没有业绩 没有上门今天给他发消息辞职他都还在挽留我面对公司的考核他是这样说的 只要你想留下来 你不用多想 我来处理！ 老铁们 知道说出这句话的徐哥有多man了吧他说团队来来回回那么多人 我是为数不多的几个他特别想挽留的其实我也在纠结要不要离职 因为确实在公司交到了很好的朋友 包括前辈对我也很照顾徐哥也一直在肯定我 说我努力肯定会有结果的但是种种原因我还是选择离职 因为确实这份工作不是我想干的 以后吧也不会往这方面发展所以很感谢徐哥还有南姐 南姐真的是无时无刻都在帮助我 一开始我俩不熟 也没怎么讲话后来熟悉了 帮我谈客户 把自己客户给我为了让我不挨罚 我真的会哭死的总之这份工作我收获还是挺多的
evidence_reviews[5] {"source_id": "5358057447491522", "reading": "本义", "reason": "比分Man Utd 0-3 Bournemouth与中文曼联对照，Man是球队英文缩写成分，不是独立男人一词。", "supports_sense_keys": ["m110-name-component"]}
SOURCE 5358057447491522 full=True offset=0:135
至暗时刻...曼联0-3樱桃 卡里克下课倒计时Save Carrick now!! 🥹🫠Man Utd 0-3 BournemouthCartoon by Kaew Justtoonit, Artist from Thailand.#justtoonit#英超超话 ​

## m111
CATALOG {"name": "马超", "original_meaning": "三国历史人物，游戏英雄名", "current_meaning": "王者圈梗，多取自马超魔性语音二创，整活玩梗", "mechanism": "王者荣耀英雄，鬼畜台词二创", "period": "2020 前后"}
reading_summary "候选有游戏英雄名、借英雄名称呼操作者以及皇马超新星/盒马超盒算的跨词误命中。反复不如马超看似接力话语，却没有比较对象和语音线索，不能据此确认原表魔性台词二创。"
senses [{"key": "m111-historical-person", "meaning": "原表所列三国历史人物马超的姓名。", "usage_function": "历史人物指称，与游戏角色、真人玩家分开；本包无直接历史例。"}, {"key": "m111-game-character", "meaning": "游戏中的马超英雄名，本包王者荣耀/KPL语境明确。", "usage_function": "记比赛使用角色、讨论平衡调整，不必然在玩梗。"}, {"key": "m111-player-reference", "meaning": "在对局中用所选马超英雄的名字临时指操作者。", "usage_function": "游戏会话中的角色名转指玩家，不确认其现实姓名或身份。"}, {"key": "m111-voice-meme-pending", "meaning": "原表所列以马超魔性语音为素材的二创玩梗；本包具体台词、声音与机制待核。", "usage_function": "据称用于搞笑模仿，不能由游戏名出现便确认。"}]
boundary_notes ["皇马/超新星与盒马/超盒算跨词命中不是姓名马超。", "普通角色/操作者指称不作鬼畜语音证据；本条catalog_only限于原列二创网络义待核。", "不如马超的接力可能在复读某梗，也可能普通比较，缺上下文不强判。", "2020前后及二创来源仅原表，未核；同为游戏词不与颗秒等造边。"]
proposed_corrections [{"field": "current_meaning", "proposal": "将角色名、游戏操作者代指和未核语音二创分列，补具体台词后再判断梗义。", "reason": "三例能解释为游戏指称，没有一例给马超语音；尾例仅比较式复读。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227887629699165", "reading": "本义", "reason": "KPL赛季MVP记录将马超与镜、暃等角色按赛事列出，是英雄名，不是语音模仿。", "supports_sense_keys": ["m111-game-character"]}
SOURCE 5227887629699165 full=False offset=152:752
0241229 淘汰赛1/8决赛D4 镜微博正文20241229 淘汰1/8决赛D4 露娜微博正文20250101 淘汰1/4决赛D2 大司命微博正文📍2025KPL春季赛（北京JDG）--5次mvp20250327 常规第一轮W3D2 暃微博正文20250313 常规第二轮W2D2 夏侯惇微博正文20250315 常规第二轮W2D4 元流之子微博正文20250323 常规第二轮W3D5 镜微博正文20250329 常规第二轮W4D4 马超微博正文📍2025KPL夏季赛（苏州KSG）--10次mvp20250606 常规第一轮W1D2 暃微博正文20250619 常规第一轮W3D2 暃微博正文20250623 常规第一轮W3D6 铠微博正文20250706 常规第二轮W2D5 橘右京微博正文20250710 常规第二轮W3D2 镜微博正文20250712 常规第二轮W3D4 娜可露露微博正文20250717 常规第二轮W4D3 镜微博正文20250806 常规第三轮W2D1 镜微博正文20250813 常规第三轮W3D1 娜可露露微博正文20250825 季后赛D5败者组 娜可露露微博正文📍2025KPL年度总决赛（苏州KSG）--8次mvp20251003 擂台赛W2D2 裴擒虎微博正文20251003 擂台赛W2D2 元流之子微博正文20251003 擂台赛W2D2 暃微博正文
evidence_reviews[1] {"source_id": "5256524839520104", "reading": "不足以判断", "reason": "足球报道租来皇马超新星，马属于皇马、超属于超新星，跨词字串与历史/游戏马超无关。", "supports_sense_keys": []}
SOURCE 5256524839520104 full=False offset=547:1147
好的表现。4.周中多赛一场，鹿特丹体能不占优鹿特丹斯巴达周中进行了与福伦丹的荷兰杯比赛，他们本周是一周双赛，对手费耶诺德周中没有比赛，他们比对手多赛一场，体能劣势会更加明显，本场比赛他们的发挥可能受到限致。5.鹿特丹客战对手已经五连败鹿特丹斯巴达客场面对费耶诺德的成绩较为糟糕，他们已经在客场面对费耶诺德的比赛中五连败且一球未进，做客的鹿特丹斯巴达可能不会有太好的表现。二，03:45 法甲 里昂 VS 布雷斯特 （情报）1.里昂冬窗租来皇马超新星，首秀就打进制胜球！里昂休赛期从皇马租来了巴西超新星恩德里克，本场比赛进入名单有望迎来联赛首秀！恩德里克上周末的法国杯已经艏发登场，踢了72分钟直接打进了制胜进球，首秀可谓赢的满堂彩，本场联赛和主场首秀也盼望继续做出贡献！2.里昂队长累计禁赛，主力中卫还在踢非洲杯！里昂的主力中场，也是球队队长科伦汀-托利索（17场3球）累计五黄禁赛，此役确定缺席！同时主力中卫穆萨-尼亚凯特（16场2助）的塞内加尔国家队进入了非洲杯决赛，本场比赛也还没回来。再加上前锋马利克-福法纳（9场2球1助），拉希德-加扎尔（7场）和老伤号努瓦马也都因伤缺席，阵容并不完整！3.布雷斯特两名射手均新增伤情，进攻损失巨大！布雷斯特的进攻端连续遭遇打击，两名进攻手都在近期新增伤情！艏发前锋马马-巴尔德（13场2球2助）上轮新增伤情，右边锋拉斯卡里（11场2球1）也在训练中受伤！
evidence_reviews[2] {"source_id": "5271444369968366", "reading": "本义", "reason": "有个马超想和打野换位置，后来叫爷爷，指操作者在对局聊天；笑话不等同马超角色原语音。", "supports_sense_keys": ["m111-player-reference"]}
SOURCE 5271444369968366 full=True offset=0:65
美美体验中 我快笑死了 有个马超非要跟打野换位置 我说你让他求求你 他直接来一句 求我 马超更搞笑:爷爷 哈哈哈哈哈哈哈哈哈哈 ​
evidence_reviews[3] {"source_id": "5304779580637569", "reading": "本义", "reason": "更新、皮肤打折、马超少司缘平衡是游戏版本资讯，明确英雄调整。", "supports_sense_keys": ["m111-game-character"]}
SOURCE 5304779580637569 full=True offset=0:37
28日更新，全新小游戏上架，12款皮肤打折，马超少司缘平衡 O网页链接 ​
evidence_reviews[4] {"source_id": "5338125615235876", "reading": "不足以判断", "reason": "逛盒马超盒算、人多店小是购物体验，马超跨商店名称内部词界，不是独立马超人名。", "supports_sense_keys": []}
SOURCE 5338125615235876 full=True offset=0:192
周五被抽去当质控员下班的时候超美的晚霞🌇晚上看到大月亮~还去参与抽奖(虽然没中去吃了食糖 但是很多东西已经售罄了吃不饱又去吃了点牛杂周六去逛了一下盒马超盒算NB人超多 但是很一般 还很小第一次去商业城的天街已经荒废了 好落寞…曾经火过晚上去pm家吃饭然后去看《欢迎来龙餐馆》好看！蒋奇明真不错啊沈叔叔也很好 但是太沉重了…战争太残酷了…今天看到一只边牧居然吠我好困好累🥱明天9.1了！
evidence_reviews[5] {"source_id": "5358057699934878", "reading": "引用讨论", "reason": "多层转发重复不如马超，能见复读形式但不知比较对象、人物或所引台词，具体网络义未明。", "supports_sense_keys": []}
SOURCE 5358057699934878 full=True offset=0:48
不如马超//@丨希望你开心:不如马超//@啾啾好运连连:不如马超//@x_fire_x:不如马超

## m112
CATALOG {"name": "抽象", "original_meaning": "哲学概念，脱离具体形象", "current_meaning": "网络含义：怪异、无厘头、离谱、猎奇、难以理解的整活内容", "mechanism": "抽象 TV、早期土味主播，亚文化兴起", "period": "2024"}
reading_summary "抽象有理论/战略非具象义，与表情包奇怪搞笑的网络评价应分开。片段支持娱乐内容的怪诞风格，不表示每次都猎奇、低俗或归属某主播圈。"
senses [{"key": "m112-conceptual", "meaning": "脱离具体个别形象，以概念、一般性或非直接感官形式表达。", "usage_function": "理论、艺术分析和方案设计中的普通形容或概念。"}, {"key": "m112-absurd", "meaning": "评价表现或内容怪异、无厘头、让人觉得离谱或好笑。", "usage_function": "调侃、赞赏另类搞笑或表示难理解，褒贬依情境，不必带低俗判断。"}]
boundary_notes ["丑表情包、互相斗图支持搞笑风格，但不需要观看图片来补具体图像，也不判定图像有害。", "喜欢抽象的有笑声线索，仍不知被喜欢对象具体是哪种形式。", "同名记录另待父agent读取两端后审duplicate_entry；本段不跨范围造边。", "抽象TV/早期主播的源流与2024未核，单词用义不证明所有使用者属于同一圈。"]
proposed_corrections [{"field": "current_meaning", "proposal": "网络义写为怪异、无厘头或离谱搞笑的评价，注明不必猎奇低俗；保留普通概念义。", "reason": "两条明确表情包例都在描述朋友逗趣，普通理论/品牌战略两例更非整活。"}, {"field": "period", "proposal": "2024标原表记录，不能当首次出现年份。", "reason": "现用例不能证明起点，原表自身早期传播叙述亦未核。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227517452749810", "reading": "本义", "reason": "文学分析将具体政治人物推向抽象的造物，明确具体/概念对照，非离谱搞笑评价。", "supports_sense_keys": ["m112-conceptual"]}
SOURCE 5227517452749810 full=False offset=1224:1824
以雨名，志喜也。”——开宗明义，指出“命名”的行为是为了铭记和彰显“喜悦”。- **承于“事”**：叙述降雨过程，其喜悦是具体的、公共的、有原因的（解民之忧）。- **转于“理”**：通过问答，揭示“乐”与“雨”的因果关系，使“喜”脱离了单纯的情绪，成为一种建立在理性认知之上的深沉感激。- **合于“空”**：“归之造物。造物不自以为功，归之太空。太空冥冥，不可得而名。”——最终，功绩的归属被层层解构，从具体的政治人物（太守、天子）推向抽象的“造物”，最终归于无可名状的“太空”。此处的“不可得而名”与开篇的“亭以雨名”形成了**绝妙的辩证循环**：始于“命名”以志喜，终于“无名”而达至喜乐的至高境界——与宇宙本体合一的超然之喜。**2. 《寒食帖》：从“惜春”到“死灰”的下行漩涡**- **起于“惜”**：“年年欲惜春，春去不容惜。”——一种主动的、带有意愿的情感，却遭遇了无情规律的挫败。- **承于“苦”**：“今年又苦雨，两月秋萧瑟。”——“苦雨”成为命运摧残的象征，它不止于一日，而是漫长的“两月”，直接将生机勃勃的春天变为肃杀的“秋”。- **转于“污”与“病”**：“泥污燕支雪”、“何殊病少年”。最美的意象（海棠如雪）被玷污，最富生命力的阶段（少年）被疾病侵蚀，洁净与污浊、青春与衰朽形成残酷对比。- **合于“穷”与“灭”**：“君门深九重，坟墓在万里。”——空间上的双重隔
evidence_reviews[1] {"source_id": "5271447141354807", "reading": "本义", "reason": "把抽象战略转为可感知香气，与具象嗅觉方向对照，是设计方法普通术语。", "supports_sense_keys": ["m112-conceptual"]}
SOURCE 5271447141354807 full=False offset=157:757
味点缀，而是品牌独有的、可感知的身份语言。Maurizio Predieri 梳理的七步方法论，专为品牌打造专属嗅觉标识，以神经科学与设计理论为根基，核心是通过系统化流程，让香气贴合品牌内核。我们与他对话，聚焦品牌嗅觉设计的核心逻辑与实操关键。它与传统气味营销的核心区别在初衷：前者是一套完整流程，目标是打造有辨识度、贴合品牌内核的嗅觉标识；后者只追求好闻，而前者要让香气成为承载品牌记忆的专属符号，闻之即联想品牌。品牌嗅觉设计的关键，是将抽象战略转化为可感知的感官体验，让品牌愿景落地为具象嗅觉方向，贴合品牌定位，让用户通过香气感知品牌气质。这一切始于共情倾听，最终形成嗅觉设计纲要——它捕捉品牌情绪与受众需求，将模糊感受转化为可执行蓝图，避免香气脱离品牌内核。嗅觉标识的品质在创作阶段定型，经反复迭代让设想与香气契合；连贯性则在落地场景中验证，确保香气在各类场景传递一致气质。判断其是否合格，核心是与品牌的共鸣和辨识度：普通香水易被替代，而品牌嗅觉标识需与内核同频，自带专属气质。这份共鸣需长期检验，通过反馈复盘微调，让嗅觉标识成为品牌常态才算成功。跨场景复制的关键，是标准化创作方法与应用准则，而非香气本身，确保不同场景中香气不稀释品牌气质。行业常见误区，是将香气当装饰：选大众化香气无记忆点，或选用与品牌脱节的香气，反而造成认知混乱。此外还需坚守伦理，不将香气作为情绪操控工具，精准把控调性，
evidence_reviews[2] {"source_id": "5326890463134607", "reading": "网络义", "reason": "姐姐喜欢抽象的紧接大量笑声，语境倾向怪诞搞笑内容而非概念艺术；具体对象缺失，不补风格细节。", "supports_sense_keys": ["m112-absurd"]}
SOURCE 5326890463134607 full=True offset=0:28
姐姐喜欢抽象的//@曾沛慈:哈哈哈哈哈哈哈哈哈哈哈哈哈哈
evidence_reviews[3] {"source_id": "5357676424860549", "reading": "网络义", "reason": "正文说抽象丑表情包出场令人笑出声，直接把词用于逗趣的非常规表情包风格。", "supports_sense_keys": ["m112-absurd"]}
SOURCE 5357676424860549 full=True offset=0:55
#汪苏泷被抽象丑表情包戏耍40秒#抽象丑表情包出场的时候我笑出声，汪苏泷无奈摇头的样子特别可爱#汪苏泷演唱会#
evidence_reviews[4] {"source_id": "5357686046328257", "reading": "引用讨论", "reason": "仅节目抽象剧透话题中出现，正文只表达期待，未说明剧透如何抽象，不单凭标签断言。", "supports_sense_keys": []}
SOURCE 5357686046328257 full=True offset=0:41
期待值拉滿😍@摩登兄弟刘宇宁#2026共创之夜节目抽象剧透##刘宇宁#摩登兄弟超话
evidence_reviews[5] {"source_id": "5358057808986460", "reading": "网络义", "reason": "群聊用抽象表情包斗图并被形容真实搞笑，词修饰社交娱乐素材，非理论概念。", "supports_sense_keys": ["m112-absurd"]}
SOURCE 5358057808986460 full=True offset=0:127
黄一帅群聊记录大公开！屏幕上全是抽象表情包互相斗图，黄子弘凡在线声讨两位兄弟的高冷。大帅更是一本正经地表示自己从不用个人表情包，用的全是一诺的，损友之间的互动日常真的既真实又搞笑！#2026王者荣耀共创之夜# L爱吃蟹黄堡的堡-去黄油减脂版的微博视频 ​

## m113
CATALOG {"name": "阿玛特拉斯", "original_meaning": "日语：天照（神话太阳女神，动漫不灭黑火）", "current_meaning": "模仿捂眼动作念台词，中二搞笑整活", "mechanism": "日语「天照」空耳，火影手游佐助技能台词，主播 coke 演绎", "period": "2024"}
reading_summary "两例把阿玛特拉斯和南无、入定、飞升等混搭作玩笑式念咒/祝愿，已支持脱离原角色的语用扩展。孤立口号、用户名和看图反应不足验证捂眼动作；天照神话、游戏技能与主播传播必须拆开待核。"
senses [{"key": "m113-mythic-name-pending", "meaning": "原表称为日语天照神名的汉字记音；语言对应和神话指称未以本包核实。", "usage_function": "若为神名应与动漫技能同名区分，不能把两对象视为一个。"}, {"key": "m113-game-call-pending", "meaning": "原表称火影相关天照技能台词的记音，具体角色/版本及黑火设定本包待核。", "usage_function": "可作为游戏或动漫招式名，不必然是二创。"}, {"key": "m113-spell-play", "meaning": "将阿玛特拉斯当作夸张咒语式口号，和宗教修辞或祝愿话语拼接。", "usage_function": "戏谑祈愿、自我安慰或中二化表达，不据此判断宗教信仰。"}, {"key": "m113-pose-pending", "meaning": "原表所述捂眼并念台词的模仿动作，本包未可见验证。", "usage_function": "被用来给某种姿势/行为命名的可能性存在，具体动作和语调待核。"}]
boundary_notes ["南无的搭配是本帖语言混用，不证明与佛教或其他咒语有共同来源。", "你再阿玛特拉斯可看出动词化，但未看照片，不能补出一定捂眼。", "我找人弄你是文中措辞，伴造型好看评价不够证明实际威胁意图。", "主播coke、2024、空耳与日语准确形式均待核，不做外部源流推断。"]
proposed_corrections [{"field": "original_meaning", "proposal": "分列神话神名和动漫/游戏技能名，并标来源/语言对应待核。", "reason": "原表把神与黑火并括，不能混作同一指称，包内又未给原作说明。"}, {"field": "current_meaning", "proposal": "增加已支持的咒语式拼接玩笑；捂眼模仿另标未核。", "reason": "两例确实南无阿玛特拉斯，一例入定飞升；文字未描述捂眼动作。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227185461532117", "reading": "不足以判断", "reason": "只有阿玛特拉斯五字，无对象或动作，不能判断是在喊招式还是命名内容。", "supports_sense_keys": []}
SOURCE 5227185461532117 full=True offset=0:7
阿玛特拉斯 ​
evidence_reviews[1] {"source_id": "5250042870891771", "reading": "网络义", "reason": "新年祝愿幸福、继续加油后接百无忌吧南无阿玛特拉斯无意冒犯，把词拼成戏谑祝祷收尾。", "supports_sense_keys": ["m113-spell-play"]}
SOURCE 5250042870891771 full=True offset=0:85
好想发一条煽情的正能量威逼虽然看着很二可是我觉得还是有必要发，今年辛苦了来年也没有什么宏愿，希望大家都幸福，明年也会加油的。百无忌吧南无阿玛特拉斯无意冒犯送花是给 ​​​
evidence_reviews[2] {"source_id": "5282655625025528", "reading": "不足以判断", "reason": "纯五字口号没有语境，出现本身不证明动作、神名或游戏义。", "supports_sense_keys": []}
SOURCE 5282655625025528 full=True offset=0:5
阿玛特拉斯
evidence_reviews[3] {"source_id": "5315317723302590", "reading": "不足以判断", "reason": "看图后说你再阿玛特拉斯并夸造型，显示可能给姿势命名，但不看图无法确认捂眼或原招式。", "supports_sense_keys": []}
SOURCE 5315317723302590 full=True offset=0:53
转载了@TF_ING穆祉丞MUA 的微博图片你再阿玛特拉斯我找人弄你 该说不说这套造型好看 拍的也好看 ​
evidence_reviews[4] {"source_id": "5337850629063809", "reading": "网络义", "reason": "老僧、接受崩溃、入定、飞升后念南无阿玛特拉斯，是夸张自我镇定的咒语式混搭。", "supports_sense_keys": ["m113-spell-play"]}
SOURCE 5337850629063809 full=True offset=0:36
淡定。如老僧一般接受所有崩溃。已入定。已飞升。南无阿玛特拉斯。保持。 ​
evidence_reviews[5] {"source_id": "5358057091764922", "reading": "不足以判断", "reason": "仅@嗯对阿玛特拉斯用户名含词，正文谈剧限免，与目标独立用义无关。", "supports_sense_keys": []}
SOURCE 5358057091764922 full=True offset=0:27
//@嗯对阿玛特拉斯:难怪它的剧老是限免，去年那个也是

## m114
CATALOG {"name": "高雅人士", "original_meaning": "本义：品味高雅的人", "current_meaning": "反话，用来调侃低俗、猎奇的抽象内容爱好者", "mechanism": "反讽抽象圈梗，反向调侃", "period": "2025"}
reading_summary "原表仅释为反讽低俗爱好者过窄。两例显示和跳舞有关的标签或内容名称，其中跳高雅人士明确是动作名式用法，具体舞蹈/人物未明；画家例是看似高雅其实不配的普通评价反转，不足证明固定抽象圈身份。"
senses [{"key": "m114-refined-person", "meaning": "品味、举止被认为雅致有修养的人。", "usage_function": "普通评价，也可置于看似高雅其实不是的对比中；是评价而非客观认证。"}, {"key": "m114-ironic-label-pending", "meaning": "原表所列对低俗或猎奇内容爱好者的反话称呼；本包特定群体义待核。", "usage_function": "若使用反讽可反向调侃品味，但不能把所有舞蹈或企鹅指称归为低俗。"}, {"key": "m114-dance-label", "meaning": "高雅人士被当作某段舞蹈、动作或相关表演的名称/标签，具体所指待核。", "usage_function": "可说跳高雅人士，表示模仿该内容，不等同形容某人品味。"}]
boundary_notes ["民族舞并不因与高雅人士相连就低俗或猎奇。", "跳高雅人士支持动作名用法，但不核定原舞者、舞种、音乐或起源。", "奇怪的企鹅可能是角色/图片昵称，没看对象则指称待核。", "2025及反讽抽象圈源流未核；与抽象同帖不建立near_meaning。"]
proposed_corrections [{"field": "current_meaning", "proposal": "分列普通品味称呼、待核反讽群体义、已见舞蹈/动作标签义。", "reason": "跳高雅人士在句中是动作宾语；画家看似高雅的句子保留高雅普通褒义与实际评价的对照。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227932213578825", "reading": "不足以判断", "reason": "学会高雅人士跳的民族舞，可能指雅致舞者也可能特定昵称/梗舞，缺人物与动作细节，不判低俗。", "supports_sense_keys": []}
SOURCE 5227932213578825 full=True offset=0:16
把高雅人士跳的民族舞全学会了 ​
evidence_reviews[1] {"source_id": "5250055170949882", "reading": "网络义", "reason": "别人考核他在下面跳高雅人士，并以自己造梗、抽象小孩评价，明确把词作舞蹈/动作标签。", "supports_sense_keys": ["m114-dance-label"]}
SOURCE 5250055170949882 full=False offset=201:499
候留下不舍的眼泪 即使台下的灯牌属于自己的很少 是一个特别特别珍惜粉丝的人 豆德满分 放心吧公开三年没有任何争议 有分寸珍惜羽翼会抓住一切机会 很老实不玩烂梗 身材很好腕线过裆 还是青年音 声控有福了 而且手也很好看 手控也有福了 他说他相信努力会有回报的 事实他也用行动践行了这句话 我一直都觉得魏子宸像茶需要慢慢品才能品出他独特的味道 是一款细水长流陪伴感很强的小孩 真的入股不亏 而且他也很抽象 老是自己造梗 别人在上面考核他在下面跳高雅人士 爱玩第五人格的抽象小孩 今年14岁 身高180 射手座 不爱吃苦瓜的小孩却一直在吃苦 但是没关系 会苦尽甘来的！谢谢你们的支持宸丝真的很感动很感激
evidence_reviews[2] {"source_id": "5282427813758455", "reading": "引用讨论", "reason": "正文措辞杂乱，目标只在话题中；无法认清对象或话题与所谓坏人士的关系。", "supports_sense_keys": []}
SOURCE 5282427813758455 full=True offset=0:64
“苟延残喘”意思是爷爷奶奶辈的还在，非常坏透的人士，谎称告急去世。预计老东西流窜了，在电信园区附近。#高雅人士# @大鹏英语 ​
evidence_reviews[3] {"source_id": "5304435383471854", "reading": "不足以判断", "reason": "仅@争做高雅人士账号含词，转发评论浪漫，不是独立高雅人士评价。", "supports_sense_keys": []}
SOURCE 5304435383471854 full=True offset=0:98
浪漫疯子//@争做高雅人士:结了//@小狗妹了没:我靠//@莱恩lyne:好浪漫//@小狗成长记录:流泪了//@心事是蛋蛋的:卧槽啊啊啊啊//@拔你腿毛揪你头发:天呐//@我怎么变同妻了:💧好浪漫
evidence_reviews[4] {"source_id": "5338019565666649", "reading": "本义", "reason": "看似高雅人士其实上不了台面用普通高雅评价构成反差，表达对画家的不满；不能据此证明他属某网络圈或判断事件真相。", "supports_sense_keys": ["m114-refined-person"]}
SOURCE 5338019565666649 full=True offset=0:71
刷到关注了很多年的男水墨画家画了指甲钳，立马取关拉黑，热点事件就是个照妖镜，看似高雅人士其实是个上不了台面的东西，79年老登难改吃💩本性。 ​
evidence_reviews[5] {"source_id": "5358049642153325", "reading": "不足以判断", "reason": "奇怪的企鹅后接高雅人士似为指称/标签，缺被指形象，不能确定人群义或舞蹈义。", "supports_sense_keys": []}
SOURCE 5358049642153325 full=True offset=0:14
之前有个奇怪的企鹅，高雅人士

## m115
CATALOG {"name": "颗秒", "original_meaning": "One Tap，一发子弹击杀对手", "current_meaning": "游戏梗，一枪爆头秒杀；引申为一击直接搞定", "mechanism": "无畏契约游戏 One Tap 中文叫法，二创动画出圈", "period": "2025"}
reading_summary "颗秒的游戏瞬间击败意味及向文娱评价的迁移有文本支持，但一枪、爆头、精确One Tap机制未从片段验证。称公司已被颗秒是情绪化压倒比喻，不能断言现实攻击意图。"
senses [{"key": "m115-game-instant-defeat", "meaning": "在游戏语境中迅速击败或被击败，带瞬间秒掉的意味；本包不能核定是否必为一发爆头。", "usage_function": "描述或模仿操作效果，可拿反被秒来制造失败笑点。"}, {"key": "m115-one-tap-pending", "meaning": "原表所列无畏契约One Tap、一发子弹爆头击杀的专门义，严格机制与词源待核。", "usage_function": "若作技术术语须具体对局/规则证明，不能从秒字推得爆头。"}, {"key": "m115-figurative-overwhelm", "meaning": "脱离游戏，夸张说一方一下压倒、击败或搞定另一方。", "usage_function": "可赞表演冲击力，也可用作不满发泄，不等于真实暴力计划。"}]
boundary_notes ["被花颗秒的花是玩家名、敌人还是别物不明，不补具体游戏击杀画面。", "用户名中颗秒你不算正文独立用例；不耍颗秒缺动作对象。", "2025、二创动画出圈与One Tap对应仅原表，未核。", "与马超同属游戏不能建立语义边；与其他秒类表达没有两端证据不造变体。"]
proposed_corrections [{"field": "current_meaning", "proposal": "区分片段支持的快速击败/压倒用法与严格一发爆头机制，后者待核。", "reason": "弹幕仅说确实秒了，歌手赞语和对公司的不满都是非实际射击场景。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227936082825009", "reading": "引用讨论", "reason": "转述表演颗秒后下一秒反被颗秒、弹幕说确实秒了，支持瞬间击败的游戏笑点，但没有弹数或爆头信息。", "supports_sense_keys": ["m115-game-instant-defeat"]}
SOURCE 5227936082825009 full=True offset=0:46
：给大家表演一个颗秒好吧弹幕：想瓦龙了（下一秒被花颗秒）弹幕：确实秒了/难道它真是赋能哥 ​
evidence_reviews[1] {"source_id": "5261281500071494", "reading": "网络义", "reason": "问合作舞台并向SM发不满，说已被我颗秒，把击败比喻用于情绪发泄，非提供现实伤害行动。", "supports_sense_keys": ["m115-figurative-overwhelm"]}
SOURCE 5261281500071494 full=True offset=0:32
宁艺卓超话 ？？？SM你老冯已被我颗秒#宁艺卓合作舞台呢# ​
evidence_reviews[2] {"source_id": "5282479044824396", "reading": "不足以判断", "reason": "颗秒只在@凌辰拾赫光-张家玮来打瓦颗秒你账号内，转发内容无操作叙述。", "supports_sense_keys": []}
SOURCE 5282479044824396 full=True offset=0:132
🔒//@Puppyxiii://@凌辰拾赫光-张家玮来打瓦颗秒你://@嘿哈嘿哈嘻哈://@小zhou不吃面包边ovo://@简直太萌://@-小鱼核桃包ovo://@凌点三十分KIM11://@豆芽腮猫_://@你说万事皆如我心://@你说万事皆如我心:转发微博
evidence_reviews[3] {"source_id": "5293528214405277", "reading": "不足以判断", "reason": "那个颗秒了呗回指不明，引用也未给谁被谁压倒，不能精确落定用法。", "supports_sense_keys": []}
SOURCE 5293528214405277 full=True offset=0:23
那个颗秒了呗//@芒蛇出洞:麦麸和眉粉一样简单
evidence_reviews[4] {"source_id": "5326853474880381", "reading": "网络义", "reason": "歌手直播里夸万妮达太牛、称颗秒，把瞬间压倒/惊艳效果移用于舞台评价，非游戏击杀。", "supports_sense_keys": ["m115-figurative-overwhelm"]}
SOURCE 5326853474880381 full=True offset=0:26
#歌手直播# 颗秒难道这就是赋能怪？万妮达太牛了 ​
evidence_reviews[5] {"source_id": "5358057089664044", "reading": "不足以判断", "reason": "不耍颗秒只有否定和短词，超话也不说明在玩游戏还是拒绝模仿，具体所指保留未知。", "supports_sense_keys": []}
SOURCE 5358057089664044 full=True offset=0:18
再厲害點保護你超话  不耍颗秒 ​

## m116
CATALOG {"name": "我要验牌", "original_meaning": "电影赌桌台词，查验扑克牌", "current_meaning": "整活口头禅，检查、核验、挑漏洞，搭配“给我擦皮鞋”连用", "mechanism": "赌侠 2 台词，三国杀玩家翻红，全网二创", "period": "原片 1991，2025 爆火"}
reading_summary "我要验牌既可字面要求查验牌，也被借作对数字、身份或身体表现求核看的调侃。和给我擦皮鞋的成组模仿有两条明确文字线索：儿子学切片腔调，以及游戏剧情两句突然带语音并被称玩梗；裸并列不单独作关系证据。具体原片、角色、1991/2025均待核。"
senses [{"key": "m116-card-check", "meaning": "字面要求检查牌的内容或状态。", "usage_function": "牌局中的查验请求；本包提及三国杀也不能自动证明发生实际验牌。"}, {"key": "m116-playful-inspection", "meaning": "把验牌借用于对某项说法、次数、身份或外在表现要求看看/核实。", "usage_function": "表达不信、好奇或调侃式查验；不必每次都意在找漏洞，具体对象须靠语境。"}, {"key": "m116-quotation", "meaning": "将我要验牌作为可模仿的台词，或与给我擦皮鞋成组引用。", "usage_function": "学腔调、移用语音和制造识梗笑点；关系仅限被文字说明的成组引用，不证明源流。"}]
boundary_notes ["你是小弟弟还是小妹妹与扯衣服的例子有窥看/身份调侃可能，不能代替当事人自我认同，更不推断真实身体、年龄或现场动作。", "四次最多的疑问体现核查态度，不核验所述次数。", "裸两句并列、同事三句清单或广告转发中的并排，不单独证明特定影视出处。", "原表赌侠2、1991、2025、三国杀翻红待核；同名记录未读另端不建duplicate_entry。"]
proposed_corrections [{"field": "current_meaning", "proposal": "区分检查/怀疑的情境借用与直接台词模仿；搭配关系仅表述已见成组引用。", "reason": "数字质疑、身份玩笑与学腔调具有不同功能，不可都释成挑漏洞。"}, {"field": "mechanism/period", "proposal": "原片名、角色归属、1991及2025爆火标为原表源流待核。", "reason": "两条强成组例都未说明原片，且本次不访问媒体。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates [{"source": "m116", "target": "m117", "source_sense": "m116-quotation", "target_sense": "m117-quotation", "type": "paired_quotation", "confidence": "high", "status": "candidate", "claim": "在已读文字中，两句被作为一组学腔调的台词或游戏中的成组语音引用。", "reason": "5237040109323673明确儿子看切片、天天学着腔调后接两句；5357867104472283明确前面说第一句到第二句就发笑，且就这两句突然来语音、就是想玩梗。两种文字线索均超出单纯同帖并列。", "source_ids": ["5237040109323673", "5357867104472283"], "evidence_roles": [{"source_id": "5237040109323673", "scope": "supplementary_new", "role": "explicit_paired_imitation"}, {"source_id": "5357867104472283", "scope": "primary_m117_and_supplementary_overlap", "role": "explicit_paired_game_quotation_count_once"}], "limitations": ["仅限成组引用，不是同义、相互衍生、共同来源已核实或所有场景必须搭配。", "不确认具体电影/游戏原作、原演员、1991或2025年份、首创与最初传播。", "三条其他裸并列补充/主包例不独立升级关系；同一游戏评论跨阅读材料仅算一个源。", "父agent已有判断已读，但本候选依据实际正文线索；一致判断不构成人类独立验证，仍须逐边复核。"]}]
evidence_reviews[0] {"source_id": "5226324482329498", "reading": "不足以判断", "reason": "对求安利图二的团接我要验牌，可能要看图或逗趣，但图未读、具体查什么不明，不认作真实查牌。", "supports_sense_keys": []}
SOURCE 5226324482329498 full=True offset=0:35
我要验牌//@说了你也不懂就当我缺爱吧://@吱粒贝甜:求安利图二的团
evidence_reviews[1] {"source_id": "5271301746854594", "reading": "引用讨论", "reason": "仅给我擦皮鞋、我要验牌裸并列，可记录共现但缺模仿/引用说明，不作为成组关系核心证据。", "supports_sense_keys": []}
SOURCE 5271301746854594 full=True offset=0:12
给我擦皮鞋，我要验牌 ​
evidence_reviews[2] {"source_id": "5293271551050408", "reading": "网络义", "reason": "先问小弟弟还是小妹妹再说我要验牌，把查验借用于所问身份的调侃；不据此确定对方性别或身体。", "supports_sense_keys": ["m116-playful-inspection"]}
SOURCE 5293271551050408 full=True offset=0:17
你是小弟弟还是小妹妹呀我要验牌 ​
evidence_reviews[3] {"source_id": "5315191845422180", "reading": "引用讨论", "reason": "怎么又扯衣服后引号引用我要验牌，将核看台词与衣着动作并置，支持非牌局的玩笑性核看，但画面未见。", "supports_sense_keys": ["m116-playful-inspection"]}
SOURCE 5315191845422180 full=True offset=0:13
怎么又扯衣服，“我要验牌”
evidence_reviews[4] {"source_id": "5337657501549189", "reading": "网络义", "reason": "对4次、吕一最多连发疑问后要求验牌，表达对次数/排名说法的质疑，非字面纸牌检查。", "supports_sense_keys": ["m116-playful-inspection"]}
SOURCE 5337657501549189 full=True offset=0:15
4次？吕一最多？我要验牌。 ​
evidence_reviews[5] {"source_id": "5358030581402880", "reading": "不足以判断", "reason": "三国杀、我要验牌、炸弹猫、感谢堆接，知道游戏话语背景仍不能判断是在实际查牌还是复述口号。", "supports_sense_keys": []}
SOURCE 5358030581402880 full=True offset=0:17
三国杀我要验牌炸弹猫感谢感谢呀 ​

## m117
CATALOG {"name": "给我擦皮鞋", "original_meaning": "电影赌神嚣张台词，命令对方擦鞋", "current_meaning": "抽象玩梗，夸张装逼、挑衅的搞笑台词", "mechanism": "出自赌侠 2，和“我要验牌”配套台词", "period": "原片 1991，2025 爆火"}
reading_summary "给我擦皮鞋有家人帮忙的真实擦鞋叙述，不能全标嚣张命令；也有网络中摆强势架子的命令式话语和明确游戏台词模仿。和我要验牌的候选仅在m116存一条，补例去重计数。"
senses [{"key": "m117-shoe-care", "meaning": "替说话人擦拭皮鞋的实际动作，可作请求、命令或陈述的一部分。", "usage_function": "描述家务照料或服务，不天然含羞辱。"}, {"key": "m117-dominance-taunt", "meaning": "以让别人给自己擦鞋的命令摆出高人一等姿态或进行挑衅。", "usage_function": "可用于调侃/嘲弄，也可能贬辱；是否真实命令及伤害意图须另看情境。"}, {"key": "m117-quotation", "meaning": "把给我擦皮鞋当作被模仿/移用的台词，特定语境和我要验牌成组出现。", "usage_function": "学腔调、引用声音或剧情逗趣，不等于作者亲自要求现实对象服从。"}]
boundary_notes ["会给我擦皮鞋的会使全句成为家人照顾的陈述，不可截出词形当命令。", "林宥嘉给我擦皮鞋（拖孩）可能演出玩笑或实际互动，未看媒体不能确证。", "对不明对象的滚出来命令带贬斥姿态，不确认现实身份或把视频转发等同作者实际威胁。", "原表赌侠2、电影赌神角色归属、1991/2025仍待核；游戏评论仅证明用户识别两句玩梗。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "分列普通擦鞋服务、强势挑衅及台词引用，删去所有命中都搞笑装逼的泛化。", "reason": "一例赞家人照料，另一例在转述游戏语音，功能不同。"}, {"field": "mechanism/period", "proposal": "把具体原片、角色和年代标为待核，不由paired_quotation候选反推。", "reason": "已读文字没有原片证据。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227549509557879", "reading": "本义", "reason": "赞公婆拿快递、擦皮鞋、盛饭、买衣服，是感激照料的陈述，非侮辱或台词。", "supports_sense_keys": ["m117-shoe-care"]}
SOURCE 5227549509557879 full=True offset=0:101
时常觉得自己好幸福有一份不错的工作 不用担心失业薪资也还不错同事都好相处还有世界上最好的公公婆婆会帮我拿快递会给我擦皮鞋会给我盛饭会给我买衣服等等等还有一个可爱的女儿采薇有时候也可爱我要更加热爱生活 ​
evidence_reviews[1] {"source_id": "5271042291404036", "reading": "引用讨论", "reason": "我同事每天后接擦皮鞋/验牌/牌没有问题，显示转述日常口头重复，可支持引用用法，但没有腔调或出处说明，不独立作为关系核心。", "supports_sense_keys": ["m117-quotation"]}
SOURCE 5271042291404036 full=True offset=0:24
我同事每天：给我擦皮鞋 我要验牌 牌没有问题 ​
evidence_reviews[2] {"source_id": "5293180845038690", "reading": "引用讨论", "reason": "代言话题中转发两句并笑，显为所引话语，不清楚原场景或模仿动作；并排和笑声不独证成组原出处。", "supports_sense_keys": []}
SOURCE 5293180845038690 full=True offset=0:62
哈哈哈哈哈哈#田栩宁德施曼代言人# ⚡#智享生活 栩你安心# //@-浅韵深蓝-:给我擦皮鞋，我要验牌#田栩宁德施曼代言人#
evidence_reviews[3] {"source_id": "5314928313373842", "reading": "不足以判断", "reason": "林宥嘉给我擦皮鞋（拖孩）接演唱会回忆，可能套梗或现场互动，不凭未看画面判断真擦鞋或台词来源。", "supports_sense_keys": []}
SOURCE 5314928313373842 full=True offset=0:138
林宥嘉给我擦皮鞋（拖孩）大众中的小众，小众中的大众从2017TGY、2019idol到2026超级管家从你的30岁听到我的30岁喜欢yoga是第10个年头了，听你的talking能感受到，时间会让人成长让人改变，希望你可以保持快乐，不要emo，希望我们都成长为更好的大人！ ​
evidence_reviews[4] {"source_id": "5336889856890313", "reading": "网络义", "reason": "向不明对象说赶紧滚出来给我擦皮鞋，把擦鞋命令用于强势贬斥/挑衅话语；不认定现实服务或行动计划。", "supports_sense_keys": ["m117-dominance-taunt"]}
SOURCE 5336889856890313 full=True offset=0:52
#孙宇晨说长文写了十几个小时#我很好奇，负尸岐是哪位？赶紧滚出来给我擦皮鞋 L稚纯ohos的微博视频 ​
evidence_reviews[5] {"source_id": "5357867104472283", "reading": "引用讨论", "reason": "评论游戏剧情明确两句突然有语音、就是想玩梗、第二句令人笑，是成组引用的直接文字线索；原片和年份仍无证明。此源与补例相同，仅计一次独立证据。", "supports_sense_keys": ["m117-quotation"]}
SOURCE 5357867104472283 full=True offset=0:142
前面说“我要验牌”还能勉强绷住，到“给我擦皮鞋”实在是蚌埠住了哈哈哈哈哈，小瓜超得意，而且你们居然真擦啊，连鞋擦都备好了，还好我有好好穿鞋进去没光脚据点首通特殊剧情本来没语音的，就这两句突然来语音了，燕子就是想玩梗，偷牌揭穿之后怎么还要打架清场的，江南西府四大恶霸据点都挺好玩 ​​​

## m118
CATALOG {"name": "胖猫", "original_meaning": "当事人网名（游戏代练）", "current_meaning": "指代该社会事件，讨论恋爱、金钱、舆论反转相关话题", "mechanism": "2024 重庆感情悲剧事件当事人网名", "period": "2024"}
reading_summary "胖猫六例为广告标签堆砌、用户名、胖猫宠爱/撸猫日常。没有清楚指向原表社会事件或当事人的正文，不能借用户名和亲子鉴定广告补造事件关联，更不能复述未核舆论指控。"
senses [{"key": "m118-fat-cat", "meaning": "体态较胖的猫，或对猫的亲昵描述。", "usage_function": "宠物观察、抚摸等普通日常指称。"}, {"key": "m118-affectionate-metaphor-pending", "meaning": "把受宠的人或形象昵称为胖猫的可能用法，具体所指待核。", "usage_function": "亲昵比喻或称呼，不等于特定网名人物。"}, {"key": "m118-person-event-pending", "meaning": "原表所说当事人网名及由此代指的社会事件；本包无可确认指向的正文。", "usage_function": "若讨论恋爱、金钱、公共事件须有具体指称，人物和事件事实另核。"}]
boundary_notes ["含胖猫的账号名既可能普通昵称也可能用典，单看账号不能确认现实人物。", "两份亲子鉴定标签模板只有字串拼接，无主谓事实叙述，不得建立胖猫与亲子鉴定事件关系。", "原表重庆、2024、职业、所谓舆论反转均未在本包核实，保留原资料但不替其背书。", "不将社会悲剧人物天然视作娱乐梗，也不从宠物语境推导对当事人的侮辱。"]
proposed_corrections [{"field": "current_meaning", "proposal": "将特定人物/事件代指标待核，并保留普通胖猫与不明昵称的消歧。", "reason": "六候选均不能独立支持该事件义，不能把全部词形频次当事件讨论量。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227958441874118", "reading": "不足以判断", "reason": "亲子鉴定广告模板在有个人隐私亲子鉴定吗后黏胖猫，无说明谁或何事，不支持事件义。", "supports_sense_keys": []}
SOURCE 5227958441874118 full=False offset=3274:3800
##六合区dna个人隐私亲子鉴定检测资质##六合区dna个人隐私亲子鉴定费用是多少##六合区个人隐私亲子鉴定部门电话##六合区个人隐私亲子鉴定收费##六合区亲子隐私鉴定##六合区江北个人隐私亲子鉴定中心##六合区那家个人隐私亲子鉴定正规##六合区市个人隐私亲子鉴定机构排名##六合区产前个人隐私亲子鉴定哪里有##六合区个人隐私亲子鉴定被骗案例##六合区胎儿个人隐私亲子鉴定在哪里##六合区市个人隐私亲子鉴定流程##六合区有个人隐私亲子鉴定吗胖猫##六合区个人隐私亲子鉴定不违法##六合区个人隐私亲子鉴定妻子出轨##六合区个人隐私亲子鉴定咨询中心##六合区拍照个人隐私亲子鉴定机构##六合区做个人隐私亲子鉴定##六合区哪儿做个人隐私亲子鉴定吗##六合区正规的个人隐私亲子鉴定##六合区按摩个人隐私亲子鉴定中心##六合区哪里可以查个人隐私亲子鉴定##六合区私立个人隐私亲子鉴定机构##六合区哪些机构个人隐私亲子鉴定##六合区dna个人隐私亲子鉴定隔代能做吗##六合区个人隐私亲子鉴定时间多长##六合区哪几家做个人隐私亲子鉴定##六合区个人隐私亲子鉴定机构##六合区毛发个人隐私亲子鉴定哪家好##六合区做个人隐私亲子鉴定在哪里##六合区个人隐私亲子鉴定机构#
evidence_reviews[1] {"source_id": "5261291203592682", "reading": "不足以判断", "reason": "只在@全网最尊重胖猫的博主QvQ账号中含词，正文可爱、想捏未指明胖猫事件。", "supports_sense_keys": []}
SOURCE 5261291203592682 full=True offset=0:71
//@一罐怪味雪碧:好想捏她…//@饿到吃饱回家:我理解你//@文猫猫的饲养员:好可爱//@全网最尊重胖猫的博主QvQ:握草啊啊啊啊啊啊啊啊啊
evidence_reviews[2] {"source_id": "5293547406493770", "reading": "不足以判断", "reason": "另一地名亲子鉴定标签堆砌同样黏胖猫，属于无语义展开的关键词，不是可用事件叙述。", "supports_sense_keys": []}
SOURCE 5293547406493770 full=False offset=3035:3471
定##临海市私人亲子鉴定机构亲子鉴定必须去##临海吗##临海亲子鉴定哪家最好##临海临海亲子鉴定##临海大渡口哪有亲子鉴定##临海dna亲子鉴定检测资质##临海dna亲子鉴定费用是多少##临海亲子鉴定部门电话##临海亲子鉴定收费##临海亲子隐私鉴定##临海江北亲子鉴定中心##临海那家亲子鉴定正规##临海市亲子鉴定机构排名##临海产前亲子鉴定哪里有##临海亲子鉴定被骗案例##临海胎儿亲子鉴定在哪里##临海市亲子鉴定流程##临海有亲子鉴定吗胖猫##临海亲子鉴定不违法##临海亲子鉴定妻子出轨##临海亲子鉴定咨询中心##临海拍照亲子鉴定机构##临海做亲子鉴定##临海哪儿做亲子鉴定吗##临海正规的亲子鉴定##临海按摩亲子鉴定中心##临海哪里可以查亲子鉴定##临海私立亲子鉴定机构##临海哪些机构亲子鉴定##临海dna亲子鉴定隔代能做吗##临海亲子鉴定时间多长##临海哪几家做亲子鉴定##临海亲子鉴定机构##临海毛发亲子鉴定哪家好##临海做亲子鉴定在哪里##临海亲子鉴定机构#
evidence_reviews[3] {"source_id": "5315653284403415", "reading": "不足以判断", "reason": "被宠成胖猫可指真猫或人的亲昵称呼，缺主体和画面，无法唯一选义，更无事件指向。", "supports_sense_keys": []}
SOURCE 5315653284403415 full=True offset=0:10
就这么被宠成胖猫 ​
evidence_reviews[4] {"source_id": "5338125313509286", "reading": "不足以判断", "reason": "@飞檐走壁的胖猫用户名包含词，正文推广周深歌曲，与事件并无文本关联。", "supports_sense_keys": []}
SOURCE 5338125313509286 full=True offset=0:111
心跳不止😍//@飞檐走壁的胖猫:#周深总台七夕晚会舞台好治愈# #周深新歌好巧是你# 世界很大，好巧有人与你同路；岁月很长，多好有人懂你心意。听周深@卡布叻_周深 演唱《好巧是你》，把轻盈流转的旋律写进相知相遇的人生日记！
evidence_reviews[5] {"source_id": "5358057678701600", "reading": "本义", "reason": "吃酒席、撸胖猫、爬山的活动清单，撸的对象按日常宠物理解，支持普通猫义而非人物事件。", "supports_sense_keys": ["m118-fat-cat"]}
SOURCE 5358057678701600 full=True offset=0:16
酒席吃了～胖猫撸了～山爬了～ ​

## m119
CATALOG {"name": "APT", "original_meaning": "高级持续性威胁（网络攻击）", "current_meaning": "抽象圈借用，部分语境用于整活；主业为网安专业名词", "mechanism": "网络安全术语，抽象圈借用缩写", "period": "安全领域很早出现"}
reading_summary "本包明确说这首APT、反复APT唱段、每天听apt和跳APT，音乐/舞蹈对象是需要新增的独立义项。没有一例网络安全攻击上下文，不能从相同缩写断言音乐梗借自高级持续性威胁。两条粉圈短语中apt的所指不明。"
senses [{"key": "m119-security-pending", "meaning": "原表所列高级持续性威胁的网安缩写；本包未给专业语境。", "usage_function": "专业安全讨论，和同形歌名不能自动建立语源关系。"}, {"key": "m119-song", "meaning": "在这些文字中名为APT/apt的歌曲或相关音乐、舞蹈内容。", "usage_function": "听歌、评洗脑程度、指称舞蹈或讨论传播；具体作者、语言、正式拼写与发行日期未核。"}, {"key": "m119-refrain-play", "meaning": "把APT连续重复或与其他句子拼接作为歌曲相关的口号/唱段式玩笑。", "usage_function": "模仿洗脑重复、混搭娱乐话语；不因此判为源自网安术语。"}]
boundary_notes ["原表网安主业论不能代表本包指称，更不能代表全网频率。", "歌名与安全缩写是同形而不同指称，来源关系需独立证明。", "0宣发、亲妈不管和大爆是帖主评价，未做市场数据核验，不用其断定传播史。", "apt配蜡烛或反黑话语缺展开，不擅自补为另一缩写、对象或侮辱含义；同帖鸡你太美也不造关系。"]
proposed_corrections [{"field": "current_meaning", "proposal": "补入歌曲/舞蹈名称和相关唱段复读义；抽象圈借用网安缩写改为待核主张。", "reason": "这首APT和每天听apt直接说明音乐对象，样本没有网安语境或借用方向证据。"}, {"field": "mechanism", "proposal": "将同形的安全缩写与音乐表达分别核源，不合写为单向借用。", "reason": "相同三个字母不能证明共同来源或衍生。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227805542975327", "reading": "网络义", "reason": "明确这首APT太洗脑，接类似歌词内容并反复APT，前置其他口号形成唱段式拼接；不是讨论持续网络攻击。", "supports_sense_keys": ["m119-song", "m119-refrain-play"]}
SOURCE 5227805542975327 full=True offset=0:112
鸡你太美鸡这么美，你为什么不去娶鸡？俺不吃俺不吃，aptapt，去医院看过没？哇这首APT也太洗脑了吧 难道你不像我想要你一样想要我吗宝贝你不需要我吗今晚留下来我们一起疯狂你只需要和我一起在APTAPTAPTAPTAPT ​
evidence_reviews[1] {"source_id": "5250063607799420", "reading": "不足以判断", "reason": "一串未展开的zgk/gc后说真可怜apt并配蜡烛，可能另有所指，不能套为网安或歌名。", "supports_sense_keys": []}
SOURCE 5250063607799420 full=True offset=0:29
跨年夜一群zgk只能抱着gc过年了，真可怜apt🕯️🙏 ​
evidence_reviews[2] {"source_id": "5282666229268532", "reading": "引用讨论", "reason": "秦霄贤跳APT话题以跳限定为舞蹈/表演对象，可支持音乐相关名称，不证明真的跳过或具体舞步。", "supports_sense_keys": ["m119-song"]}
SOURCE 5282666229268532 full=True offset=0:103
秦霄贤超话 qxx#秦霄贤跳APT# qxx#秦霄贤新歌想回到那一天# “𝒯𝒽𝑒 𝓇𝑜𝓈𝑒 𝓂𝑒𝑒𝓉𝓈 𝓉𝒽𝑒 𝓈𝓊𝓃𝓈𝑒𝓉 𝒶𝓉𝑜𝓅 𝑜𝒻 𝓉𝒽𝑒 𝓂𝑜𝓊𝓃𝓉𝒶𝒾𝓃.玫瑰在山顶与夕阳相遇.”@秦霄贤 ​
evidence_reviews[3] {"source_id": "5315643860588880", "reading": "本义", "reason": "每天不听一下apt就不得劲直接把apt作可听的音乐名称，普通听歌用法，不是网络攻击术语。", "supports_sense_keys": ["m119-song"]}
SOURCE 5315643860588880 full=True offset=0:18
我每天不听一下apt就浑身不得劲 ​
evidence_reviews[4] {"source_id": "5338126013697169", "reading": "引用讨论", "reason": "把apt拟人说零宣发出圈、把自己养好，支持讨论娱乐作品传播的名称用法，但具体作品身份和宣发事实未核。", "supports_sense_keys": ["m119-song"]}
SOURCE 5338126013697169 full=True offset=0:97
//@高雅兔子品鉴中:apt在0宣发的情况下大爆了，又在后续亲妈不管不顾地情况下用所有人都没想到的方式出圈了，甚至到了26年还能整出不少新活 这个apt把自己养得很好，我们都要像apt一样爱自己
evidence_reviews[5] {"source_id": "5358049310544384", "reading": "不足以判断", "reason": "反黑、粉群缩写与apt apt的忍不住混写，缺展开或音乐说明，不把字串重复自动判为目标歌曲。", "supports_sense_keys": []}
SOURCE 5358049310544384 full=True offset=0:48
每天拼了命的反黑🍊然后mmp们apt apt的“忍不住”看着ssfo还要对着陈思罕唯粉飒飒飒 ​

## m120
CATALOG {"name": "大胃袋", "original_meaning": "字面：巨大的胃容量", "current_meaning": "抽象梗，指代大食量、疯狂干饭的猎奇吃播形象", "mechanism": "岛市老八相关二创，形容超大食量", "period": "2019"}
reading_summary "大胃袋在饥饿饮食日常里指自己的胃/食欲，也可转指吃得多的猫；另有歌曲创作者式昵称和良子大胃袋的不明指称。未见足够线索将全部用例归为老八猎奇吃播，原表范围过窄且源流未核。"
senses [{"key": "m120-stomach-appetite", "meaning": "字面的大胃或口语夸张的胃口、饥饿感。", "usage_function": "谈吃饭、充饥、食量，不等于经医学测量的器官容量。"}, {"key": "m120-big-eater", "meaning": "以大胃袋转指胃口大、吃得多的人或动物。", "usage_function": "亲昵、夸张地称大食量对象，不限定人类吃播，更不天然猎奇。"}, {"key": "m120-named-content-pending", "meaning": "大胃袋在听大胃袋的歌等句中作为创作者/内容的名称或昵称，具体身份待核。", "usage_function": "命名、推荐或比较对象，不能用食量义或老八身份自动解释。"}, {"key": "m120-streamer-origin-pending", "meaning": "原表称岛市老八相关二创与疯狂干饭的猎奇吃播形象；本包未核。", "usage_function": "若为特定形象需独立指认，不能用模糊字面关联充当出处。"}]
boundary_notes ["胃容量与饭量/饥饿不能直接画等号；没有医学测量或诊断。", "动漫解说变成大胃袋不清楚是情节变身还是吃量夸张，未看视频不补画面。", "食量大的猫不推出与胖猫词项同义，体型胖和胃口大是不同维度，且未有两词直接对照。", "原表老八与2019待核，不能借m109同提老八就造shared_origin。"]
proposed_corrections [{"field": "current_meaning", "proposal": "增加日常饥饿/胃口及大食量对象的泛称，和未核吃播来源、名称用法分开。", "reason": "野菜馒头充饥与小橘猫吃不饱都不是猎奇吃播；还有音乐推荐语境。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227749390156900", "reading": "不足以判断", "reason": "动漫解说标题称吃午饭后变成大胃袋，缺具体情节，可能变身或大食量比喻，不看视频不能落定。", "supports_sense_keys": []}
SOURCE 5227749390156900 full=True offset=0:83
大叔只是简单吃了一顿午饭！谁曾想出来就变成了大胃袋？#动漫##动漫解说##动漫推荐##二次元##日漫#一分钟视频创作季##我的幽默灵感片场# L我猫小诺的微博视频 ​
evidence_reviews[1] {"source_id": "5250049325146646", "reading": "不足以判断", "reason": "只在@天使大胃袋账号含词，正文评品味未谈食量或特定吃播，不算独立用义。", "supports_sense_keys": []}
SOURCE 5250049325146646 full=True offset=0:227
我真不接。//@我哼是椰管严:我笑吐了//@陈书竞-:盘点我身边的hrf//@此女确诊恋猪癖:磕上这些死而无憾了//@实力主娼:姐妹有品//@阿布椰汁:震撼//@TF_IDC穆祉丞:全非难嗑//@文克托亲妹://@當妳握住我的手:土中土中土//@薄巧华夫饼:怎么没有6.0//@撑猪儿伞7:土爆了姐妹！//@驴宝钕:我身边的土逼就这样//@_冬冬东凍冻:咋没粉烤蹄子//@天使大胃袋:仇人看见这品味这智商都释怀了//@挪挪小佛统治地球:这啥雷霆属我笑炸了
evidence_reviews[2] {"source_id": "5293450167585202", "reading": "本义", "reason": "自己的野菜馒头救了饥饿的大胃袋，是日常充饥时夸张指胃/胃口，不是主播专名。", "supports_sense_keys": ["m120-stomach-appetite"]}
SOURCE 5293450167585202 full=True offset=0:120
4.30 放假喽！#蕊蕊就这样挥挥手走了 不带走一片云彩 ##又是舟舟推荐拌鸡腿🍗##椰子水🥥 大屯特屯##嘻嘻嘻 偷穿蕊蕊裙子##最后一天在这换药喽！##六六的野菜馒头 救了我饥饿的大胃袋##开走##司机师傅努力挑选不那么堵的道路中# ​
evidence_reviews[3] {"source_id": "5315657936932724", "reading": "不足以判断", "reason": "呼吁听大胃袋的歌，明确是音乐对象相关名称/昵称，但没有具体歌手或作品展开，身份和食量无从确认。", "supports_sense_keys": ["m120-named-content-pending"]}
SOURCE 5315657936932724 full=True offset=0:64
所有人。。。都去听大胃袋的歌呃呃呃。。。快去。。。不然我会悲恸得死掉的呃呃呃呃呃呃啊啊啊啊啊啊啊啊————————！！！！！ ​
evidence_reviews[4] {"source_id": "5348632866065721", "reading": "网络义", "reason": "给小橘猫少量猫粮后说它是个大胃袋、还翻垃圾应没吃饱，以身体部位称食量大动物，支持泛称扩展，不指猎奇主播。", "supports_sense_keys": ["m120-big-eater"]}
SOURCE 5348632866065721 full=True offset=0:143
Ps.今天下班之后，听到了喵喵的声音。然后我试探性的回了一声，居然又看到小橘了。然后我突然发现我的包里面没有一次性碗，就在路上找了一个塑料袋给它垫了一下，放了一点猫粮。不过因为带的猫粮也没有很多，然后它又是个大胃袋。买完零食之后，在路边远远看了它一下。发现它准备翻垃圾了，应该是没吃饱。
evidence_reviews[5] {"source_id": "5358048061162250", "reading": "不足以判断", "reason": "跟良子大胃袋一样每天饿，明确自述饥饿，但良子大胃袋可能昵称或组合称呼，不能确认其身份或原梗。", "supports_sense_keys": []}
SOURCE 5358048061162250 full=True offset=0:18
我为啥跟良子大胃袋一样每天饿死了 ​

