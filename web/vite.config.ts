import { readdir, readFile } from 'node:fs/promises'
import { resolve } from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Connect, type Plugin } from 'vite'

const dataDir = resolve(import.meta.dirname, '../data')

const files = ['index.json', 'news.json', 'status.json']

/** data/<domain>/YYYY-MM.jsonl merged newest first; news is kept in its own file. */
async function buildIndex(news: boolean) {
  const items = []
  for (const domain of await readdir(dataDir, { withFileTypes: true })) {
    if (!domain.isDirectory() || (domain.name === 'news') !== news) continue
    for (const name of await readdir(resolve(dataDir, domain.name))) {
      if (!name.endsWith('.jsonl')) continue
      const text = await readFile(resolve(dataDir, domain.name, name), 'utf8')
      for (const line of text.split('\n')) {
        if (!line) continue
        const item = JSON.parse(line)
        items.push({ domain: domain.name, date: item.published_at.slice(0, 10), ...item })
      }
    }
  }
  items.sort((a, b) => b.published_at.localeCompare(a.published_at))
  return JSON.stringify(items)
}

const content = (name: string) =>
  name === 'status.json'
    ? readFile(resolve(dataDir, name), 'utf8')
    : buildIndex(name === 'news.json')

// Serves ../data live, so a `git pull` shows up without rebuilding.
const serveData: Connect.NextHandleFunction = async (req, res, next) => {
  const path = (req.url ?? '').split('?')[0]
  if (!path.startsWith('/data/')) return next()
  try {
    const name = path.slice('/data/'.length)
    if (!files.includes(name)) throw new Error('not served')
    const body = await content(name)
    res.setHeader('Content-Type', 'application/json; charset=utf-8')
    res.setHeader('Cache-Control', 'no-cache')
    res.end(body)
  } catch {
    res.statusCode = 404
    res.end('not found')
  }
}

const dataPlugin: Plugin = {
  name: 'cime-data',
  configureServer: (server) => void server.middlewares.use(serveData),
  configurePreviewServer: (server) => void server.middlewares.use(serveData),
  // Static hosting (GitHub Pages) gets the same files in the build output.
  async generateBundle() {
    for (const name of files) {
      this.emitFile({ type: 'asset', fileName: `data/${name}`, source: await content(name) })
    }
  },
}

export default defineConfig({
  // Relative asset paths work both at localhost:9000/ and at <user>.github.io/<repo>/
  base: './',
  plugins: [react(), tailwindcss(), dataPlugin],
  server: { port: 9000, strictPort: true },
  preview: { port: 9000, strictPort: true },
})
