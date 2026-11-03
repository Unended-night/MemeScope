"""Import White's workbook without rewriting it or inventing sources."""
import json
import re
from collections import Counter
from datetime import date, datetime
from pathlib import Path
from openpyxl import load_workbook
from openpyxl.utils.datetime import from_excel

ROOT = Path(__file__).resolve().parents[1]
CATEGORIES = ['谐音与缩写', '事件与人物', '身份与群体标签', '比喻与语义泛化', '反讽与评价', '网络亚文化']

def category(mechanism, current):
    if any(x in mechanism for x in ['谐音', '近音', '空耳', '缩略', '缩写', '音译', '拼音', '通假']):
        return CATEGORIES[0]
    if any(x in mechanism for x in ['博主', '主播', '电影', '台词', '事件', '蔡徐坤', '科比', '张雪峰', '网红', '电视剧']):
        return CATEGORIES[1]
    if any(x in mechanism for x in ['群体', '性别', '身份', '阶层', '称谓', '疾病', '标签', '医学']):
        return CATEGORIES[2]
    if any(x in mechanism for x in ['比喻', '隐喻', '映射', '类比', '泛化', '引申']):
        return CATEGORIES[3]
    if any(x in mechanism for x in ['反讽', '讽刺', '嘲讽', '评价']):
        return CATEGORIES[4]
    return CATEGORIES[5]

EXTRA_ALIASES = {
    '唐／唐人': ['唐', '唐人', '唐完了'], '唐': ['唐', '唐完了'],
    '安卓／安卓人': ['安卓', '安卓人'], '预制／预制人': ['预制', '预制人'],
    '癫公／癫婆': ['癫公', '癫婆'], '下头／下头男': ['下头', '下头男'],
    '普信／普信男': ['普信', '普信男'], '直升机（科比的）': ['直升机', '牢大'],
    '巧乐兹（张雪峰的）': ['巧乐兹'], '冯冯（老冯）': ['冯冯', '老冯'],
    '蚌埠': ['蚌埠', '蚌埠住了'], '奥力给': ['奥力给', '奥利给'],
    '奥里给': ['奥里给', '奥利给'], '龙虾': ['龙虾', '养龙虾'],
    '芭比Q': ['芭比Q', '芭比q'], 'Strong哥': ['Strong哥', 'strong哥', 'strong姐'],
}

def build():
    src = ROOT / '150个梗.xlsx'
    wb = load_workbook(src, data_only=True)
    sheet = wb['网络梗汇总表']
    items = []
    for row in range(3, sheet.max_row + 1):
        values = [sheet.cell(row, col).value for col in range(1, 8)]
        if not values[1]:
            continue
        _, name, mechanism, period, original, current, editor = values
        name = str(name).strip()
        period_notes = []
        if isinstance(period, (datetime, date)):
            period = period.isoformat()[:10]
        elif isinstance(period, (int, float)) and 30000 <= period <= 60000:
            period_notes.append(f'原表时间单元格为数值 {period}，按Excel日期序列转换，待人工确认。')
            period = from_excel(period, wb.epoch).date().isoformat()
        else:
            period = str(period or '待核实').strip()
        aliases = EXTRA_ALIASES.get(name) or [a.strip() for a in re.split(r'[／/]', name) if a.strip()]
        if name not in aliases:
            aliases = [name, *aliases]
        mechanism, original, current = [str(x or '待补充').strip() for x in [mechanism, original, current]]
        items.append({
            'id': f'm{len(items)+1:03d}', 'name': name, 'aliases': list(dict.fromkeys(aliases)),
            'category': category(mechanism, current), 'mechanism': mechanism, 'period': period,
            'original_meaning': original, 'current_meaning': current,
            'risk_note': '词条包含多种用义；是否低俗、贬损或攻击必须结合具体语境，不以命中词语直接判定。',
            'source_status': '用户整理资料 · 外部来源尚待逐条核验',
            'provenance': {'file': src.name, 'sheet': sheet.title, 'row': row},
            'editor': editor or '', 'notes': period_notes,
        })
    counts = Counter(i['name'] for i in items)
    for item in items:
        if counts[item['name']] > 1:
            item['notes'].append('原表存在同名记录，保留各自释义与来源行；频率不可按同名条目累加。')
    target = ROOT / 'data' / 'catalog.json'
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(json.dumps(items, ensure_ascii=False, indent=2), encoding='utf-8')
    audit = {'entries': len(items), 'distinct_names': len(counts), 'duplicate_names': {k: v for k, v in counts.items() if v > 1}, 'numeric_dates_converted': [i['name'] for i in items if any('日期序列' in n for n in i['notes'])], 'classification': '基于原表成因关键词的初步分类，非人工验证结论', 'source': src.name}
    (ROOT / 'data' / 'catalog_audit.json').write_text(json.dumps(audit, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(audit, ensure_ascii=False))

if __name__ == '__main__':
    build()
