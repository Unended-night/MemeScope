import test from 'node:test'
import assert from 'node:assert/strict'
import fs from 'node:fs/promises'
import ts from 'typescript'

test('select menus cap height, scroll long lists, and stay within the viewport', async () => {
  const source = await fs.readFile(new URL('../src/Select.tsx', import.meta.url), 'utf8')
  const css = await fs.readFile(new URL('../src/select.css', import.meta.url), 'utf8')
  const code = ts.transpileModule(source, { compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX } }).outputText
  const exports = {}
  const dependencies = {
    react: { Children: { toArray: value => [value] }, isValidElement: () => false },
    'lucide-react': { Check: 'check', ChevronDown: 'chevron' },
    'react/jsx-runtime': { jsx() {}, jsxs() {} },
    './select.css': {},
  }
  new Function('require', 'exports', code)(name => dependencies[name], exports)
  const place = exports.calculateSelectPopoverPosition
  const lower = place({ left: 1100, top: 780, bottom: 820, width: 160 }, 30, 1600, 900)
  assert.equal(lower.height, 320)
  assert.equal(lower.top, 454)
  assert.ok(lower.top >= 12 && lower.top + lower.height <= 888)
  const upper = place({ left: 350, top: 20, bottom: 60, width: 220 }, 4, 900, 700)
  assert.equal(upper.top, 66)
  assert.ok(upper.left >= 12 && upper.left + upper.width <= 888)
  assert.ok(css.includes('max-height:calc(100vh - 24px)'))
  assert.ok(css.includes('flex:1;overflow:auto'))
  assert.ok(!source.includes('输入关键词筛选'))
  assert.ok(!source.includes('select-search'))
  const sourceFiles = (await fs.readdir(new URL('../src/', import.meta.url))).filter(name => name.endsWith('.tsx'))
  for (const name of sourceFiles) {
    const content = await fs.readFile(new URL(`../src/${name}`, import.meta.url), 'utf8')
    assert.ok(!/<select(?:\s|>)/.test(content), `${name} should use the shared selector`)
  }
})

test('model settings omits the two redundant cards while analysis retains the send destination notice', async () => {
  const settings = await fs.readFile(new URL('../src/Dialogs.tsx', import.meta.url), 'utf8')
  const analysis = await fs.readFile(new URL('../src/Analysis.tsx', import.meta.url), 'utf8')
  assert.ok(!settings.includes('尚未配置模型服务'))
  assert.ok(!settings.includes('分析文本在 LLM 模式下会由后端发送至此服务'))
  assert.ok(analysis.includes('调用模型时，原句、上下文和候选词义会发送至配置的服务。'))
})
