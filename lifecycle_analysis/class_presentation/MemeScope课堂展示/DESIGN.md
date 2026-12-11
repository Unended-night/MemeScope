# DESIGN — MemeScope 课堂展示（学术风）

## 全局约定

- 画布 1280×720；安全区 padding 上下 60、左右 60；内容区 x=60~1220、y=80~660；页脚 y=670。
- 页眉 A3：主色顶条 + 主标题（32px Bold）+ 标题下 1px 贯通细线（视觉母题，全篇只落主标题一处）。
- 配色：主色 `#1E4FA8`，中色 `#3D7BD9`，警示 `#D9534F`，浅色 `#E8EFF8`，背景 `#FFFFFF` / `#F7F9FC`，正文 `#1A2230`，辅助字 `#4A5568`，分隔 `#D6DCE5`。
- 字体：中文 Microsoft YaHei / 思源黑；封面英文 Times。字号：封面 60、主标 32、卡标题 24、正文 22、表格 18–20、注释 14。
- 配图：全篇 L1 统一为“真实数据分析图表”（既有实验结果 PNG），不使用生成插画。素材见 assets/。
- 每页结构：标题 → 主体（图/表/卡）→ 底部结论条（主色浅底 + 判断句）。

## 逐页设计

| 页 | title | type | role | rhythm | layout | visual | density | anti_pattern |
|---|---|---|---|---|---|---|---|---|
| 01 | Meme 传播模式与采样偏差 | cover | hero | peak | 居中论文式封面 | 无图，主色顶条 | 字数约 60 / 图 0 / 留白 45% | 禁装饰图、禁多卡 |
| 02 | 研究背景：为什么不能只看帖子数 | content | supporting | valley | 左标题色块 + 右三段卡 | 无图 | 字数约 260 / 图 0 / 留白 18% | 禁等宽四卡 |
| 03 | 数据与研究范围 | content | supporting | valley | KPI 三联数 + 说明卡 | 无图 | 字数约 240 / 图 0 / 留白 15% | 禁把数字塞进窄框 |
| 04 | 数据质量与采样偏差 | content | supporting | valley | 三卡并列 + 底部禁令条 | assets/sample_volume.png | 字数约 220 / 图 1 / 留白 15% | 禁警示色超量 |
| 05 | 整体传播趋势 | content | supporting | peak | 大图配文 | assets/overall_trend.png | 字数约 180 / 图 1 / 留白 12% | 禁把图缩到角落 |
| 06 | 两类传播模式（k=2） | content | supporting | valley | 大图配文 + 右侧卡 | assets/cluster_k2.png | 字数约 220 / 图 1 / 留白 12% | 禁三卡横排 |
| 07 | 典型案例 | content | supporting | valley | 四宫格图 + 底部结论 | assets/typical_cases.png | 字数约 160 / 图 1 / 留白 10% | 禁图注遮曲线 |
| 08 | 为什么选择 k=2 | content | supporting | valley | 表格 + ARI 条 | 无图 | 字数约 200 / 图 0 / 留白 12% | 禁只摆数字无判断 |
| 09 | 采样偏差稳健性 | content | supporting | valley | 图 + 右栏读数 | assets/robustness_curves.png | 字数约 200 / 图 1 / 留白 12% | 禁四卡并列 |
| 10 | 文献模式对照 | content | supporting | valley | 图 + 结论条 | assets/rule_patterns.png | 字数约 240 / 图 1 / 留白 12% | 禁强行凑四类 |
| 11 | 研究结论与局限 | content | supporting | valley | 左结论卡 + 右禁令卡 | 无图 | 字数约 260 / 图 0 / 留白 15% | 禁金色/装饰 |
| 12 | 总结 | ending | hero | peak | 大字金句 + 页脚 | 无图 | 字数约 90 / 图 0 / 留白 40% | 禁烟花装饰 |
| 13 | 附录 1 · 共现网络研究设计与口径 | content | appendix | valley | KPI 三联数 + 说明卡 | 无图 | 字数约 230 / 图 0 / 留白 15% | 禁把共现当因果 |
| 14 | 附录 2 · 整体网络与高频≠强关联 | content | appendix | peak | 左网络图 + 右三卡 + 数字条 | assets/cooc_fig02.png | 字数约 210 / 图 1 / 留白 12% | 禁只摆次数 |
| 15 | 附录 3 · 社区、桥接与月度演化 | content | appendix | valley | 双图并排 + 三卡 | assets/cooc_fig03.png、cooc_fig06.png | 字数约 190 / 图 2 / 留白 12% | 禁称语义社区 |
| 16 | 附录 4 · 稳健性与拓展结论 | content | appendix | valley | 表格 + 两卡 | 无图 | 字数约 210 / 图 0 / 留白 12% | 禁过度宣称稳定 |

## 内容主线

提出问题（1–2）→ 交代数据边界（3–4）→ 给证据（5–7）→ 证明稳健（8–9）→ 对照文献并划界（10–11）→ 收口（12）。

正片 12 页收口后，附录 13–16 页为拓展研究（Meme 共现网络），供提问环节使用，不计入 5 分钟讲稿；页脚标「附 N / 4」，不改动正片页码。

## 附录素材

`assets/cooc_fig01.png` ~ `cooc_fig06.png` 直接复制自 `cooccurrence_analysis/fig01_*` ~ `fig06_*.png`，未修改原图；页面实际使用 02 / 03 / 06。页面源文件 `slides/13.slide` ~ `slides/16.slide`，沿用正片的配色、字号与「标题 → 主体 → 结论条 → 页脚」结构。
