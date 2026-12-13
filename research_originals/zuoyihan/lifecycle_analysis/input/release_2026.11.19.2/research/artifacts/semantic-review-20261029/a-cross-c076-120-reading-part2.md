# Cross C batch 2
Review: recovery-c091-105.json; SHA256: 97fd0dc4bf77cd029f44bd6382b96d1fd984870dfeac25e1c11b0820e0ef6471
Packet: packet-m091-m105.json

Review metadata: {"scope": "m091-m105 only; fifteen definitions and all ninety displayed primary candidates actually read", "review_date_shanghai": "2026-10-29", "source_packet": "artifacts/semantic-review-20261029/packet-m091-m105.json", "source_packet_sha256": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3", "review_protocol": "artifacts/semantic-review-20261029/REVIEW_PROTOCOL.md", "review_protocol_sha256": "acadfa36f5c095d3a0eacee63c1e716b7802b038a33fc189f1cc001dc95e9be0", "part_files": ["artifacts/semantic-review-20261029/recovery-c091-105-part1.json", "artifacts/semantic-review-20261029/recovery-c091-105-part2.json", "artifacts/semantic-review-20261029/recovery-c091-105-part3.json"], "input_sha256": {"artifacts/semantic-review-20261029/packet-m091-m105.json": "284ef0e91402b7e2599a38a901dc914435e7ccae6590172b8ed5479fc1e24ae3", "artifacts/semantic-review-20261029/REVIEW_PROTOCOL.md": "acadfa36f5c095d3a0eacee63c1e716b7802b038a33fc189f1cc001dc95e9be0", "artifacts/semantic-review-20261029/recovery-c091-105-part1.json": "9d68dc2466de4c0cad2e740bd440d43d84b630c25342505375a4c5f5e6ade911", "artifacts/semantic-review-20261029/recovery-c091-105-part2.json": "c36b6d1b66ffb2bdacd6814ad66a3ced9393f5b479d7ed53d5acde0589e9a932", "artifacts/semantic-review-20261029/recovery-c091-105-part3.json": "3537e1568f28ef89a4d38fdad06ac27d4285791b10594e656029a3e985bbd7dd", "artifacts/semantic-review-20261029/recovery-c091-105-merge-check.py": "3c2827c082a36b3e13e6bc7aa73e3e2ff01c9687e2135966201b652722b71609"}, "actual_primary_context_instances_read": 90, "actual_supplementary_context_instances_read": 0, "actual_packet_read_ranges": [[1, 140], [141, 279], [280, 418], [419, 557], [558, 696], [697, 835], [836, 976], [977, 1115], [1116, 1254], [1255, 1393], [1394, 1532], [1533, 1671], [1672, 1810], [1811, 1949], [1950, 2089]], "counts": {"primary_context_instances": 90, "primary_unique_source_ids": 90, "primary_full_frozen_body_instances": 76, "primary_excerpt_only_instances": 14, "supplementary_context_instances": 0, "supplementary_unique_source_ids": 0, "all_unique_source_ids": 90, "within_packet_duplicate_source_ids": {}, "relation_candidates": 0, "support_status_counts": {"saved_context_support": 9, "unresolved": 2, "catalog_only": 4}, "reading_counts": {"本义": 26, "引用讨论": 10, "不足以判断": 37, "网络义": 17}}, "corpus_unique_real_posts": 68964, "corpus_window_shanghai": ["2025-10-26", "2026-10-25"], "observation_snapshot": "2026-10-27T16:43:17.983773+08:00", "known_cross_batch_duplicate_sources": [{"source_id": "5227740716074914", "definition_ids": ["m103", "m136", "m147"], "note": "已读教师热梗清单，非穷尽全项目去重清单"}], "limits": ["AI实际逐源语义研读，不冒称人类独立审核、语义准确率测试或历史事实认证。", "每词6条机械日期/源ID分位候选，共90主实例；全部展示文本已读，76完整冻结正文、14截取。冻结正文自身仍可能平台截断，未读14条原文其他部分。", "没有外搜、点击源URL或观看图像/视频/音频；源流、年份、人身指控、健康与新闻事实未核者全部保留待核。", "本包90唯一source_id并非全项目新增90条；m103/5227740716074914与此前m136及m147教师清单同源，跨批次仍须全局去重。此提示非穷尽名单。", "m103两条赞美微博模板大量重合，source_id不同不等于独立作者、独立观点或独立用典来源。", "m096原表提示同名记录，不合并原定义或累计同名频次；本批没有读取另一个同名原条目来建立关系。", "单字给、MJ大小写、用户名与复合词子串均保留原匹配字面；机械词形频次不是网络用义频次。", "九个saved_context_support只指至少一个局部网络扩展/话语功能有文字依据，不代表原表全部义项已验证；m096和m102尤仅支持标签化/感叹的窄功能。", "四个catalog_only表示原表目标网络义本样本未获支持，普通义/简称仍可有清楚证据；m093与m095核心目标歧义保留unresolved。", "未建关系候选；嘉豪/嘉欣连提、梗清单共现、刀盾狗话题或cody/coke相似拼写不能代替两端已核语义关系。", "仅新增recovery-c091-105前缀稿、脚本和验证；没有改旧B、父稿、任何已完成成果、原包或生产代码。"]}

## m091
CATALOG {"name": "与民同乐", "original_meaning": "君王和百姓一同享乐", "current_meaning": "网友用来调侃一起玩、共同享受，多用于整活文案", "mechanism": "出自《孟子》，古文经典成语，后被网络二次引用", "period": "古代，网络二次传播近年"}
reading_summary "与民同乐有古装小说中的君民共同庆典、现代官员参加民众活动的普通用法；也有讽刺昔日摆巨星架子者突然亲民，以及以游戏分数自比仙人、戏称和低位者来往。不能一律归整活。"
senses [{"key": "m091-public-festivity", "meaning": "君主、权贵或官员与民众共同参与娱乐庆典。", "usage_function": "普通成语描述，既可在虚构叙事，也可用于现代公共活动。"}, {"key": "m091-ironic-accessibility", "meaning": "把与别人互动说成高位者下场同乐，用来讽刺姿态落差或戏拟自己的优越地位。", "usage_function": "嘲讽突然亲民的姿态，或游戏段位语境中的自抬式玩笑；不证明实际等级。"}]
boundary_notes ["现代官员参与球赛本身不必是新网络义，帖子赞其有趣也不证明新闻事实。", "堀川大公段落带所谓和崇敬的叙述，可能有文学反讽，但不据此确证作品版本、作者或当代二创。", "本包不核孟子出处、最早年代或近年传播路径；同属亲民/一起玩不等于全义近义边。"]
proposed_corrections [{"field": "current_meaning", "proposal": "区分普通公共同乐与借身份高低作讥讽/自抬的用法，不只写一起玩。", "reason": "世界巨星与仙凡有别两例都以地位姿态反差为笑点。"}, {"field": "mechanism/period", "proposal": "古籍出处与网络再传播年代分层待核。", "reason": "冻结现代用例不能证明孟子文本出处或流行时间。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5226019532837386", "reading": "本义", "reason": "古装小说人物说陛下带未来皇后登城楼与民同乐，描述君民庆典，非把网络发帖场景当整活。", "supports_sense_keys": ["m091-public-festivity"]}
SOURCE 5226019532837386 full=False offset=132:732
，只觉得自己轻飘飘的，像是漂浮在半空中，可鼻尖闻到的腐烂味又让她觉得仿佛身处地狱。　　她缓缓睁眼，就从水牢浑浊的水里，看见了自己。　　身上和脸上结着血痂，双手被铁链吊着，头发散乱，衣衫破碎。　　狼狈至极，丑陋不堪。　　温溪苦笑一声，却听水牢那个小窗外，隐约响起了烟花炸开的声音。　　而狱卒的抱怨也传入她耳中。　　“今日怎么偏偏就到我轮值，好好的千寿节，我本来答应了我婆娘孩子要带她们上街凑凑热闹的。”　　“听说陛下会带着未来的皇后娘娘登城楼与民同乐，据说陛下为了讨皇后娘娘开心，还特意拨了十万两白银给工部，令他们造出‘娘娘万福’字样的烟花……”　　温溪有瞬间的发怔，千寿节，北澜专为皇后寿诞设立的一个节日。　　去年千寿节，萧云生还没有登基，却兴冲冲拉着她去了京郊，给她放了一场美得惊心动魄的烟花。　　烟花灿灿下，萧云生吻上她的唇：“溪儿，今日虽不是你的寿诞，却是你来到我身边的日子，每年今日，我都会为你放一场烟花。”　　不过一年，那个说要给她放烟花的人，就给了旁人一场更盛大的烟花。　　寂静的水牢中，温溪垂着头，盯着水面的自己喃喃出声：“很疼，对不对？”　　水牢窗外的烟花声越来越大，越来越密，她仿佛能听到百姓欢呼‘娘娘千寿’的声音。　　可那声音太过喧闹，闹的她有些恍惚。　　直到萧云生的声音在水牢里荡开：“放她出来。”　　温溪下半身都被冰冷的水冻的毫无知觉，只能被侍卫拖到萧云生面前。　　萧云生低头
evidence_reviews[1] {"source_id": "5259515697301744", "reading": "引用讨论", "reason": "长段文学式叙述称大公有所谓与民同乐的度量，是权贵与平民关系的描写；不从语气反推现代梗来源或原著版本。", "supports_sense_keys": ["m091-public-festivity"]}
SOURCE 5259515697301744 full=False offset=141:741
得出的。外面不少像堀川大公那种人物，不但过去没有，恐怕到了后世，也是独一无二的了。据说在他诞生以前，他母亲曾梦见大威德的神灵，出现在她的床头。可见出世以后，一定不是一位常人。他的一生行事，没一件不出人意外。先看看堀川府的气派，那个宏伟呀、豪华呀，究竟不是咱们这种人想象得出的。外面不少议论，把大公的性格之秦始皇、隋杨帝，那也不过如俗话所说“瞎子摸象”，照他本人的想法，像那样的荣华富贵，才不在他的上呢。他还什么鸡毛蒜皮的事都关，有一种所谓“与民同乐”的度量。因此，遇到二条大宫的百鬼夜行，他也全不害怕。甚至据说，那位画陆奥盐灶风景的鼎鼎有名的融左大臣的幽灵，夜夜在东三条河原院出现，只要大公一声大喝，立刻就消隐了。因为他有那么大的威光，难怪那时京师男女老幼，一提到这位大公，便肃然起敬，好像见到了大神显灵。有一次，大公参加了大内的梅花宴回夜，拉车的牛在路上发性子，撞翻了一位过路的老人。那老人却双手合十，喃喃地说，被大公的牛撞伤，真是多么大的荣幸。所以在大公一生之间，给后代留下的遗闻逸事，是相当多的。例如在宫廷大宴上，一高兴，就赏人白马三十匹；叫宠爱的童子，立在长良桥的桥柱顶；叫一位有华伦术的震旦僧，给他的腿疮开刀，——像这样的追事，真是屈指难数。在许多逸事中，再也没有一件那至今为止，还一直在他府里当宝物传下来的《地狱变》屏风的故事更吓人的了。甚至平时对什么都满不在乎的大公，只有在那一回，毕竟
evidence_reviews[2] {"source_id": "5282621661118922", "reading": "本义", "reason": "市委书记以球员身份参加县超，被称与民同乐，是官员参与公共娱乐的普通引申，不需额外网络典故。", "supports_sense_keys": ["m091-public-festivity"]}
SOURCE 5282621661118922 full=True offset=0:43
#市委书记以球员身份参加县超#哎呀这个好有意思！市委书记以球员身份参加，与民同乐呀 ​
evidence_reviews[3] {"source_id": "5315276258415271", "reading": "不足以判断", "reason": "正文和转发都只重复与民同乐，没有主体/事件，不能区分成语、讽刺或套梗。", "supports_sense_keys": []}
SOURCE 5315276258415271 full=True offset=0:18
与民同乐//@社会知名青年:与民同乐
evidence_reviews[4] {"source_id": "5337576617804905", "reading": "网络义", "reason": "先骂像世界巨星的嘴脸，再质问突然与民同乐，讥讽姿态变化和主动亲近大众；不核对象身份或行为。", "supports_sense_keys": ["m091-ironic-accessibility"]}
SOURCE 5337576617804905 full=True offset=0:42
当初一个个的嘴脸不知道还以为都是世界巨星了，现在舔这个脸突然开始与民同乐了是在？ ​
evidence_reviews[5] {"source_id": "5358043023023567", "reading": "网络义", "reason": "以1400/1500和巅峰分数比仙凡有别，却称不清亲密关系是因喜欢与民同乐，构成戏拟地位的自抬笑话，不是实际君主关系。", "supports_sense_keys": ["m091-ironic-accessibility"]}
SOURCE 5358043023023567 full=True offset=0:116
@泪的痕迹是雨 女孩你切记，1400是1400，1500是1500，二者有天壤之别，不可同日而语矣，此所谓仙凡有别，巅峰1500之后我感觉时间都变快了，所谓天上一天，地上一年，1500之后不清亲密关系，因为我比较善，喜欢与民同乐 ​

## m092
CATALOG {"name": "福瑞", "original_meaning": "Furry，指拟人化兽设、兽迷群体", "current_meaning": "泛指兽圈、兽设形象，常用来指代兽控、毛茸茸拟人动物形象", "mechanism": "英文 furry 音译，兽圈文化传入国内", "period": "2015 年后逐步出圈"}
reading_summary "福瑞在动画动物造型与人形再设计的对比、福瑞控推荐语中有清楚的兽设/偏好标签功能；两个只是用户名，另有缺所指的害怕这种与假装自己。不能把每个命中当真实群体身份。"
senses [{"key": "m092-animal-character", "meaning": "用福瑞指动物外形的角色或兽设造型类别。", "usage_function": "比较动物式角色与人形再设计、谈审美偏好；具体造型要靠未读媒体才能补足。"}, {"key": "m092-interest-label", "meaning": "福瑞控用来称喜爱这类角色/造型的受众。", "usage_function": "爱好标签及内容推荐，不自动涉及性偏好、病理或道德性质。"}]
boundary_notes ["原文把福瑞与拟人形象作对比，这里的拟人可能指改为人形，不能据此断言福瑞不具拟人性。", "畜牲城、扫福瑞是原文写法，不自行还原作品名或纠错。", "未看AI图/动画，不认定画面质量、具体角色种族或真人身份；不从用户名确认参与兽圈。", "英文furry音译分析、2015以后出圈及传播链仍是原表待核信息。"]
proposed_corrections [{"field": "current_meaning", "proposal": "分别说明造型类别和福瑞控受众称谓，不把形象、制作者、爱好者无差别合并。", "reason": "动画对比和推荐受众是不同指称层级。"}, {"field": "mechanism/period", "proposal": "音译和圈层流入年代待核，不仅凭中文用例认证。", "reason": "六例没有英文原始用法或2015历史记录。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227935883860254", "reading": "不足以判断", "reason": "只说小时候怕这种福瑞，指示对象缺失，不能补看成兽装、角色或具体群体。", "supports_sense_keys": []}
SOURCE 5227935883860254 full=True offset=0:14
我小时候特别怕这种福瑞。 ​
evidence_reviews[1] {"source_id": "5250066050718162", "reading": "不足以判断", "reason": "目标仅在@福瑞礼用户名；可爱两只猪的评论也不能反过来证明用户名所指。", "supports_sense_keys": []}
SOURCE 5250066050718162 full=True offset=0:305
好可爱吧两只猪🤏🏻//@宰猪妹://@守护宝宝咪:萌鼠了//@一杯橙汁yi:哎呀萌//@Smalltalk-:哎哟//@没心意-://@橹馒半块鱼干://@枫糖牛角包TT://@蛮困妹://@y2kkkkk://@lalunadeValencia://@椰灿啵啵://@吻栾声://@爱总偏差://@你薯别带我:萌//@糯叽兔饼://@恩仔困困橹:萌萌萌//@Maiyu_麦余:嗯嗯就这样//@兔偶控:萌//@嗯你说的都dei://@福瑞礼://@宿命恋人lm://@你不要装懵懂:好萌//@吻枳泪郁:萌哟//@衔枝兔:萌🥹//@减七家的小熊章鱼烧://@祉想馒豚:萌萌呀//@吻枳泪郁:萌哟//@衔枝兔:萌🥹
evidence_reviews[2] {"source_id": "5282680326593432", "reading": "网络义", "reason": "比较原作福瑞、拟人形象、小动物的偏好，明确讨论角色造型类别；不擅自还原片名。", "supports_sense_keys": ["m092-animal-character"]}
SOURCE 5282680326593432 full=True offset=0:45
不知道为什么畜牲城原作是福瑞我好像更喜欢拟人，然后有拟人形象的扫福瑞动画我更喜欢小动物 ​
evidence_reviews[3] {"source_id": "5315650916450509", "reading": "网络义", "reason": "福瑞控必看并说AI作品萌，以偏好标签招呼受众；没有读图，不声称画面实际内容。", "supports_sense_keys": ["m092-interest-label"]}
SOURCE 5315650916450509 full=True offset=0:14
福瑞控必看这个ai的好萌 ​
evidence_reviews[4] {"source_id": "5338119811106652", "reading": "不足以判断", "reason": "目标只在@单纯福瑞控用户名；门票和bud相关评论不提供兽设用义。", "supports_sense_keys": []}
SOURCE 5338119811106652 full=True offset=0:194
我也想要门票//@棒比棒比球:我也想//@别对我评比:我也想//@单纯福瑞控:可是免门票的诱惑力太大了//@卓咪偏要喵喵叫:啊啊啊我笑的不行//@兔塑的喵:啊啊啊啊啊啊啊//@人生真是喵喵又吱吱呀:bud叔叔我也想要//@必须加奶芙:啊啊啊啊啊//@用户钊攻主:bud有点惨//@我一个e就进了包点:笑的要翔了//@雪眠泡芙:我心疼bud叔叔但我也想免门票。//@弥海茗:我心疼bud叔叔
evidence_reviews[5] {"source_id": "5358056361952253", "reading": "不足以判断", "reason": "假装自己是福瑞呈角色自拟形式，但没给扮成什么/如何扮的上下文，不强定真实身份或具体造型。", "supports_sense_keys": []}
SOURCE 5358056361952253 full=True offset=0:9
假装自己是福瑞 ​

## m093
CATALOG {"name": "老八", "original_meaning": "主播网名，本名相关外号", "current_meaning": "抽象圈符号，代指猎奇整活、老八秘制小汉堡，部分语境含低俗含义", "mechanism": "快手主播岛市老八，发布猎奇整活视频，二创大量传播", "period": "2019"}
reading_summary "老八在熊猫超话中是昵称，其他数例是用户名、未定对象的称呼或品牌照片讨论；韩老八与排泄物话语同链可能有低俗影射，但不足证实岛市老八同指或猎奇典故。目标主播/梗义仍未解决。"
senses [{"key": "m093-other-nickname", "meaning": "老八作为动物或人的普通昵称/简称，不必指某个主播。", "usage_function": "称呼、赞许、点歌或讨论照片；不同场景不能自动合成同一人物。"}, {"key": "m093-streamer-pending", "meaning": "原表指岛市老八及相关猎奇整活用典，当前六例未明确锚定这一对象或原视频。", "usage_function": "待核专名及可能的低俗影射，不据单一外号反推真实行为。"}]
boundary_notes ["大熊猫乔梁超话中的昵称不等于主播身份，更不因外号给动物或粉丝附加低俗属性。", "韩老八旁的屎字支持转发链有低俗戏谑气氛，不能单独证明它在引用哪位主播或哪段视频。", "不核🌸背后关系、人气、代言事实或被叫老八的艺人身份。", "主播真名、快手首发、2019、秘制小汉堡的链条都未由本包核实；不与其他粗俗词因共同机制连边。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "加入多对象昵称歧义，把岛市老八限定为需上下文确认的专名义，不能全量命中即归猎奇梗。", "reason": "熊猫超话与未定艺人照片提供清楚的异指可能。"}, {"field": "mechanism/period", "proposal": "人物及传播年保留待核，不将低俗字共现当来源证明。", "reason": "无原始主播记录或明确出处。"}]
support_status "unresolved"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227942426969009", "reading": "本义", "reason": "大熊猫乔梁超话称聪明老八，是该动物语境的昵称赞许，不指主播整活。", "supports_sense_keys": ["m093-other-nickname"]}
SOURCE 5227942426969009 full=True offset=0:13
大熊猫乔梁超话聪明老八～
evidence_reviews[1] {"source_id": "5261285965170566", "reading": "不足以判断", "reason": "只命中@老八厂长用户名，笑声转发不说明谁或什么典故。", "supports_sense_keys": []}
SOURCE 5261285965170566 full=True offset=0:221
//@绿茶发言大赏:看看👀//@文媛安泽润铎:爆笑如雷//@-秦闲-:草//@凱汀ZERO:啊啊啊啊//@-和正男-://@这是一个很高冷的ID:啊啊啊啊啊啊啊//@老八厂长:啊哈哈哈哈哈哈//@M大王叫我来巡山:我服了。。。开年就看到了年度最好笑记录//@橄榄不菜:笑喷了哈哈哈哈哈哈哈//@你的阿磊:哈哈哈哈艹笑死我了//@一两二米:哈哈哈哈哈哈哈//@汐月LunaT1k:我应该留到除夕看的//@北境魚卷:哈哈哈哈哈//@所木:哈哈哈哈
evidence_reviews[2] {"source_id": "5293546854158864", "reading": "不足以判断", "reason": "老八如同操心妈妈只给比喻，没有身份或原片线索，不能判是哪位昵称对象。", "supports_sense_keys": []}
SOURCE 5293546854158864 full=True offset=0:13
老八如同一个操心的妈妈 ​
evidence_reviews[3] {"source_id": "5315653768842780", "reading": "不足以判断", "reason": "点歌送给老八没有身份说明；歌名中的性别评价也不证明收听者性别或具体人格。", "supports_sense_keys": []}
SOURCE 5315653768842780 full=True offset=0:12
点一首算什么男人送给老八
evidence_reviews[4] {"source_id": "5348979456082173", "reading": "不足以判断", "reason": "说珠宝账号banner有老八照片，但未给其名字或画面；不能从代言争论认作岛市老八。", "supports_sense_keys": []}
SOURCE 5348979456082173 full=True offset=0:75
不知道是🌸背后的人不够硬还是她实际人气有水分，还以为她起码可以拿到日区代言，没想到仅仅是品牌挚友，点进珠宝的wb，顶部banner还是老八的照片😂 ​
evidence_reviews[5] {"source_id": "5358057599271874", "reading": "不足以判断", "reason": "韩老八与不屎/屎旼哥及笑声同链，有可能是低俗影射，但未明确原梗/具体人物，保留未决而不把排泄物字共现当同指证据。", "supports_sense_keys": []}
SOURCE 5358057599271874 full=True offset=0:100
韩老八//@见到你不心慌是长大吗:我要不行了//@性感大鼻毛MM:旼哥不屎不屎//@过期猫卷://@在这哭就交往吧:笑死我了//@北旼有鹏:我快笑死了//@hfkiren:我肚子//@一等耗子:屎旼哥

## m094
CATALOG {"name": "烧心", "original_meaning": "胃酸反流带来胸口灼热感", "current_meaning": "抽象玩梗，形容难受、破防，也用来夸张描述不适感", "mechanism": "医学名词，短视频抽象二创引用", "period": "很早就存在，抽象圈近年玩梗"}
reading_summary "烧心多数可读例是饮食相关身体不适，另有用户名和跨心火烧重复单元的机械命中。自己放的吃着不烧心在荒诞排泄物话语中戏用身体表达，但没有清楚的情绪破防例。"
senses [{"key": "m094-bodily-discomfort", "meaning": "饮食后所述烧灼、胃部不适等身体感觉；医学词义不等于具体帖主已有某项诊断。", "usage_function": "症状自述、生活体验或产品宣传。"}, {"key": "m094-absurd-reuse", "meaning": "将吃着不烧心的身体表述放入荒诞、低俗食用话语中制造反常笑点。", "usage_function": "身体词的戏拟复用，不等同于情绪破防，也不证明真实食用行为。"}, {"key": "m094-emotional-pending", "meaning": "原表所称心理难受/破防引申，六例未有明确支持。", "usage_function": "需要情绪事件上下文；不可把恶心、烧灼一律隐喻化。"}]
boundary_notes ["生活帖/零食推广里的健康功效、作息和控糖主张未作医学核验；症状描述不用于给用户诊断。", "心火烧心火烧按心火烧重复分节，烧心是跨单元邻接，不一定是独立词。", "未证明身份与群体标签分类适用，亦未证明近年抽象二创来源。", "不因同含排泄物话语就与老八或其他粗俗词建立共同来源/近义边。"]
proposed_corrections [{"field": "category/current_meaning", "proposal": "优先区分身体感受、荒诞复用和待核情绪引申；不把医学词默认身份标签或破防。", "reason": "三例饮食不适明确，而唯一荒诞例不表达心理受挫。"}, {"field": "mechanism/period", "proposal": "抽象二创路径与时间待核。", "reason": "有戏用不等于已找到视频源流。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227126720563122", "reading": "本义", "reason": "七分饱后睡觉不烧心、不腹胀，指身体不适的减轻主张；不验证饮食建议疗效。", "supports_sense_keys": ["m094-bodily-discomfort"]}
SOURCE 5227126720563122 full=False offset=944:1544
淡却能提供一上午的能量；午餐保证“一荤一素一汤”，荤菜以鱼肉、鸡胸肉、瘦肉为主，蔬菜优先选当季的白菜、萝卜、菠菜，烹饪方式以蒸、煮、炒、炖为主，少放油盐酱醋，保留食材本身的味道；晚餐尽量简单，一碗小米粥配一份凉拌黄瓜或清蒸南瓜，晚上七点前吃完，避免给肠胃增加负担。 最关键的是“七分饱”原则——我给自己定了个规矩：吃到感觉“不饿了，但还能再吃两口”的时候，就立刻放下碗筷。以前总觉得“吃饱了才满足”，现在慢慢发现，七分饱的状态下，晚上睡觉不烧心、不腹胀，第二天醒来也格外清爽。另外，我戒掉了奶茶、碳酸饮料和零食，每天喝够1500ml温水，偶尔泡点枸杞、菊花，代替高糖饮品，慢慢养成了清淡却有滋味的饮食习惯。 作息：跟着太阳走，不熬夜不贪睡 节目里的老人们几乎都是“日出而作，日落而息”，没有熬夜的习惯，也不会睡到日上三竿。我以前是典型的“夜猫子”，凌晨一两点才睡觉，早上九点才起床，总觉得“睡够8小时就行”，却常常感到疲惫、情绪烦躁。现在我调整了作息：晚上11点前必须放下手机，躺在床上听听轻音乐或有声书，帮助自己放松入睡；早上7点自然醒来，不用闹钟催，醒来后先喝一杯温水，拉伸5分钟，再准备早餐。 刚开始调整时确实难受，晚上躺在床上翻来覆去睡不着，但我没有强迫自己，而是慢慢减少玩手机的时间，从凌晨一点睡，到12点半，再到11点，用了一个月的时间逐渐适应。现在的我，再也不会被失眠困扰，白天精力充沛
evidence_reviews[1] {"source_id": "5250020657081976", "reading": "本义", "reason": "辣得通透却不烧心与不舒服相连，是零食食用体验宣传，不是心理破防。", "supports_sense_keys": ["m094-bodily-discomfort"]}
SOURCE 5250020657081976 full=True offset=0:512
#超级食材魔芋爽##原来魔芋爽是这么来的# @卫龙美味 《一根魔芋丝里的品质故事》 第一次吃卫龙魔芋爽，是在大学宿舍的深夜。室友递来一包酸辣味的，说“追剧神器，不胖”。拆开包装，浓郁的香气先勾住了胃，夹起一根送进嘴，脆嫩得像在嚼鲜笋，却比笋多了几分滑溜，酸辣汁裹着每一丝纹理，辣得通透却不烧心。那晚边看剧边吃，不知不觉空了两包，连平时怕辣的我都没觉得不舒服，只觉得清爽过瘾。 后来看了新华网和卫龙的报道，才懂这“土疙瘩”的蜕变藏着多少用心。镜头里，云南的魔芋田在云雾中若隐若现，农户戴着草帽小心采挖，块茎上还沾着湿润的红土；车间里，从清洗到成型全程透明，检测员拿着仪器仔细核对每一项指标。报道说，光原料筛选就淘汰了三成不合格品，调味用的香料都能追溯到产地，原来那口“放心”，是从土地到车间的层层守护。 现在我的零食柜里总少不了它，藤椒味带着清麻的鲜，香辣味裹着醇厚的暖。换着口味吃，却总吃不够。喜欢它，不只是因为味道常新，更因为每次撕开包装，都能想起那些田间的认真、车间的严谨。卫龙让魔芋从山间“土疙瘩”变成健康顶流，靠的不是花哨噱头，而是把“安心”揉进了每一根丝里。这样的品牌，值得把味蕾的信任稳稳交托。L新华网的微博视频
evidence_reviews[2] {"source_id": "5282653860793216", "reading": "不足以判断", "reason": "目标仅在@烧心猛龙用户名，转发评论未使用烧心作症状或情绪判断。", "supports_sense_keys": []}
SOURCE 5282653860793216 full=True offset=0:162
//@烧心猛龙:可是我觉得很神圣啊//@别问长不长我就是方长:说实话买东西送的周边我就这么玩的//@蓝胖子爱侦探:哦呦哦呦//@-不睡坏觉:我真不行了定格背面是能看见名字的 查看图片 //@滨河公园李大爷·:呐呐//@polyphenol_:诶多……//@毛茸茸天使猪:大丁哥啥意思！//@嗯嘟嗯嘟嗯:刘耀文：阿？ 查看图片
evidence_reviews[3] {"source_id": "5315636839327342", "reading": "引用讨论", "reason": "心火烧/心火烧的重复语流和心扉关不住呈歌词式文字；命中跨分节，不足证明独立烧心义或歌曲出处。", "supports_sense_keys": []}
SOURCE 5315636839327342 full=True offset=0:20
☁心火烧心火烧❤️‍🔥心扉呀关不住了 ​
evidence_reviews[4] {"source_id": "5348997230236182", "reading": "网络义", "reason": "前谈屁自己放，后说自己放的吃着不烧心，是反常低俗食用话语对身体表述的戏用；不当真实饮食或明确情绪破防。", "supports_sense_keys": ["m094-absurd-reuse"]}
SOURCE 5348997230236182 full=True offset=0:37
屁要自己放的，放心。规矩不能坏，要稳，累是累了点但是自己放的吃着不烧心 ​
evidence_reviews[5] {"source_id": "5358057817375929", "reading": "本义", "reason": "喝五分糖奶茶后烧心、胃恶心想吐，身体不适上下文完整，不据此诊断胃酸反流或病因。", "supports_sense_keys": ["m094-bodily-discomfort"]}
SOURCE 5358057817375929 full=True offset=0:101
一直对年龄没有实感，在网上一直刷到同龄人已经到了不能吃甜的地步了，最近自己也在有意识的控糖，奈何今天下午一直想喝奶茶，按耐不住还是点了一杯五分糖，呵呵，喝了真是烧心，甜的发腻，到现在胃里还恶心想吐。 ​

## m095
CATALOG {"name": "野生狗奶", "original_meaning": "民间对某些野生植物汁液俗称", "current_meaning": "抽象烂梗，多在猎奇二创出现", "mechanism": "民间俗称，抽象短视频猎奇梗", "period": "2022 前后"}
reading_summary "野生狗奶出现在作品目录、询问是什么梗、赏味期比喻和三条用户名中。确见被当梗名讨论，但植物汁液本义、猎奇内容、赏味期长短与准确典故均不明，不能靠名称编造实物。"
senses [{"key": "m095-plant-pending", "meaning": "原表所称某些植物汁液俗名待核，未有植物名称、采集或汁液说明。", "usage_function": "潜在普通名物义，当前不能当可靠植物识别或食用资料。"}, {"key": "m095-reference-pending", "meaning": "作为作品题名或被询问的梗名称出现，所指内容未知。", "usage_function": "目录索引、求解释，不提供完整网络义。"}, {"key": "m095-comparison-pending", "meaning": "在出道形象对比中被拿来类比赏味期，比较方向和用典含义尚不明确。", "usage_function": "评价式比喻可见，但不能擅定为短暂、变质或持久。"}]
boundary_notes ["赏味期真是堪比一句未说明长短，不能用常识脑补所谓保质期或梗源。", "小鱼出道语境可能是人物昵称，未确定人名；不把对外貌/吸引力的评价当对象实际价值。", "三条用户名不能替代正文语义证据；目录中的其他标题/角色不构成关系边。", "没有实际植物汁液或动物乳汁证据，不提供采集/饮用建议；2022和抽象短视频源流待核。"]
proposed_corrections [{"field": "original_meaning/mechanism", "proposal": "植物汁液俗称与猎奇视频来源均标未核，不写成已确定本义。", "reason": "六例无植物、汁液来源或原视频内容。"}, {"field": "current_meaning", "proposal": "暂记录梗名讨论及未解的赏味期比喻，烂梗只是价值判断，不能充当释义。", "reason": "能确认用法形式，但不能解释准确所指，维持unresolved。"}]
support_status "unresolved"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5244847406975293", "reading": "引用讨论", "reason": "一串微博正文链接标题中有《野生狗奶》，仅证题名出现，未读所链作品，不由目录判猎奇或植物义。", "supports_sense_keys": ["m095-reference-pending"]}
SOURCE 5244847406975293 full=False offset=35:297
博正文《有人推我》 微博正文《爸爸是这样工作的》 微博正文《一只不会立耳的小狗》 微博正文《养娃主理人》 微博正文 《米饭煮煮煮》 微博正文 《Bingo水晶球》 微博正文《你们喜欢这几天的我吗？》 微博正文 《陪我玩会》 微博正文《共感娃娃》 1 微博正文 2 微博正文 《痛也不走》 微博正文 《雷霆大笨蛋》 微博正文 《兔和人的初遇》 微博正文 《魔法怎么失灵了》 微博正文 《安哥拉兔》微博正文 粉毛talk dirty微博正文 《野生狗奶》微博正文 课代饼meme图微博正文 《一路向海的我狗》*小马快走啦微博正文
evidence_reviews[1] {"source_id": "5338086110397238", "reading": "引用讨论", "reason": "发帖人问是什么梗、是野生狗奶吗，本身是疑问而非确认；没有看视频，无法作肯定归类。", "supports_sense_keys": ["m095-reference-pending"]}
SOURCE 5338086110397238 full=True offset=0:51
en王翊恩超话 谁知道这是什么梗，是野生狗奶吗？@en王翊恩 L我爱你就到最后en次方的微博视频 ​
evidence_reviews[2] {"source_id": "5348895199858967", "reading": "不足以判断", "reason": "只在@谁偷了我的野生狗奶用户名中，正文我现在/我每天无所指内容。", "supports_sense_keys": []}
SOURCE 5348895199858967 full=True offset=0:31
我现在//@幸村精市厨:我每天//@谁偷了我的野生狗奶:我现在
evidence_reviews[3] {"source_id": "5348974711800700", "reading": "不足以判断", "reason": "出道前后对比中将赏味期比作野生狗奶，但未说明比较方向、实物或原梗，能见修辞而不能完整消歧。", "supports_sense_keys": ["m095-comparison-pending"]}
SOURCE 5348974711800700 full=True offset=0:35
又刷到小鱼出道到现在的对比…不经感慨此鱼的赏味期真是堪比野生狗奶… ​
evidence_reviews[4] {"source_id": "5358034580933393", "reading": "不足以判断", "reason": "目标只在@对你的爱堪比野生狗奶用户名，其他人赞演技不能补出用户名的典故。", "supports_sense_keys": []}
SOURCE 5358034580933393 full=True offset=0:117
//@对你的爱堪比野生狗奶://@咸蛋黄蛋黄黄:好会啊//@重度碳水脑:看得好爽//@谁家小猫丢了:太会演了//@超稀有帶呢搜-:太会演了啊//@龙舌兰口牙:眼技这一块//@HoneyButter_Chips:眼神怎么这么会啊啊啊啊啊
evidence_reviews[5] {"source_id": "5358055774486815", "reading": "不足以判断", "reason": "648转发链只命中@谁偷了我的野生狗奶，数字重复未给具体用义。", "supports_sense_keys": []}
SOURCE 5358055774486815 full=True offset=0:117
648//@郁媛梨:648//@直到春天來臨_:648//@墨菲_Mefhi:648//@昔年秋雪落海前:648//@永恒白热化天堂:648//@谁偷了我的野生狗奶:648//@单推命://@致四百年后的祢://@前辈爱吃鱼_:648

## m096
CATALOG {"name": "嘉豪", "original_meaning": "普通男生人名", "current_meaning": "指代班级显眼包，自我感觉优越、故作深沉爱装的中学生形象", "mechanism": "黑衣黑口罩中学生短视频爆火，衍生“嘉豪宇宙”", "period": "2024-2025"}
reading_summary "嘉豪出现于未展开的配图指称、泛化句男人至死是嘉豪，以及借尊重真名为铺垫、改称艺声的转折玩笑。可见名字被标签化/套用，但黑衣口罩、中学生、爱装等具体人设均未在文字中展开。"
senses [{"key": "m096-personal-name", "meaning": "嘉豪可作为个人名字或账号名的一部分；不能因同名推定人设。", "usage_function": "普通称名，与梗化标签应分开。"}, {"key": "m096-type-label", "meaning": "把嘉豪从个人名字泛化为某种人物类型的标签或梗称。", "usage_function": "套句概括、替换人名的玩笑；本包能见标签化，不能据此确定全部人设属性。"}]
boundary_notes ["男人至死是嘉豪是发帖者的泛化戏语，不是关于男性群体的事实结论。", "艺声例先提出尊重名字再转说应叫艺声，不能只截前半当严肃反梗宣言，也不能以此确定艺声实际性格。", "原表同名条目需保留来源行并全项目去重，本次不臆测另一ID、不外读另一原定义。", "m096一例连提嘉豪/嘉欣，m097主包却主要是李嘉欣/钟嘉欣等人名；未说明两端人设与对照维度，不据都来了/也该来了建立衍生、同指或性别对照边。", "黑衣黑口罩、中学生、2024–2025、嘉豪宇宙的传播链未由已读文字独立核实。"]
proposed_corrections [{"field": "current_meaning", "proposal": "把可观察的人名标签化与具体爱装中学生形象分开；后者标待核，不给实际同名者附加性格。", "reason": "两例有套句/换名机制，未描述衣着年龄或行为细节。"}, {"field": "mechanism/period", "proposal": "视频形象与年份待核，禁止借配图链接假装已看原视频。", "reason": "三个短句依赖缺失指示对象，无可读原始来源。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227893099332602", "reading": "不足以判断", "reason": "嘉豪都来了嘉欣也该来了吧有期待连提，但仅评论配图，未见角色、行为或性别对照，不能确定两者是否梗人物。", "supports_sense_keys": []}
SOURCE 5227893099332602 full=True offset=0:26
//@鑫有灵曦丶:嘉豪都来了嘉欣也该来了吧 评论配图
evidence_reviews[1] {"source_id": "5261274758776609", "reading": "不足以判断", "reason": "加上嘉豪雨伞依赖图片，没有说明是人、造型、物品名还是典故。", "supports_sense_keys": []}
SOURCE 5261274758776609 full=True offset=0:28
还得加上嘉豪雨伞//@就耀轩轩_34:图片评论 评论配图
evidence_reviews[2] {"source_id": "5293549161811065", "reading": "不足以判断", "reason": "以后蘑菇给嘉豪写红稿我就发这个中两名称和这个均未展开，不能补成特定中学生人设。", "supports_sense_keys": []}
SOURCE 5293549161811065 full=True offset=0:17
以后蘑菇给嘉豪写红稿我就发这个 ​
evidence_reviews[3] {"source_id": "5315657654865514", "reading": "网络义", "reason": "男人至死是嘉豪把专名放进泛指类型判断，可支持人名标签化套句；具体属性仍未知，不认可性别概括。", "supports_sense_keys": ["m096-type-label"]}
SOURCE 5315657654865514 full=True offset=0:11
男人至死是嘉豪…… ​
evidence_reviews[4] {"source_id": "5338126252771202", "reading": "引用讨论", "reason": "明确谈嘉豪这个梗并提出可能有人真叫嘉豪，最后转称艺声形成换名笑点，支持真名/标签之分，不证艺声性格。", "supports_sense_keys": ["m096-personal-name", "m096-type-label"]}
SOURCE 5338126252771202 full=True offset=0:71
艺声有你超话  我觉得嘉豪这个梗一点都不好笑，你们一点都没有考虑到万一真的有人叫嘉豪呢，能不能对别人的名字尊重一点？所以我觉得应该叫艺声 ​
evidence_reviews[5] {"source_id": "5358057338175983", "reading": "不足以判断", "reason": "目标只在@嘉豪猪义账号名内，岛岛没有解释其命名或人设。", "supports_sense_keys": []}
SOURCE 5358057338175983 full=True offset=0:10
@嘉豪猪义 岛岛 ​

## m097
CATALOG {"name": "嘉欣", "original_meaning": "普通女生人名", "current_meaning": "和嘉豪配对，模仿嘉豪风格、爱装深沉的女生显眼包", "mechanism": "嘉豪衍生配套梗，嘉豪宇宙里女性对应角色", "period": "2025"}
reading_summary "六例主要是李嘉欣、钟嘉欣等姓名或期待同名账号合作；嘉欣BB、嘉欣别闹了缺明确对象。没有可读文本展示爱装女生/嘉豪女性对应角色，不以名字字面推人设。"
senses [{"key": "m097-personal-name", "meaning": "嘉欣作为姓名组成部分、称名或账号中的名字。", "usage_function": "谈外貌、采访、作品合作等普通指称，不自动含贬义或类型标签。"}, {"key": "m097-type-pending", "meaning": "原表把嘉欣定义为嘉豪式女性配套角色，当前主包未证实。", "usage_function": "潜在人设梗义，需具体角色行为及配套关系证据。"}]
boundary_notes ["李嘉欣/钟嘉欣的姓名命中不证明本人符合原表贬义标签，亦不核采访原话和豪门财产报道。", "期待同@Linda鍾嘉欣合作是在话语中指向具体合作账号，和无实际内容的用户名转发不同，但不认证账号真实身份。", "别闹了的嘉欣可以是熟人、昵称或梗指，不能仅语气判女生显眼包。", "另一条m096候选虽连提嘉豪/嘉欣，缺完整人设，不能凭原表说法把全部嘉欣命中据为同一角色或认定衍生方向。"]
proposed_corrections [{"field": "current_meaning", "proposal": "将普通姓名单列，配套人设义标本样本未证，不把对真名人物的讨论纳入梗义频率。", "reason": "明确姓名至少覆盖李嘉欣、钟嘉欣两个不同对象。"}, {"field": "mechanism/period", "proposal": "嘉豪衍生方向、女性角色对应、2025传播期均待核。", "reason": "连提名字不等于起源或性别对照的独立证据。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227892342525503", "reading": "本义", "reason": "李嘉欣颜值巅峰时期明确是姓名组成部分与外貌评价，不是类型化嘉欣梗。", "supports_sense_keys": ["m097-personal-name"]}
SOURCE 5227892342525503 full=True offset=0:9
李嘉欣颜值巅峰时期
evidence_reviews[1] {"source_id": "5250031084897279", "reading": "不足以判断", "reason": "想把46、33、嘉欣BB一代聚到跨年节目怀旧，未给人物全名或典故，不能确认类型人设。", "supports_sense_keys": []}
SOURCE 5250031084897279 full=True offset=0:29
明天跨年哪个台能把46 33 嘉欣BB这一代搞一起怀旧 ​
evidence_reviews[2] {"source_id": "5282670903036108", "reading": "本义", "reason": "点名李嘉欣与许晋亨，目标是姓名称呼；财产、信托数额与关系叙述未被本研读核实。", "supports_sense_keys": ["m097-personal-name"]}
SOURCE 5282670903036108 full=True offset=0:266
当年的李嘉欣与许晋亨在跑马场内情不自禁的深情热吻。谁也没想到，这段豪门恋情最终会被一份信托基金牢牢锁住。许世勋太懂自己的儿子，也看透了顶级豪门的消费陷阱，干脆把四百多亿资产全部锁进信托，不直接分家产，只让夫妻俩按月领生活费。在外人看来每月两百万是天文数字，可对习惯挥金如土的他们，更像戴着金手铐过日子。花不完普通人的钱，却也碰不到真正的家族资产，想投资、想挥霍、想掌控财富全都行不通。这哪里是继承，分明是长辈用最稳妥的方式，买断了他们一辈子的安稳。看似衣食无忧，实则失去了财富自由，看似是宠爱，更像是温柔的束缚。 L剧音儿的微博视频
evidence_reviews[3] {"source_id": "5315652827219088", "reading": "本义", "reason": "称钟嘉欣电台采访并转述生活观，名字是被引述者的指称，不是女生显眼包标签；采访真伪待核。", "supports_sense_keys": ["m097-personal-name"]}
SOURCE 5315652827219088 full=True offset=0:211
钟嘉欣有段电台采访说的我觉得挺好的，不要把每件事，每个困难当做自己是受害者，你遭遇这件事的时候，另一边的人也会遇上，只是大家程度不同。你不是唯一受害者，这个世界中无论你穷还是富，无论什么都好。这个人就算在社交软件，表面上多么风光，内里或者自己的真实世界里都在经历困难。只是每个人程度不同，老天安排的这个程度是适合你的。可能这个人能够跨越死亡，但那个人的程度可能只有一点，但对他来说就已经要死了，所以我们每一个人都是一样的。
evidence_reviews[4] {"source_id": "5338108950220047", "reading": "本义", "reason": "期待与@Linda鍾嘉欣合作，账号名称承担合作对象指称，不含原表人设判断；不认证实际身份。", "supports_sense_keys": ["m097-personal-name"]}
SOURCE 5338108950220047 full=True offset=0:16
期待你同@Linda鍾嘉欣 合作
evidence_reviews[5] {"source_id": "5358055917097037", "reading": "不足以判断", "reason": "嘉欣别闹了仅有称呼和劝止，缺身份/行为上下文，不能定梗化角色。", "supports_sense_keys": []}
SOURCE 5358055917097037 full=True offset=0:5
嘉欣别闹了

## m098
CATALOG {"name": "我的刀盾", "original_meaning": "游戏装备名词，刀 + 盾牌", "current_meaning": "抽象魔性台词，玩梗，无实际语义，多用于鬼畜剪辑", "mechanism": "游戏 / 抽象短视频台词二创", "period": "2023"}
reading_summary "我的刀盾被明确描述为在脑中重复/唱DJ版的语句，亦用于称某游戏皮肤。该短语可以起套用、辨认曲段/造型的作用，原表无实际语义过强；游戏武器起源和2023未证。"
senses [{"key": "m098-literal-equipment-pending", "meaning": "我的刀与盾牌这一字面组合，原表称游戏装备来源，本包没有实际装备说明。", "usage_function": "可能的普通器物指称，需具体游戏/装备语境。"}, {"key": "m098-repeated-phrase", "meaning": "作为可唱、反复在脑中出现的短语或混剪/曲段标签被使用。", "usage_function": "报告洗脑式重复、识别句段和娱乐套用，不等于无语用意义。"}, {"key": "m098-skin-label", "meaning": "用短语称呼某游戏皮肤或关联造型，具体对应对象未由图像验证。", "usage_function": "玩家辨认/评价皮肤，不证明皮肤名官方写法或原游戏来源。"}]
boundary_notes ["比比拉布、八格牙路并列不证明同一最早来源；DJ版说明重复唱的形式，未听音频不能核曲名和版本。", "刀盾狗超话与短语相邻仅证明社区关联，未读另一词条和图像，不据此建同指/衍生边。", "夜市美食稿附话题是元数据式命中，不能当画面或短语具体义的证据。", "2023、游戏原台词、鬼畜传播链没有实读来源，保留待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "删除无实际语义的绝对表述，写明可作反复唱念的短语及曲段/皮肤辨认标签。", "reason": "脑中唱DJ版和游戏皮肤两例有明确语用指向。"}, {"field": "original_meaning/mechanism/period", "proposal": "刀与盾字面分析和真实游戏起源分开，来源及年份未核。", "reason": "没有装备说明或原台词记录。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5260577739903102", "reading": "引用讨论", "reason": "把比比拉布、我的刀盾等连写后问大脑重复些什么，明确呈内在重复的短语拼接，不是现实持有武器。", "supports_sense_keys": ["m098-repeated-phrase"]}
SOURCE 5260577739903102 full=True offset=0:25
比比拉布我的刀盾八格牙路我的大脑都在重复些什么 ​
evidence_reviews[1] {"source_id": "5282645483459710", "reading": "引用讨论", "reason": "询问我的刀盾啥意思并说很多人在说，只证明该词被讨论，不能从提问得出语义答案。", "supports_sense_keys": []}
SOURCE 5282645483459710 full=True offset=0:37
感觉好像真的老了，更不上时代了，什么“我的刀盾”啥意思哦，突然一堆人说 ​
evidence_reviews[2] {"source_id": "5304402502226281", "reading": "网络义", "reason": "称蛋仔这个我的刀盾的皮肤好搞笑，短语承担皮肤辨认标签；未看皮肤，不能证明具体外观或官方名。", "supports_sense_keys": ["m098-skin-label"]}
SOURCE 5304402502226281 full=True offset=0:18
蛋仔这个我的刀盾的皮肤做的好搞笑 ​
evidence_reviews[3] {"source_id": "5326206720278805", "reading": "不足以判断", "reason": "美食视频推广只附我的刀盾话题，正文无解释；未看媒体，不能从标签推画面或句段用义。", "supports_sense_keys": []}
SOURCE 5326206720278805 full=True offset=0:63
馋哭了！你最想在夏日夜市吃哪个美食小吃？#微博视频号迎新计划##AI创造营##我的刀盾##解压# L大胖橘猫乐乐的微博视频 ​
evidence_reviews[4] {"source_id": "5348291097134456", "reading": "引用讨论", "reason": "明确说脑子一直唱我的刀盾比比拉布DJ版，直接支持短语被唱念与反复出现的功能，未核真实曲名。", "supports_sense_keys": ["m098-repeated-phrase"]}
SOURCE 5348291097134456 full=True offset=0:23
我脑子里一直在唱那个我的刀盾比比拉布dj版 ​
evidence_reviews[5] {"source_id": "5358031145798753", "reading": "不足以判断", "reason": "刀盾狗超话后仅我的刀盾，可见话题关联却没有指称/动作/音频内容，不能独立确认同指或特定台词原义。", "supports_sense_keys": []}
SOURCE 5358031145798753 full=True offset=0:14
刀盾狗超话  我的刀盾 ​

## m099
CATALOG {"name": "虾头", "original_meaning": "字面：虾的头部；美食名词", "current_meaning": "调侃人离谱、脑残、行为奇葩，语气偏戏谑", "mechanism": "短视频抽象圈流行骂人式玩梗", "period": "2023 年左右出圈"}
reading_summary "虾头六例是食材、猫的食物、仿真虾头美甲及亲昵称呼；没有清楚的辱骂义。仿真设计的有趣不等于词语变成骂人梗，长期思念中的称呼也不是贬义。"
senses [{"key": "m099-shrimp-head", "meaning": "虾的头部及模仿它的造型。", "usage_function": "食材、食用/烹调叙述、装饰外形描述。"}, {"key": "m099-affectionate-address", "meaning": "用虾头亲昵地称呼所思念的对象。", "usage_function": "表达想念/爱意，对象身份和昵称来源未知。"}, {"key": "m099-negative-label-pending", "meaning": "原表所列调侃或贬评行为的网络标签，本包六例未有明确支持。", "usage_function": "需负面评价或明确变写语境，不能从虾头字形自动判为辱骂。"}]
boundary_notes ["宠物喂食和商品宣传只用于辨字面所指，不认证食用安全、无添加、营养/新鲜度数字或猫的地域身份。", "仿真虾头美甲仍在说虾头形状，不因为出现在短视频就视为骂人词。", "离开679天的对象不能确定是人、动物、死亡还是分离，不对关系事实作补全。", "没有下头等对照词的变写实证，不因相似发音添别名/近义边；2023出圈及抽象圈来源待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "加入亲昵称呼，并将本包未证的贬评义另列待核；避免用脑残直接给被叫者作能力定性。", "reason": "全部可判实例均无辱骂作用，爱意例尤其不能套负面释义。"}, {"field": "mechanism/period", "proposal": "短视频骂人式源流与2023说法保留待核。", "reason": "主包无引用原梗或来源记录。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227505595977873", "reading": "本义", "reason": "北极甜虾推广中说想嗦虾头选精挑版，是食材部位，不据此背书营养或品质主张。", "supports_sense_keys": ["m099-shrimp-head"]}
SOURCE 5227505595977873 full=False offset=180:780
味的清甜，嚼着Q弹紧实，还裹着淡淡的奶香！腹籽的含籽率达40%-50%，咬下去籽的绵密混着虾肉的弹嫩，一口一个超满足。✅最放心的是新鲜度：捕捞后立马在船上完成清洗、煮熟、急冻的操作。全程没加任何防腐剂和添加剂，解冻剥壳就能吃，鲜得像刚捞上来一样。关键还超低卡，100g才98大卡（约1个小苹果），富含优质Omega-3。简单摆盘就是一道镇场大菜，日常当个零嘴、拌个沙拉，更是方便解馋，还补优质蛋白。✅为照顾不同吃法党，特意分了两个版本：想嗦虾头、送人有面儿的，选「精挑版」；只爱啃虾肉、追求性价比的，冲「黑头版」。黑头是捕捞时虾胃自然破裂导致的，虾肉洁白鲜甜，新鲜度一点不影响！✅即食优等生，源自北大西洋的鲜甜暴击。这款北极甜虾产自加拿大北大西洋的寒冷深海，那里水温常年保持在0-4℃。低温环境让它生长缓慢，养出了紧实不柴的肉质，咬下去满是弹嫩触感。而且长期低温让北极虾更易积累氨基酸，使它自带清甜，一点不腥，入口满是纯净的海味。它采用的是“船冻工艺”：捕捞后立马在船上完成清洗、分级、煮熟、急冻，全程低温锁住鲜味。✅没有防腐剂，纯天然无添加，解冻后直接吃，妥妥的“懒人福音”。解冻后的虾肉呈淡粉色，晶莹剔透，中等个头刚刚好。入口先是淡淡的冰凉感，随后“清甜”慢慢在舌尖散开。咀嚼时能感受到肉质的软嫩，咽下去还有淡淡的回甘，吃再多也不觉得腻。✅营养小能手，优质蛋白低卡低负担。北极甜虾不仅好吃，更是“
evidence_reviews[1] {"source_id": "5250000850524251", "reading": "本义", "reason": "粉丝虾做法中虾头煎出虾油，是烹调用料，不含人物评价。", "supports_sense_keys": ["m099-shrimp-head"]}
SOURCE 5250000850524251 full=False offset=43:433
式，被偏爱和细心对待就是最好的答案。比起追求结婚的形式，这种真切的幸福感才最珍贵，看着满桌饭菜，眼里都忍不住冒光，这一刻幸福真的有了模样～分享下小渔姐姐的今日菜单和超简单做法，新手也能轻松拿捏：🔘青椒煎茄子☑️茄子切筷子厚的块沥干，热油煎到表皮微黄盛出。用底油炒香姜蒜末、青红辣椒段和豆豉，倒茄子翻炒，加生抽、盐、鸡精和蚝油调味就搞定，软嫩入味超下饭。🔘干捞粉丝虾☑️龙口粉丝用温水泡软，虾去头挑虾线，虾仁开背。粉丝加酱油和食用油腌十分钟，虾头煎出虾油，爆香姜蒜末后放虾仁炒变色，加包菜丝、红椒丝翻炒，再放粉丝，加生抽、蚝油、盐和白糖调味，撒葱花就好，鲜香味超浓。🔘豆芽炒肉☑️五花肉切条煸到表皮微焦，倒出多余油脂，用锅底油炒香姜蒜和小米辣，放豆芽翻炒均匀，加生抽、蚝油、盐调味，最后撒葱段炒香，脆嫩的豆芽配焦香五花肉，香到舔盘！#晒出我的年度兴趣##好好吃饭的一年# @央视新闻
evidence_reviews[2] {"source_id": "5282594967257455", "reading": "本义", "reason": "猫不吃海鲜、对虾头不看一眼的叙述，指喂食对象；北方猫是帖主戏语，不认证地域。", "supports_sense_keys": ["m099-shrimp-head"]}
SOURCE 5282594967257455 full=True offset=0:94
#哏儿在哥本哈根# 这只访客猫咪（已被赐名杨锵锵）指定能和杨骎骎吃到一个锅里，只吃右不吃海鲜啊！肯定是只北方猫，侬哪恁拎不清啊，嘎好喫额虾头侬库都不库！ L骎在丹麦哏儿本哈根的微博视频 ​
evidence_reviews[3] {"source_id": "5304746031189858", "reading": "本义", "reason": "给猫的虾头剪小块后才吃，是食物加工叙述；不从这段给出喂食安全建议。", "supports_sense_keys": ["m099-shrimp-head"]}
SOURCE 5304746031189858 full=True offset=0:81
这次给小猫没有把虾头剪小块，她就没吃 跟着我喵喵叫 我说 不剪小块还不吃啊！然后剪成小块一点的就开始吃起来了，哈哈哈 真是生活久了，她不说话我都知道她在想啥了 ​
evidence_reviews[4] {"source_id": "5337984611909832", "reading": "本义", "reason": "自制仿真虾头美甲讲外形模拟，太有创意是对作品的赞许，不是虾头作骂人标签。", "supports_sense_keys": ["m099-shrimp-head"]}
SOURCE 5337984611909832 full=True offset=0:48
太有创意了//@我爱魅力广州:#女子自制仿真虾头美甲太逼真#【广东一女子自制仿真虾头美甲太逼真】
evidence_reviews[5] {"source_id": "5358052620109733", "reading": "本义", "reason": "以虾头称呼离开的对象并说很想你、永远爱你，是亲昵称呼；不确认对象身份、离开原因或死亡。", "supports_sense_keys": ["m099-affectionate-address"]}
SOURCE 5358052620109733 full=True offset=0:108
虾头 今天是你离开的第六百七十九天了 你已经离开我整整97周了 今天天气挺好的都出太阳了 下午我搞了一下卫生出了一身汗 后面又睡了一觉 每天就是这样躺着 如果能这样躺一辈子也挺好的 我很想你很想你虾头 我永远爱你 ​

## m100
CATALOG {"name": "给", "original_meaning": "动词，交付、给予", "current_meaning": "抽象口头禅，单独打出“给”，配合二创，含义模糊，多用来整活", "mechanism": "gay", "period": "2020 前后"}
reading_summary "给在本包是标记对象、归还/分配和口语致使结构，另两例仅嵌在DYG奥力给超话名。没有独立给口头禅或gay拟音用法；单字12468个字面命中尤其不能当梗频率。"
senses [{"key": "m100-giving", "meaning": "给予、归还或把事物分配到对象。", "usage_function": "普通动词/趋向受事结构，不必是口头禅。"}, {"key": "m100-recipient", "meaning": "在给某人发某信息等结构中标记接受者/对象。", "usage_function": "普通语法成分，游戏专业语境也不改变其普通句法功能。"}, {"key": "m100-resultative", "meaning": "在给我干泪奔了等口语结构中强调导致的结果或受到的影响。", "usage_function": "口语致使/受影响强调，不是独立梗字。"}, {"key": "m100-meme-pending", "meaning": "原表机制只写gay而现义说独立给口头禅，两种主张均未获本包支持。", "usage_function": "需明确语音变写/引用场景，不能从一般给字推性取向或身份。"}]
boundary_notes ["给是常用单字，字面命中混入普通语法和奥力给词内字符；不扩大成某网络义的流行证据。", "gay是性取向词，不天然是辱骂；本包没有相关身份表达，不能从粉丝或游戏语境推任何人的性取向。", "狼人杀的刀、屠民、女巫等是游戏叙述，不应误写真实暴力事件；给8发女巫只为句法样例。", "不给奥力给或其他含给词形自动建立词形变体/共同来源边；原表2020前后未核。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "补充介词性对象标记和口语致使结构，并把独立梗义明确标未证。", "reason": "六例无一次独立给，机械高频不能说明该梗常用。"}, {"field": "mechanism/period", "proposal": "gay这一未展开机制与独立口头禅主张拆开待核，不擅自补出谐音历史和2020来源。", "reason": "原行内部解释不足，当前语料没有相关语音或身份语境。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5225814673064093", "reading": "本义", "reason": "狼人杀复盘给8发女巫/给13发女巫中，给标记发身份信息的对象，不是独立gay变写。", "supports_sense_keys": ["m100-recipient"]}
SOURCE 5225814673064093 full=False offset=416:1016
后艰难得靠屠民赢了。。刚发现决定屠民 就是开始刀5那天，其实刀了11摄梦起来就可以拍刀女巫了。不过小狼也不知道哪个神是大哥，刚好我前一天发言踩了5，可以说换了5/11。也算是大获全胜吧，虽然过程艰难曲折。不过4的状态和发言都真好，我真觉得4是好人，最后怕11连我还换了我和4。第三把又拿到机械狼，其实第二把打得很累想歇一下来着。8在我旁边抿人抿得很凶，说13是狼，我没抿到13，但看到6在抿身份，就在6 8 13中选学了6，学到双刀。警上6给8发女巫，5给13发女巫，8站5，6自爆。第二天1单死，13就这样毒走我的警下小狼队友，虽然很秀但好没人性。。虽然我是第一天银水大概是1带的刀。。但女巫竟然也不报银水。。虽然很秀但好没人性。。第二天推了3守卫（但没有遗言。。我不知道守卫走了），然后队友11接查杀自爆，上帝告诉我可以带刀了，我还以为3是狼走的。。双刀刀了8 5，然后被推了。其实刀5 7（早早跳猎人）就赢了，但没想3是守卫走的，也处于对6的信任——都拉杆8女巫了，8得带点身份。但是双刀终于开出来了，还是比开不出来爽的。很长时间都没怎么拿过机械狼，最近一段时间拿到4次，两次机械平民两次双刀狼，我要学习抿人，当挣轮次的机械女巫（幻想时间）。当大哥确实有点累，魔术师大哥要编信息和心路历程就更累了，双刀要倒钩还怕验，也是累。但体验拉满，没有队友分担，也强行要自己聊。我一直觉得悍跳守卫算清守人轮
evidence_reviews[1] {"source_id": "5250066017169911", "reading": "本义", "reason": "要求把买药膏的钱还给我，给在归还金钱结构中，普通给予/接受者表达；不认证所述唇炎病因。", "supports_sense_keys": ["m100-giving"]}
SOURCE 5250066017169911 full=False offset=658:960
奕然 最像小猪的一个小男孩 太萌了 宝宝猪你是妈妈唯一的哥哥欧巴 其实十月已经确定爱上十二月 4号第一次自己坐飞机✈️去厦门 和朋友玩了5天 不过第一天穿高跟靴子👢把脚走伤了 后面几天脚都好痛😭 以及爱上了人生四格  6号晚上被海风吹得脑袋晕乎乎依旧定了闹钟抢娃娃的女人怎么不过没抢到娃衣 不然呢 你啥奕思啊🐽14号自己一个人也好好过了生日🎂 朋友送的草莓蛋糕好香好好吃🤤16号一觉醒来 唇炎犯了 雅诗兰黛润唇膏 巴嘎 赶紧把窝买药膏的钱还给我18号 顶着唇炎的嘴吃了有史以来吃过最好吃的韩餐 酱蟹也太美味了😋老板速速重新开店31号 感谢大众点评宠爱 享受了一顿晚餐 2026年也多多爱我吧好运来 来财来
evidence_reviews[2] {"source_id": "5282679427696137", "reading": "不足以判断", "reason": "只在DYG奥力给超话名中命中给字，是其他词/专名内部字符，没有独立给的用法。", "supports_sense_keys": []}
SOURCE 5282679427696137 full=True offset=0:51
DYG奥力给超话  第一次去上海场馆，想问一下去过的姐妹，如果我朋友陪我去的话可以在哪里等我啊？ ​
evidence_reviews[3] {"source_id": "5315651264582052", "reading": "本义", "reason": "给自己容身之所、工作全给了自己是提供/分配的普通结构，情绪抱怨不把给变为独立梗。", "supports_sense_keys": ["m100-giving"]}
SOURCE 5315651264582052 full=False offset=122:722
哈哈哈（不是我事多，这都是真的）我更讨厌我帮她工作的时候，她在哪闲着扣手机，催我进度，很过分。体重又慢慢涨回来了（好痛苦😖😖😖）减肥好困难，每年一次的常规体检，今年的结果比之前的都好很多（我好像就是因为这个开始更放肆的吃喝了，所以体重又回来了），我要减肥！！！减肥！！！减肥！！！我咋没有坚持运动的毅力呢“管住嘴迈开腿”我是一个也没做到三十而立，我也没想过我的三十岁是从先有自己的小金库开始，但至少我把欠款还完了，无债一身轻，存钱买车买房，给自己一个容身之所，不用害怕没地方去，流落街头，虽然工资很低，但我还是会努力的，会觉得累，至少也努力了，没有公主命，就不要做公主梦。学习是真的学不进去一点学习的劲儿都没有，看电视的劲儿也没有，有空的时候就是发着呆放空自己，激起我兴趣的事情好像都没有了，我更废物了，日复一日重复着工作，像个机器人，不动脑子，不思考，努力工作，等不到肯定的价值，反而还要被安排更多的工作，三个人的工作量，全给了我自己，可真是应了那句“闲得闲死，忙的忙死”有时候也会挺羡慕人家的，机灵的脑子，能让自己少干活，而我会的除了老实干活，也没别的了，心疼别人忙碌的时候也没想到会换来她们的得寸进尺，仅存的善良也快被磨灭掉了。单位饭不好吃的时候，连出去吃饭的欲望都没了，静下来看看身边同事真正能做朋友的也没几个或者准确说一个也没有，同事真的就只能是同事吗？以前年轻的时候我还会质疑，但时间已经
evidence_reviews[4] {"source_id": "5348980403734750", "reading": "不足以判断", "reason": "抽选手图鉴宣传仅在DYG奥力给超话名命中单字，不能分拆为给的网络口头禅。", "supports_sense_keys": []}
SOURCE 5348980403734750 full=True offset=0:44
线上集图鉴活动上线！是谁还没拥有年总限定选手图鉴！快来抽你心仪的小卡吧DYG奥力给超话
evidence_reviews[5] {"source_id": "5358057790899636", "reading": "本义", "reason": "唱歌给我干泪奔了中给强调造成泪奔结果，属于口语致使/受影响表达，不是独立字梗或性取向标签。", "supports_sense_keys": ["m100-resultative"]}
SOURCE 5358057790899636 full=True offset=0:40
兼米直播哭了的时候我都忍着只滴了几滴眼泪…宽宽直播唱歌给我干泪奔了是咋回事… ​

## m101
CATALOG {"name": "mj", "original_meaning": "迈克尔·杰克逊缩写；也可指其他缩写", "current_meaning": "蜘蛛侠女友名称，发mj会有特效。", "mechanism": "蜘蛛侠女友名称", "period": "2026"}
reading_summary "mj在三条孟佳超话正文中是并列姓名的简写，另有金明俊饭拍署名、木叽MJ账号和未定所指的樱桃裙。没有蜘蛛侠角色、迈克尔杰克逊或发送特效的具体用例。"
senses [{"key": "m101-mengjia-initials", "meaning": "在明确孟佳超话、姓名和账号的上下文中，以mj作姓名简写/标记。", "usage_function": "粉丝话语的简称，与其他人名相同字母不能合并指称。"}, {"key": "m101-other-initials-pending", "meaning": "MJ也出现在账号、署名或未指明品牌/人物的短句里，具体展开需上下文。", "usage_function": "缩写/标识可能多义，不能默认迈克尔杰克逊、蜘蛛侠人物或某品牌。"}, {"key": "m101-spiderman-effect-pending", "meaning": "原表所称蜘蛛侠女友及输入mj触发特效，本包未支持。", "usage_function": "角色名称与平台功能应分别核证，不能跨所有平台泛称有效。"}]
boundary_notes ["原包按大小写不敏感方式取到MJ；保留匹配字面大小写，不静默改成mj。", "金明俊饭拍文本里的MJ在来源署名/账号中，不能只靠同帖主题将每个MJ判为金明俊，更不能判迈克尔杰克逊。", "孟佳名旁mj可作局部简称判读，但引号内容不被认证为本人原话。", "樱桃裙句不够确定品牌、人物或店铺；不给不存在的完整名称。", "2026、蜘蛛侠哪个版本人物、触发特效的平台及功能条件均待核；没有同缩写就连边。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "按上下文拆分姓名缩写与角色/平台特效主张，补录孟佳简称局部用法。", "reason": "本包三个明示孟佳场景与原表目标无关。"}, {"field": "mechanism/period", "proposal": "特效功能与2026来源标未核，不当可复现的软件功能承诺。", "reason": "未给平台、操作条件或可验证记录。"}]
support_status "catalog_only"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227955837999645", "reading": "不足以判断", "reason": "金明俊饭拍文字中匹配MJ__heart署名，亦有ASTRO_MJ账号，字母属于标识，未明确展开每个MJ的所指。", "supports_sense_keys": []}
SOURCE 5227955837999645 full=True offset=0:155
金明俊超话 💐 #纯挚蜜嗓金明俊# [Calliopsis_Myung❀HQ饭拍]250907 APPLEMUSIC签售cr：MJ__heart        vku_b        HappyLee_305资源：🪄禁去logo禁二改禁商用 转载请注明原po@ASTRO_MJ ➷中字汇总：微博正文 ​​​
evidence_reviews[1] {"source_id": "5250064813399634", "reading": "本义", "reason": "孟佳超话、孟佳话题及账号旁单独mj，是该明确姓名上下文的简写，不是蜘蛛侠特效。", "supports_sense_keys": ["m101-mengjia-initials"]}
SOURCE 5250064813399634 full=True offset=0:62
孟佳超话#世界上最好的孟佳#mj #孟佳# “我们准备的好好的，然后去做这件事情的话，会不会更有意义一点。”@M孟佳J ​
evidence_reviews[2] {"source_id": "5282672143241078", "reading": "本义", "reason": "mj邻接孟佳话题，正文谈工作生活，是人物简称/标记；不认证引言出处。", "supports_sense_keys": ["m101-mengjia-initials"]}
SOURCE 5282672143241078 full=True offset=0:58
孟佳超话#世界上最好的孟佳# mj#孟佳# “生活就是工作比之前忙很多了，这是一种幸福跟归属感。” @M孟佳J ​
evidence_reviews[3] {"source_id": "5304784158197773", "reading": "不足以判断", "reason": "只在@木叽MJ账号内，AI生涯规划和抽奖内容不能解释MJ具体所指。", "supports_sense_keys": []}
SOURCE 5304784158197773 full=True offset=0:150
//@木叽MJ:#五四青年节#，以青春之力，赴成长之约。让我们用AI助力更多青年打破成长边界，让每一份年轻梦想都能在时代浪潮中自信生长。解锁成长的无限可能，成为更好的自己。锁@木叽MJ @高顿 分享话题#AI时代的生涯规划#转发本微博，5月31日额外加抽一名宝子，送出「奇妙种植杯」一个。 O抽奖详情
evidence_reviews[4] {"source_id": "5338123657546219", "reading": "本义", "reason": "孟佳超话和孟佳话题明确限定mj指称，励志句不提供蜘蛛侠或平台特效意义。", "supports_sense_keys": ["m101-mengjia-initials"]}
SOURCE 5338123657546219 full=True offset=0:51
孟佳超话#世界上最好的孟佳# mj#孟佳#“痛才能成就更好的你~痛才会珍惜~”@M被孟佳偷亲了J ​
evidence_reviews[5] {"source_id": "5358056101383746", "reading": "不足以判断", "reason": "喜欢mj那条樱桃裙没有展开mj，可能关联人物、品牌等，不能补全具体身份。", "supports_sense_keys": []}
SOURCE 5358056101383746 full=True offset=0:31
mj那条樱桃裙我还挺喜欢的，虽然有点土但我好喜欢樱桃风格呀 ​

## m102
CATALOG {"name": "我超威", "original_meaning": "口语：我超级威风", "current_meaning": "抽象魔性口号，夸张吹嘘自己很强，搞笑装逼用", "mechanism": "短视频魔性口播，鬼畜二创扩散", "period": "2024"}
reading_summary "我超威既可跨我/超威哥构成称呼，也出现于困死了和赛事赞叹之前的感叹位置。后三条短句/表情缺上下文，不能全读成我超级威风的自夸。"
senses [{"key": "m102-nickname-boundary", "meaning": "我超威哥中的我与超威哥可分开，超威哥是被心疼对象的称呼。", "usage_function": "亲近式称名，具体人物未知，不是我很威风的断言。"}, {"key": "m102-exclamatory-use", "meaning": "我超威处在句首感叹/反应位置，配合疲困或赛事评价。", "usage_function": "夸张反应套语；精确拟音来源、强度及有些例子的昵称读法尚需更多语境。"}, {"key": "m102-boasting-pending", "meaning": "原表所称我超级威风、吹嘘自己强大，当前没有明确自我能力陈述。", "usage_function": "待核自夸义，不把所有含我字句自动当自夸。"}]
boundary_notes ["赛事例有牛逼和胜绩标签，评价对象可能是比赛/队伍或昵称人物，不是帖主本人能力已获证明。", "哭脸和省略号不唯一对应伤心、惊讶或反讽；三条短帖不补场景。", "不能仅因超威哥便指定某选手、品牌或真实个人；不从句首形式擅自还原某粗话谐音。", "2024、短视频原口播与鬼畜传播路径未核。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "把我超级威风标待核，新增称呼分词与感叹位置，不只释为自吹很强。", "reason": "困死我了与心疼我超威哥均不表达自我强大。"}, {"field": "mechanism/period", "proposal": "口播原句、人物和2024出处保留未知。", "reason": "本包只有短句，无原视频或明确来源说明。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5235524987524284", "reading": "本义", "reason": "心疼我超威哥一秒钟里我可作亲近式限定、超威哥是称呼，匹配串跨构词边界，不是自夸句。", "supports_sense_keys": ["m102-nickname-boundary"]}
SOURCE 5235524987524284 full=True offset=0:9
心疼我超威哥一秒钟
evidence_reviews[1] {"source_id": "5304529014228162", "reading": "网络义", "reason": "我超威置于困死我了之前承担感叹位置，无威风或能力陈述；仅据可见话语功能作窄判断，不恢复未给的原口播。", "supports_sense_keys": ["m102-exclamatory-use"]}
SOURCE 5304529014228162 full=True offset=0:10
我超威，困死我了 ​
evidence_reviews[2] {"source_id": "5326843492438187", "reading": "网络义", "reason": "与牛逼、PEL季后赛和NV两连鸡标签构成赛事情绪反应，可见赞叹功能；是否兼称昵称未定，不说帖主在吹自己。", "supports_sense_keys": ["m102-exclamatory-use"]}
SOURCE 5326843492438187 full=True offset=0:28
我超威 牛逼#PEL季后赛第二日# #NV季后赛两连鸡#
evidence_reviews[3] {"source_id": "5338113364725233", "reading": "不足以判断", "reason": "我超威加哭脸缺事件，无法确定称名、感叹、悲喜或自夸。", "supports_sense_keys": []}
SOURCE 5338113364725233 full=True offset=0:9
我超威😭😭😭😭 ​
evidence_reviews[4] {"source_id": "5348983276307323", "reading": "不足以判断", "reason": "转发仅我超威和省略号，无所指内容，不以重复字面确认具体口号义。", "supports_sense_keys": []}
SOURCE 5348983276307323 full=True offset=0:12
//@地质饼:我超威……
evidence_reviews[5] {"source_id": "5358056856358377", "reading": "不足以判断", "reason": "独立我超威加句号，没有情境或指称，不能判为我很强的自夸。", "supports_sense_keys": []}
SOURCE 5358056856358377 full=True offset=0:6
我超威。 ​

## m103
CATALOG {"name": "尊嘟假嘟", "original_meaning": "谐音“真的假的”", "current_meaning": "可爱化提问，“真的吗假的吗”，卖萌、调侃式质疑", "mechanism": "博主伯恩山 bot，模仿小动物幼态谐音", "period": "2023"}
reading_summary "尊嘟假嘟在听说发帖恢复实时、巡演是否最后合体和定档追问中作真假询问/惊疑反应。玩趣变写不必每次真在卖萌；教师清单只证明提及，裸短语则缺被询问内容。"
senses [{"key": "m103-truth-query", "meaning": "对消息是否属实发问，近似真的假的的玩趣变写。", "usage_function": "核问、惊疑或调侃式不敢置信，是否真诚及卖萌程度需具体语境。"}]
boundary_notes ["询问一项传闻不是证实传闻，恢复实时或巡演最后一次均未被核验。", "两段赞美微博模板大量重合，不以两个source_id视为独立观点或首创证据；ss的确切展开不擅自确定。", "教师清单与其他词并列不能支撑具体真假询问义，更不能与同清单词建语义边。", "裸短语无宾语并不证明一定是卖萌或反讽；原表伯恩山bot、2023和最初幼态模仿来源待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "保留真假询问核心，将可爱化/卖萌写成可能语体效果而非强制动机。", "reason": "实际涉及平台诉求、巡演和定档，作者意图不全可见。"}, {"field": "mechanism/period", "proposal": "最初博主、年份和动物模仿路径标待核。", "reason": "已读用法不能核实首发归属。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227740716074914", "reading": "引用讨论", "reason": "教师列举网络热梗时提到尊嘟假嘟，未给该词实际回应的消息，不计具体真假询问义支持。", "supports_sense_keys": []}
SOURCE 5227740716074914 full=True offset=0:187
三年级的孩子没完成我布置的作业，却跟我说:“老师，我记忆很拉的。”网络热梗，小朋友都喜欢，这是一种社交认同，也是孩子们模仿天性的驱使。说，可以。但是说多了的话，会让你语言变得空洞无力。紧跟潮流的同时，不要忘了精准的表达和描述，这是中文的情感和力量。下课后，我记下了他的网络热梗:芭比Q了。YYDS。666。绝绝子。包的，包的。尊嘟假嘟。我嘞个都豆。我真的会谢。我一整个爱住。
evidence_reviews[1] {"source_id": "5261252475226889", "reading": "网络义", "reason": "听说发了ss可以回来！？后接尊嘟假嘟，并要求归还实时，语用上质疑传闻真假，不证明发帖真有该效果。", "supports_sense_keys": ["m103-truth-query"]}
SOURCE 5261252475226889 full=False offset=659:1259
 宣传推广：企业和个人可以利用微博进行产品宣传和个人品牌推广，通过发布有吸引力的内容吸引更多目标受众。7. 实时反馈：用户可以通过评论、转发等方式对他人的内容进行实时反馈，形成更加立体的社交交流。8. 娱乐性：微博上有大量有趣、轻松、娱乐的内容，为用户提供消遣和放松的平台。总体而言，微博的好处在于它为用户提供了一个全方位、即时、广泛的社交和信息传递平台，使得用户能够更轻松地获取、分享信息，构建更加紧密的社交网络。听说发了ss可以回来！？尊嘟假嘟[吃瓜瓜]我真的好喜欢微博啊[比心心][比心心]！微博太好了！五星好评！！！！！！！！！！首先，微博作为一个开放的平台，给予了用户广泛的表达和参与的机会。用户可以通过自己的微博传递观点、声援喜爱的明星或者支持社会公益等。微博鼓励用户发挥创造力，表达真实的自我。其次，微博的特点是信息传播速度快，能够迅速了解到最新的新闻和事件。与其他社交媒体平台相比，微博更加实时，用户可以通过关注热门话题或者名人账号，第一时间获取相关内容，并与其他用户进行讨论。最后，微博还为用户提供了极高的互动性。用户可以通过评论、转发、点赞等功能与其他用户进行交流和互动。这种互动不仅提供了更多的参与感和表达空间，也能够让用户感受到社交媒体带来的社区感。所以能把实时还我了吗谢谢@曹国伟 @微博小秘书 @微博管理员 @微博客服@微博反垃圾 [比心心][比心心][比心心][比心心]
evidence_reviews[2] {"source_id": "5293526166280129", "reading": "网络义", "reason": "紧接最后一次合体巡演话题，对消息作惊疑询问；话题提供被回应命题，不认证巡演事实。", "supports_sense_keys": ["m103-truth-query"]}
SOURCE 5293526166280129 full=True offset=0:20
#十个勤天最后一次合体巡演#尊嘟假嘟 ​
evidence_reviews[3] {"source_id": "5315634246458837", "reading": "网络义", "reason": "尊嘟假嘟后问啥时候定档，是消息真实性和具体时间的连问，所指作品未明。", "supports_sense_keys": ["m103-truth-query"]}
SOURCE 5315634246458837 full=True offset=0:10
尊嘟假嘟，啥时候定档
evidence_reviews[4] {"source_id": "5338100030507023", "reading": "网络义", "reason": "同类赞美微博模板后说听说发了ss可以回来再问真假；支持疑问功能，不补ss全称或视为独立传播源。", "supports_sense_keys": ["m103-truth-query"]}
SOURCE 5338100030507023 full=False offset=684:913
 宣传推广：企业和个人可以利用微博进行产品宣传和个人品牌推广，通过发布有吸引力的内容吸引更多目标受众。7. 实时反馈：用户可以通过评论、转发等方式对他人的内容进行实时反馈，形成更加立体的社交交流。8. 娱乐性：微博上有大量有趣、轻松、娱乐的内容，为用户提供消遣和放松的平台。总体而言，微博的好处在于它为用户提供了一个全方位、即时、广泛的社交和信息传递平台，使得用户能够更轻松地获取、分享信息，构建更加紧密的社交网络。听说发了ss可以回来！？尊嘟假嘟[吃瓜瓜]
evidence_reviews[5] {"source_id": "5358057574108675", "reading": "不足以判断", "reason": "只有四字，没有被询问消息，不能确定是发问、复读、卖萌还是引用。", "supports_sense_keys": []}
SOURCE 5358057574108675 full=True offset=0:4
尊嘟假嘟

## m104
CATALOG {"name": "雷霆", "original_meaning": "名词，打雷、威力猛烈", "current_meaning": "抽象梗，“大事不妙雷霆”，用于夸张紧张、震惊的情绪表达", "mechanism": "火影手游主播 coke 直播口头禅，抽象出圈", "period": "2024"}
reading_summary "雷霆有雷霆之势的普通猛烈迅速比喻，也用作猪脸、地名和穿搭的夸张负面修饰。当前核心不是单一紧张震惊台词；名单、用户名和不明cody称呼不能直接绑主播源流。"
senses [{"key": "m104-forceful-metaphor", "meaning": "雷霆之势比喻强劲、迅速的行动声势。", "usage_function": "普通成语式修辞，本包语境是政治军事评论而非自然打雷。"}, {"key": "m104-negative-modifier", "meaning": "在外貌、地名、穿搭前作夸张负面修饰，表达尴尬、怪异或强烈冲击感。", "usage_function": "自嘲和审美贬评，具体对象是否真丑或离谱不是语言研读可认证的事实。"}, {"key": "m104-catchphrase-pending", "meaning": "原表大事不妙雷霆及其具体主播台词来源未被本包证实。", "usage_function": "待核固定句/紧张反应，不从单字串命中补原句。"}]
boundary_notes ["政治军事评论中的事实、成本、动机和群体判断未经核实，仅用其雷霆之势说明普通修辞。", "雷霆坐姿在长梗清单里没有动作描述，清单中包含攻击性词也不等于该帖每句都实际攻击对象。", "自称雷霆猪脸是对自己入镜样貌的负面自嘲，不作为外貌客观测量。", "雷霆大cody未给人物身份或工作背景，不能因cody/coke相像就绑为同一主播。", "本包未证自然雷霆、球会名或游戏专名；不强加外部解释，2024和火影手游主播源流待核。"]
proposed_corrections [{"field": "current_meaning", "proposal": "补充实际有上下文的夸张负面定语，原固定句与紧张情绪义分列待核。", "reason": "猪脸与地名穿搭两例主要是审美冲击/尴尬评价。"}, {"field": "mechanism/period", "proposal": "coke、火影手游、2024的归属单列未核。", "reason": "没有明确原直播记录，不从另一个cody称呼推出来源。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227809134089204", "reading": "本义", "reason": "以雷霆之势迅速取得胜利是猛烈快速行动的常规比喻，不是大事不妙台词；政治推断不作事实认证。", "supports_sense_keys": ["m104-forceful-metaphor"]}
SOURCE 5227809134089204 full=False offset=506:1106
打不过你么？万一美军不给赔偿损失，带路党不是白死了？所以最稳妥办法，就是等美军兵临城下，再出来振臂一呼，既安全又有功劳，简直完美。没等马杜罗有大动作，“盟军”内部倒是互相博弈上了。这下懂王难办了。让美军下场全面进攻吧，真舍不得，主要是利益账算不过来。二十多年前打伊拉克，在战局摧枯拉朽的情况下，都花了一万亿美元，委内瑞拉国土面积是伊拉克两倍，要想全面占领扶植伪政权，按现在通胀水平，没几万亿美金下不来。可现在美国这国债水平，哪撑得起？除非以雷霆之势迅速取得胜利。哪有那么简单。只要战火一开，军工复合体为了能多捞钱，必定想方设法拖延战争节奏，要是速胜不了，拖成泥潭，不用想都知道，民主党肯定会顺势泼脏水，使绊子。光“油田优势”，可不足以堵住国会的口，毕竟谁都知道委内瑞拉油田有猫腻，都是稠油，好看不好采，别一个不小心，成为民主党弹劾他的理由。临近中期选举了，不能给民主党找机会扭转形势。因此对付委内瑞拉，政治和经济制裁性价比更高。可问题是，委内瑞拉缺制裁吗？这么多年，美国大棒他们没少吃，早就皮糙肉厚了。于是，大好局面瞬间尬住。说起来挺奇葩的，美国一向自诩拉美是其“后花园”，可偏偏整个拉美，几乎都和它有不共戴天之仇。谁让美国把美洲搞成了地狱模式。除了加拿大，各国有一个算一个，几乎都是一副民不聊生的惨状。作为离美国最近的拉美国家，古巴在地缘位置上处于绝对劣势，几十年来受到全方位、无死角的围追堵截，日
evidence_reviews[1] {"source_id": "5260737339722438", "reading": "引用讨论", "reason": "长串梗清单中仅见雷霆坐姿，没有具体动作或态度语境，不计负面定语或固定台词义的独立支持。", "supports_sense_keys": []}
SOURCE 5260737339722438 full=True offset=0:163
越烂的梗我越玩，鸡你太美孙笑川天皇你已急哭蓝瘦香菇我也要死吗我的身材很曼妙奶龙x胖猫哎呦喂胖宝宝好胖好可爱叮咚鸡爱你老己那个le啊顶级智斗咕咕嘎嘎galgame里不是这样的雷霆坐姿海的那边是什么桌角吧屠同吧大东北我的家乡美美桑内帝吧出征寸草不生请支持白日战纪凌驾~是有多绝望才能跳出这样的舞步我报赣南师大是人握持等一下怪盗基德
evidence_reviews[2] {"source_id": "5293527157444593", "reading": "不足以判断", "reason": "目标在@雷霆霹雳爆炸帅用户名，广告转发内容不解释雷霆用义。", "supports_sense_keys": []}
SOURCE 5293527157444593 full=False offset=197:528
/@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@无菌部落格://@非常拉风的小摩托://@爱博没有理由://@好爱王一博呀-YIBO://@唯爱_香菜85: //@绿眼睛的啵斯猫-YIBO://@雷霆霹雳爆炸帅: //@pamela梦幻空间: //@奶茶少少甜_://@pamela梦幻空间://@奶茶少少甜_  //@YIBO-OFFICIAL:#王一博瑞幸即享咖啡全球代言人# @王一博·YIBO 跟@瑞幸即享咖啡
evidence_reviews[3] {"source_id": "5315656879705562", "reading": "网络义", "reason": "看到自己不小心入镜的雷霆猪脸并说就很……，以强烈负面修饰自嘲样貌，不是实际天气或主播身份。", "supports_sense_keys": ["m104-negative-modifier"]}
SOURCE 5315656879705562 full=True offset=0:43
41107在美钕蛇油的pyq自拍的角落里看到了不小心入镜的我的雷霆猪脸，就很... ​
evidence_reviews[4] {"source_id": "5338126496305499", "reading": "网络义", "reason": "看狄仁杰3后称雷霆地名和穿搭、绷不住，雷霆作夸张审美负面修饰；不核所述版本或片名来源。", "supports_sense_keys": ["m104-negative-modifier"]}
SOURCE 5338126496305499 full=True offset=0:50
网上都说狄仁杰3没1和2好看，抱着试一试的心态看了，但一开头看到这雷霆地名和穿搭这还是有些绷不住 ​
evidence_reviews[5] {"source_id": "5358057808203453", "reading": "不足以判断", "reason": "询问雷霆大cody是否去某公司，定语可能贬评也可能昵称，但背景不明，不确认职业变化或主播同指。", "supports_sense_keys": []}
SOURCE 5358057808203453 full=True offset=0:28
请问之前ehp的雷霆大cody是去拉椅子公司了吗🫪💢 ​

## m105
CATALOG {"name": "雨姐", "original_meaning": "博主本名外号，东北农村生活博主", "current_meaning": "抽象符号，衍生大量雨姐文学，多用于抽象整活（部分二创低俗）", "mechanism": "网红东北雨姐，红薯粉事件塌房后抽象二创泛滥", "period": "2022 爆火，2024 大量抽象玩梗"}
reading_summary "雨姐可作普通熟人称呼，也可用东北雨姐标识cos对象、以雨姐形象贬评另一对象。游戏招募、威海超话及苏北用户名不证明实际是东北雨姐本人；红薯粉事件与具体文学套句尚未核实。"
senses [{"key": "m105-personal-address", "meaning": "雨姐作为对身边交谈者或某账号的称呼，所指未必是原表网红。", "usage_function": "日常称名，不能用共享称呼合并人物身份。"}, {"key": "m105-imitated-persona", "meaning": "东北雨姐被当作cos模仿的公众形象名。", "usage_function": "辨认表演/模仿对象；没有看图，不能描述实际服装、动作或核实出现场所。"}, {"key": "m105-comparison-label", "meaning": "用雨姐形象类比他人，带有发帖者的贬评倾向。", "usage_function": "类型化/形象比较，不等于被比较者就是雨姐，不证明其能力或品行。"}]
boundary_notes ["cos句明确模仿对象为东北雨姐，但不证明本人到过兰桂坊或cos活动事实。", "游戏招募进来就能看到东北雨姐可能是玩家昵称、模仿或噱头，不能认定本人参与。", "对孙杨及文中母亲对象的贬损仅作为被读语言记录，不认可能力诊断、人格或买通稿指控。", "威海雨姐/苏北雨姐与东北雨姐不能只因共有二字认定同指，也不能反向确断一定不同人。", "本包无完整雨姐文学套句或红薯粉事件资料；2022爆火、2024因事件传播、真实本名/外号关系均待核。"]
proposed_corrections [{"field": "original_meaning/current_meaning", "proposal": "区分普通称呼、明确东北雨姐的cos对象和形象比较；本名及全部二创低俗的推断不能凭词命中。", "reason": "日常照片对话与cos文本的指称/功能不同，只有一例有明显贬损语气。"}, {"field": "mechanism/period", "proposal": "事件与2022/2024传播历史另待来源核验，不用少量当代模仿例认证大量泛滥。", "reason": "本包没有原视频、事件原始文书或传播量证据。"}]
support_status "saved_context_support"
external_evidence []
relation_candidates []
evidence_reviews[0] {"source_id": "5227922937352517", "reading": "网络义", "reason": "cos东北雨姐明确把公众形象作为模仿对象，不是确认本人在兰桂坊；未看媒体不描述扮相。", "supports_sense_keys": ["m105-imitated-persona"]}
SOURCE 5227922937352517 full=True offset=0:20
cos东北雨姐是如何出现在兰桂坊的？ ​
evidence_reviews[1] {"source_id": "5238818874854927", "reading": "不足以判断", "reason": "鹅鸭杀招募称进来看到东北雨姐，但未说本人、昵称或表演，不能确认实际玩家身份与具体二创形式。", "supports_sense_keys": []}
SOURCE 5238818874854927 full=True offset=0:68
鹅鸭杀超话  DJR9TBU地下室轮抽7🟰全世界，新人友好房，大家嘎嘎有节目，巨有意思，没有小团体，特别又爱，进来就能看到东北雨姐 ​
evidence_reviews[2] {"source_id": "5282322942526662", "reading": "本义", "reason": "记录与雨姐看P图照片的日常对话，称呼承担交谈者指称，未见网红事件或类型贬评，不认定其真实身份。", "supports_sense_keys": ["m105-personal-address"]}
SOURCE 5282322942526662 full=True offset=0:58
雨姐今天看照片“你说要给我看照片的呢”我“没P完先给你看P完的”雨姐“太漂亮了好好看好美啊 旁边的人也是个男的” ​
evidence_reviews[3] {"source_id": "5293534233237679", "reading": "网络义", "reason": "以雨姐形象评价另一对象并夹带对孙杨的能力辱骂，确见负面形象类比；不把辱骂当能力事实或将两人判同一。", "supports_sense_keys": ["m105-comparison-label"]}
SOURCE 5293534233237679 full=True offset=0:36
能养出孙杨这么个至少看上去重度低能的体育生他娘这雨姐形象没必要再买通稿了
evidence_reviews[4] {"source_id": "5315651849952653", "reading": "不足以判断", "reason": "威海雨姐超话30天打卡只给社区名称与关注模板，没有证据指东北雨姐或其二创。", "supports_sense_keys": []}
SOURCE 5315651849952653 full=True offset=0:35
威海雨姐超话今天是我关注超话的第30天，希望能继续伴你一路前行～ ​
evidence_reviews[5] {"source_id": "5358056372176907", "reading": "不足以判断", "reason": "目标仅在@苏北雨姐用户名，她力量等转发评论不提供该名字与原表对象的同指依据。", "supports_sense_keys": []}
SOURCE 5358056372176907 full=False offset=13:239
://@黑山老桃桃桃:啊啊啊啊//@在帽带绒球与蔚蓝深海之间://@古钱窗://@亚细亚太妹研究所:温州又称小福建//@AccidentallyTragic:我老了一定要这样//@dsolo66://@小粉狗王大红://@干野夏向:当我老了//@没品校花:有梦想谁都了不起//@张元坤的英巴6:宝刀未老//@让我成为你心里的瘤蛋:奶力量//@鸡儿妈妈://@帅宝然酱:一切都来得及//@枝钕籹釹氼://@護送牠趁機消逝時:基因觉醒//@苏北雨姐:她力量

