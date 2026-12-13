# 成员原作归档

这里保存成员提交时的文件和相对目录。MemeScope 运行、前端构建和图谱请求都不需要此目录；需要回看原作或重新提取数据时再使用它。

| 提交 | 原作及资料 |
|---|---|
| 左依晗 `726247c` | [社区知识图谱](<zuoyihan/result/知识图谱.html>)、[第二版关系图](<zuoyihan/result/烂梗关系图谱_第二版.html>)、[证据说明](<zuoyihan/result/清洗数据语义证据说明.html>)、[研究资料](<zuoyihan/lifecycle_analysis/>)、[交付数据](<zuoyihan/complete_data/>) |
| liyingbao `aa6cb98` | [知识图谱与特征分析](<liyingbao/meme-knowledge-graph/meme-knowledge-graph.html>)、[工作簿](<liyingbao/网络梗知识图谱与特征分析.xlsx>) |

本地查看 HTML 时保留旁边的 `assets/` 和 `_shared/`。归档保留了原来的报告和实验脚本，内部历史路径按当时目录理解。重新运行这些实验可能需要额外的数据库、依赖或路径调整；提取正式系统数据无须运行它们。

## 从原作更新展示数据

在项目根目录执行，使用 Python 标准库。默认重新生成 `data/research/`，`--check` 只比较、不写文件：

```powershell
.\.venv\Scripts\python.exe scripts/extract_research_data.py --check
.\.venv\Scripts\python.exe scripts/extract_research_data.py
.\.venv\Scripts\python.exe -m pytest tests/test_display_reads.py -q
```

| 输出文件 | 提取依据 |
|---|---|
| `community-graph.json` | `zuoyihan/result/知识图谱.html` 内嵌的 `dataset`，保留社区、坐标和边 |
| `meme-features.json` | `liyingbao/meme-knowledge-graph/assets/meme-data.js` 的词条特征，与目录 ID、名称核对 |
| `cooccurrence.json` | `zuoyihan/lifecycle_analysis/cooccurrence_analysis/` 的节点中心性、所有共现边、关键边时间演化 |
| `monthly-network.json` | 同目录的月度网络统计 |
| `representative-curves.json` | `zuoyihan/result/烂梗分析逐梗明细.csv` |
| `classification.json` | `zuoyihan/lifecycle_analysis/cause_showcase/消融结果.csv` |

`manifest.json` 记录格式版本和六份输出的 SHA256。更新时连同 JSON 一起提交。正式后端只读取并校验以上文件，不解析原始 HTML、JS 或 CSV。
