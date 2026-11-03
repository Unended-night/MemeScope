"""Observe actual native canvas tick bounds on original8765; GET-only, no fixtures.

Usage: .venv/Scripts/python.exe scripts/browser_catalog_axis.py before|after
Each run writes a new timestamped artifact. Exit 1 retains clipping evidence.
"""
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
from urllib.parse import urlsplit
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]
if hasattr(sys.stdout, 'reconfigure'):
    sys.stdout.reconfigure(encoding='utf-8')
URL = 'http://127.0.0.1:8765'
OUT = ROOT / 'artifacts/continuation-20261103' / ('axis-' + sys.argv[1] + '-' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ'))
OUT.mkdir(parents=True)
OBSERVE = r"""(() => {
  const original = CanvasRenderingContext2D.prototype.fillText;
  const records = new WeakMap();
  CanvasRenderingContext2D.prototype.fillText = function(text, x, y, ...rest) {
    const result = original.call(this, text, x, y, ...rest);
    const host = this.canvas.closest('[aria-label="当前数据集每日梗提及趋势"]');
    if (host && /^\d[\d,]*$/.test(String(text)) && this.textAlign === 'right') {
      const m = this.measureText(text), t = this.getTransform();
      const left = t.a * (x - m.actualBoundingBoxLeft) + t.c * y + t.e;
      const right = t.a * (x + m.actualBoundingBoxRight) + t.c * y + t.e;
      const entries = records.get(this.canvas) || new Map();
      entries.set(String(text), {text: String(text), left, right, canvasWidth: this.canvas.width});
      records.set(this.canvas, entries);
    }
    return result;
  };
  window.__axisBounds = () => Array.from(document.querySelectorAll('.trend-panel canvas')).flatMap(c => [...(records.get(c)?.values() || [])]);
})();"""
report = {'url': URL, 'phase': sys.argv[1], 'method': 'native fillText/measureText/getTransform observation; unmodified real responses', 'viewports': [], 'errors': [], 'blocked': []}
try:
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True, executable_path=r'C:\Program Files\Google\Chrome\Application\chrome.exe')
        context = browser.new_context(viewport={'width': 1600, 'height': 1000}, device_scale_factor=1, service_workers='block')
        def restrict(route):
            parsed = urlsplit(route.request.url)
            if parsed.scheme == 'http' and parsed.netloc == '127.0.0.1:8765' and route.request.method == 'GET':
                route.continue_()
            else:
                report['blocked'].append({'url': route.request.url, 'method': route.request.method})
                route.abort()
        context.route('**/*', restrict)
        context.add_init_script(OBSERVE)
        page = context.new_page()
        page.on('pageerror', lambda error: report['errors'].append(str(error)))
        page.goto(URL + '/#catalog', wait_until='domcontentloaded')
        page.wait_for_function('window.__axisBounds().some(x => Number(x.text.replaceAll(",", "")) >= 10000)', timeout=60000)
        for width in (1600, 768, 390, 320):
            if width != 1600:
                page.set_viewport_size({'width': width, 'height': 1000})
                page.evaluate('async () => { await new Promise(r => requestAnimationFrame(() => requestAnimationFrame(r))); }')
                page.wait_for_function('''() => {
                    const canvas = document.querySelector('.trend-panel canvas');
                    const bounds = window.__axisBounds();
                    return canvas && bounds.some(x => Number(x.text.replaceAll(',', '')) >= 10000)
                        && bounds.every(x => x.canvasWidth === canvas.width);
                }''', timeout=60000)
            panel = page.locator('.trend-panel')
            panel.screenshot(path=str(OUT / f'trend-{width}.png'), animations='disabled')
            bounds = page.evaluate('window.__axisBounds()')
            layout = page.evaluate('''() => ({ viewport: innerWidth, pageWidth: document.documentElement.scrollWidth,
                panelWidth: document.querySelector('.trend-panel').getBoundingClientRect().width,
                chartWidth: document.querySelector('.trend-panel .chart').clientWidth })''')
            clipped = [x for x in bounds if x['left'] < 0 or x['right'] > x['canvasWidth']]
            report['viewports'].append({'width': width, 'layout': layout, 'bounds': bounds, 'clipped': clipped})
        context.close()
        browser.close()
    report['passed'] = (len(report['viewports']) == 4 and not report['errors'] and not report['blocked']
        and all(not v['clipped'] and v['layout']['pageWidth'] <= v['layout']['viewport'] + 1
                and v['layout']['panelWidth'] <= v['layout']['viewport'] for v in report['viewports']))
except Exception as exc:
    report['errors'].append(str(exc))
    report['passed'] = False
finally:
    (OUT / 'report.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'passed': report['passed'], 'report': str(OUT / 'report.json'), 'errors': report['errors'], 'clipped': {v['width']: v['clipped'] for v in report['viewports']}}, ensure_ascii=False))
raise SystemExit(0 if report['passed'] else 1)
