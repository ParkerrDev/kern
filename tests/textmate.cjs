// Test the packaged grammar with VS Code's tokenizer and regular expression engine.
const assert = require('node:assert/strict')
const fs = require('node:fs')
const textmate = require('vscode-textmate')
const onig = require('vscode-oniguruma')
const dir = 'editors/metal-lang/'
const read = path => fs.readFileSync(path, 'utf8')
const grammar = JSON.parse(read(dir + 'syntaxes/metal-lang.tmLanguage.json'))

async function test() {
  const bytes = fs.readFileSync(require.resolve('vscode-oniguruma/release/onig.wasm'))
  await onig.loadWASM(bytes.buffer.slice(bytes.byteOffset, bytes.byteOffset + bytes.byteLength))
  const registry = new textmate.Registry({
    onigLib: Promise.resolve({
      createOnigScanner: patterns => new onig.OnigScanner(patterns),
      createOnigString: text => new onig.OnigString(text)
    }),
    loadGrammar: async scope => scope === grammar.scopeName ? grammar : null
  })
  const language = await registry.loadGrammar(grammar.scopeName)
  const tokens = new Set()
  for (const path of [dir + 'samples/mix.metl', dir + 'samples/runs.metl', 'docs/effects/header.metl']) {
    let state = textmate.INITIAL
    for (const line of read(path).split('\n')) {
      const result = language.tokenizeLine(line, state)
      state = result.ruleStack
      for (const token of result.tokens) {
        const word = line.slice(token.startIndex, token.endIndex)
        tokens.add(word + ' ' + token.scopes.at(-1))
      }
    }
  }
  for (const pair of [
    'fn storage.type.function', 'transparent entity.name.function', 'u8 support.type.primitive',
    'ens keyword.other.contract', 'task storage.type', 'while keyword.control',
    'read support.function', 'project entity.name.function', '4096 constant.numeric'
  ]) assert.ok(tokens.has(pair + '.metal-lang'), pair)
  const quoted = language.tokenizeLine('"# // hello" // comment', textmate.INITIAL)
  assert.ok(quoted.tokens[1].scopes.includes('string.quoted.double.metal-lang'))
  assert.ok(quoted.tokens.at(-1).scopes.includes('comment.line.double-slash.metal-lang'))
  registry.dispose()
  console.log('Metal TextMate grammar passed')
}

test().catch(error => { console.error(error); process.exitCode = 1 })
