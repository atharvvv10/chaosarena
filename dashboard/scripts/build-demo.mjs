import { spawnSync } from 'node:child_process'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { fileURLToPath } from 'node:url'
import { build } from 'vite'

const dashboard = fileURLToPath(new URL('../', import.meta.url))
const repository = fileURLToPath(new URL('../../', import.meta.url))
const exported = spawnSync(process.env.CHAOSARENA_PYTHON || 'python', ['-m', 'scripts.export_dashboard_demo'], {
  cwd: repository,
  encoding: 'utf8',
  maxBuffer: 4 * 1024 * 1024,
})
if (exported.error || exported.status !== 0) {
  throw new Error(exported.stderr || exported.error?.message || 'Could not export the recorded demo evidence.')
}

const result = await build({
  root: dashboard,
  mode: 'demo',
  define: { __CHAOSARENA_DEMO__: JSON.parse(exported.stdout) },
  build: { write: false, assetsInlineLimit: 1_000_000 },
})
const entries = (Array.isArray(result) ? result : [result]).flatMap(build => build.output)
const script = entries.find(entry => entry.type === 'chunk' && entry.isEntry)
const styles = entries.find(entry => entry.type === 'asset' && entry.fileName.endsWith('.css'))
const page = entries.find(entry => entry.fileName === 'index.html')
if (!script || !styles || !page || entries.length !== 3 || script.imports.length || script.dynamicImports.length) {
  throw new Error('The standalone demo must contain a single script, stylesheet, and HTML entry.')
}

const fontLicenses = await Promise.all(['space-grotesk', 'dm-sans'].map(async font => {
  const license = await readFile(new URL(`../src/assets/fonts/${font}-OFL.txt`, import.meta.url), 'utf8')
  return `<!-- ${font} font license\n${license.replace(/\r\n/g, '\n').trim()}\n-->`
}))
const html = String(page.source)
  .replace(/<script\b[^>]*\bsrc="[^"]+"[^>]*><\/script>/, () =>
    `<script type="module">\n${script.code.replace(/<\/script/gi, '<\\/script')}\n</script>`)
  .replace(/<link\b[^>]*\brel="stylesheet"[^>]*>/, () => `<style>\n${styles.source}\n</style>`)
  .replace('</head>', () => `${fontLicenses.join('\n')}\n</head>`)
if (!html.includes('<script type="module">') || !html.includes('<style>')) {
  throw new Error('Could not inline the demo script and stylesheet.')
}

const target = new URL('../dist-demo/', import.meta.url)
await mkdir(target, { recursive: true })
await writeFile(new URL('chaosarena.html', target), html, 'utf8')
console.log('Standalone demo written to dashboard/dist-demo/chaosarena.html')
