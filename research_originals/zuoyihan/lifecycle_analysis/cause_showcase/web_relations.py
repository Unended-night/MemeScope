"""Public sources for additional people, source material, and related expressions."""

KOBE = "https://www.bjnews.com.cn/detail/1784210621019471.html"
KOBE_MEMES = "https://gengtu.net/memes/origin/zobayan/"
ZHANG = "https://finance.sina.cn/2026-07-10/detail-inihinfz5201273.d.html"
ZHANG_VARIANTS = "https://zh.wikipedia.org/wiki/%E5%BC%A0%E9%9B%AA%E5%B3%B0"
CAI = "https://k.sina.com.cn/article_6192937794_17120bb4202001wocf.html"
FILM = "https://www.sohu.com/a/989116860_165244"
FILM_VARIANTS = "https://wattbrother.com/377425"
MA = "https://img1.xinmin.cn/dfsports/2020-11-20/A101120.pdf#page=1"
WANG = "https://www.thepaper.cn/newsDetail_forward_20484166"
WANG_ZHENZE = "https://media.people.com.cn/n1/2019/0902/c429532-31331998.html"
BBQ = "https://dailyview.tw/popular/detail/15661"

# A target ID starting with m refers to an existing catalog entry.
WEB_RELATIONS = [
    ("m061", "科比", "人物与事件", "直升机词条具体指向科比相关的事故及后续网络用法。", KOBE),
    ("m061", "牢大", "同源衍生", "科比称呼的网络变体，与直升机是同一组二创素材。", KOBE_MEMES),
    ("m061", "肘击", "同源衍生", "同一批科比二创里的动作意象，普通体育用法另计。", KOBE_MEMES),
    ("m110", "科比", "特定义项", "只连接科比模仿语境中的英文感叹，日常英语 man 不计。", KOBE_MEMES),
    ("m110", "What can I say", "模仿句式", "科比二创语境下与 man 连用的句式。", KOBE_MEMES),
    ("m065", "张雪峰", "人物与直播", "巧乐兹相关二创使用张雪峰吃雪糕的直播片段。", ZHANG),
    ("m065", "雪碧", "同人衍生", "同一人物的另一项二创素材，普通饮料用法另计。", ZHANG),
    ("m065", "除雪机", "同人衍生", "张雪峰跑步机片段衍生的双关称呼。", ZHANG_VARIANTS),
    ("m065", "雪人三项", "梗组总称", "把巧乐兹、雪碧和跑步机相关二创归在一起的称呼。", ZHANG_VARIANTS),
    ("m133", "蔡徐坤", "表演者", "篮球与舞蹈表演片段被用于二创。", CAI),
    ("m133", "只因你太美", "空耳原句", "二创词形来自对歌曲歌词的听音改写。", CAI),
    ("m133", "背带裤打篮球", "画面素材", "表演片段中的服装和篮球元素。", CAI),
    ("m133", "m047", "同人衍生", "小黑子是这批二创传播中的称呼。", CAI),
    ("m133", "m139", "同一表演背景", "唱跳 rap 与篮球表演的传播语境相连。", CAI),
    ("m047", "蔡徐坤", "特定指称", "只指蔡徐坤二创语境里的戏称。", CAI),
    ("m139", "蔡徐坤", "同一表演背景", "关联蔡徐坤篮球与舞蹈素材的二创。", CAI),
    ("m133", "香精煎鱼", "同人衍生", "报道记载的后续谐音梗。", CAI),
    ("m133", "荔枝", "同人衍生", "二创语境中的谐音表达，水果义另计。", CAI),
    ("m133", "树脂", "同人衍生", "二创语境中的谐音表达，材料义另计。", CAI),
    ("m116", "赌侠2：上海滩赌圣", "电影出处", "电影片段中的验牌桥段。", FILM),
    ("m117", "法国赌神", "角色与台词", "相关二创引用法国赌神桥段。", FILM_VARIANTS),
    ("m116", "牌没有问题", "同场衍生", "同一二创语境中常一起引用的说法。", FILM_VARIANTS),
    ("m148", "王宝钏", "剧情人物", "梗源于该角色相关影视剧情。", WANG),
    ("m148", "薛平贵与王宝钏", "剧集出处", "原剧情被截取并传播。", WANG),
    ("m055", "王宝钏", "用例人物", "该人物被网民用来讨论恋爱脑。", "https://www.thepaper.cn/newsDetail_forward_20463780"),
    ("m084", "王境泽", "节目人物", "真香二创所用的电视节目人物。", WANG_ZHENZE),
    ("m084", "变形计", "节目出处", "同一言行反转的综艺片段。", WANG_ZHENZE),
    ("m141", "马保国", "台词人物", "不讲武德和耗子尾汁出自同一人的网络传播语录。", MA),
    ("m141", "耗子尾汁", "同源语录", "与不讲武德同属马保国二创语录。", MA),
    ("m141", "没有闪", "同源语录", "同一人叙述中的句段。", MA),
    ("m135", "无赖_电音吃鸡", "主播出处", "游戏视频里的电音配音传播。", BBQ),
    ("m135", "完了芭比Q了", "完整句式", "芭比Q的完整复用句式。", BBQ),
    ("m064", "赛马娘", "动画出处", "动画片段里的蜂蜜哼唱是这组空耳素材。", "https://zh.wikipedia.org/wiki/哈基米_(网络用语)"),
    ("m131", "保保熊", "短视频创作者", "创作者在采访中回顾了该句的录制和传播。", "https://www.thepaper.cn/newsDetail_forward_29705105"),
    ("m146", "栓Q哥", "视频人物", "阳朔导游刘涛在短视频中说的感谢语被音译传播。", "https://m.bjnews.com.cn/detail/165599548714933.html"),
    ("m050", "985废物引进计划", "发源社区", "早期报道将这个表达指向同名豆瓣小组。", "https://news.ifeng.com/c/7yTEbp7C3xP"),
    ("m093", "老八秘制小汉堡", "主播衍生", "主播视频反复使用的名场面和口号。", "https://wapbaike.baidu.com/item/老八秘制小汉堡/49765392"),
    ("m009", "偷感很重", "常见搭配", "网络流行用法中较完整的评价形式。", "https://psy.china.com.cn/2024-10/15/content_42937376.htm"),
    ("m049", "幻兽帕鲁", "游戏出处", "游戏生物的劳作设定被转用于打工人自嘲。", "https://m.huxiu.com/article/2621596.html"),
    ("m049", "资本家模拟器", "游戏二创说法", "报道记录该游戏被玩家用于模拟资本家压榨劳动力的玩笑。", "https://m.huxiu.com/article/2621596.html"),
    ("m053", "国男", "谐音对照", "在性别争论中的一项对应义，普通姓名用法另计。", "https://m.maigoo.com/goomai/277469.html"),
    ("m073", "寄了", "完整梗义句式", "限定事情失败或没戏了的网络用法，邮寄义另计。", "https://chaxinci.com/ci/jile"),
    ("m105", "东北雨姐", "特定人物", "只关联平台博主及其内容，普通称呼雨姐另计。", "https://m.bjnews.com.cn/detail/1728958352129561.html"),
    ("m105", "红薯粉条", "相关报道事件", "该人物直播相关事件中的物品。", "https://m.bjnews.com.cn/detail/1728958352129561.html"),
    ("m109", "奥利给", "常见变体", "加油和自勉义的常见写法。", "https://m.thepaper.cn/baijiahao_9679774"),
    ("m130", "奥利给", "常见变体", "加油和自勉义的常见写法。", "https://kaikki.org/dictionary/Chinese/meaning/%E5%A5%A7/%E5%A5%A7%E5%88%A9/%E5%A5%A7%E5%88%A9%E7%B5%A6.html"),
    ("m109", "冬泳怪鸽", "传播人物", "该博主反复引用这一加油口号。", "https://news.ifeng.com/c/8WCbZfWR3Ba"),
    ("m119", "Bruno Mars", "歌曲表演者", "只关联目录里的歌曲义项，不涉及网安缩写。", "https://www.officialcharts.com/songs/rose-bruno-mars-apt/"),
    ("m119", "ROSÉ", "歌曲表演者", "歌曲 APT. 的另一位合唱者。", "https://www.officialcharts.com/songs/rose-bruno-mars-apt/"),
    ("m138", "马牛逼", "人物及台词", "该表演名和短视频中的自报名号相连。", "https://sspai.com/post/68856"),
    ("m138", "社交牛逼症", "相关二创", "媒体描述该表演与这个梗在网络传播中互相带动。", "https://www.thepaper.cn/newsDetail_forward_14380675"),
    ("m149", "车位争执", "代表性场景", "二创模仿流传视频里重复喊退、跺脚与比划的动作。", "https://cv.cm/zh-cn/memes/tuituitui/"),
    ("m150", "海清", "说话者", "海清在选秀节目中用该语句支持选手欧豪。", "https://sjb.qlwb.com.cn/qlwb/PDF/20220529/A09.pdf#page=1"),
    ("m150", "欧豪", "台词对象", "节目中的表演对象。", "https://sjb.qlwb.com.cn/qlwb/PDF/20220529/A09.pdf#page=1"),
]
