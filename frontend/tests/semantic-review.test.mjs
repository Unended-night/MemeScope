import { createRequire } from 'node:module'
import fs from 'node:fs'
import ts from 'typescript'

// Bridge the original real-React TSX assertions into the package's node:test glob.
const require = createRequire(import.meta.url)
for (const extension of ['.ts', '.tsx']) {
  require.extensions[extension] = (module, filename) => module._compile(ts.transpileModule(fs.readFileSync(filename, 'utf8'), {
    compilerOptions: { target: ts.ScriptTarget.ES2022, module: ts.ModuleKind.CommonJS, jsx: ts.JsxEmit.ReactJSX },
  }).outputText, filename)
}
require.extensions['.css'] = () => {}
require('../src/SemanticReview.test.tsx')
