# 快手：正常官网连通与首轮搜索尝试

## 用户授权与边界

2026-12-06用户要求“放弃抖音，试试快手”，并要求删除已获取的抖音数据。抖音监测已停用，数据删除及其他平台未变的证据见`docs/DOUYIN_YEAR.md`和`artifacts/platform-switch/douyin-deletion-20261206T104306Z.json`。本次快手只做正常网站连通、登录及最多一个关键词首屏的尝试，不代表正式大规模采集，也没有新建定时监测、线程或子代理。

仍以原150定义及精确别名、上海2025-10-26至2026-10-25、作品自身文字文案和可信发表时间为研究边界。不采评论/回复/媒体/OCR，不以作者、搜索关联或页面标题替代自身文案命中，不声称视频全文、梗义确认或年度覆盖。

独立正常headed Google Chrome使用`data/crawler_profiles/kuaishou-year`，CDP只监听本机9239。不是抖音profile、不是个人Chrome，不调用本地上游快手native客户端，不注入stealth或签名捕获脚本，不直接重放GraphQL/REST请求，不代理、不换身份、不绕过登录或平台验证。页面自然生成签名和请求不等于本地实现签名；仅观察正常页面行为。

## 2026-12-06 10:49 UTC：真实官网访问与一次搜索

10:49:18 UTC实际启动专用正常Chrome；随后重新核验绝对可执行文件、独立profile、浏览器创建时间及127.0.0.1:9239监听归属，无既存快手采集器。

- 官网首页HTTP200，真实可见搜索框1个。
- 在该官网搜索框输入原精确别名“红温”并正常按Enter一次；不是构造API请求。
- 实际观察到1个与该关键词严格对应的官网搜索请求，HTTP200。但返回JSON未符合目前检查的已知结果结构，状态`unknown_search_response_requires_diagnosis`。HTTP成功不等于业务搜索成功。
- 自身文案投影0、业务库新增0；没有把建议、作者信息或未知结构伪装成作品结果。
- 未保存原响应，仅保留响应SHA关联与不含凭据的诊断；不能从投影独立重算原响应SHA。未知结构未重试，也没有重发请求来获取原响应。

任务目录：`data/crawler/kuaishou-browser-pilot-20261206T104932Z`。当时浏览器PID35756仅是历史证据，后续必须按新鲜进程与创建时间核验，不能直接复用PID/HWND。

## 10:50–10:51 UTC：只读诊断与正常登录窗口

只读检查当前官网搜索页：页面加载完成、作品链接0，页面包含登录入口，未见预设的安全验证提示或验证iframe；正常登录标志尚不存在。不能据此断言“未登录就是未知响应结构的唯一原因”，目前失败原因尚未确定。

随后在官网已存在的正常登录控件上仅点击一次（可交互祖先内的短文本SPAN，未force点击、未修改DOM），并按新鲜归属显示唯一专用快手主窗口供用户正常登录。没有导出二维码、账号、Cookie或令牌，也没有操作个人浏览器或共享终端。点击后的登录对话框具体文案没有得到确认，因此不声称已经显示某种二维码或验证码。

当前状态为`waiting_for_normal_user_login_then_response_diagnosis`，没有持续采集worker，没有快手监测任务。用户正常登录后，先复核登录/验证与响应结构，再决定是否继续有限官网搜索；不能自动反复请求或把一次连通尝试升级为正式采集。

## 本地证据与检查

- `artifacts/kuaishou-year/browser-launch.json`：实际启动。
- `artifacts/kuaishou-year/probe-20261206T104932Z.json`：一次正常搜索，未知响应，0文案/0入库。
- `artifacts/kuaishou-year/page-diagnosis-20261206T105037Z.json`：只读页面诊断，0新增搜索。
- `artifacts/kuaishou-year/normal-login-20261206T105142Z.json`：正常登录点击和专用窗口显示，0新增搜索。
- `artifacts/kuaishou-year/pilot-status.json`与任务`state.json`：已同步并读回的状态；`active-job.json`明确没有持续采集器或监测。

本地尝试脚本为`artifacts/kuaishou-year/normal_browser_trial.py`。native Python编译、离线请求精确匹配/非视频结构拒绝/业务拒绝/投影不包含作者资料检查通过；没有运行生产客户端或安装依赖。以上不是全项目测试通过声明。
