import { readFile } from 'node:fs/promises'
import { resolve, sep } from 'node:path'
import tailwindcss from '@tailwindcss/vite'
import react from '@vitejs/plugin-react'
import { defineConfig, type Connect, type Plugin } from 'vite'

const dataDir = resolve(import.meta.dirname, '../data')

// Serves ../data live, so a `git pull` shows up without rebuilding.
const serveData: Connect.NextHandleFunction = async (req, res, next) => {
  const path = (req.url ?? '').split('?')[0]
  if (!path.startsWith('/data/')) return next()
  try {
    const file = resolve(dataDir, decodeURIComponent(path.slice('/data/'.length)))
    const allowed =
      file.startsWith(dataDir + sep) && file.endsWith('.json') && !file.includes(`${sep}.`)
    if (!allowed) throw new Error('forbidden')
    const body = await readFile(file)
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
}

export default defineConfig({
  // Relative asset paths work both at localhost:9000/ and at <user>.github.io/<repo>/
  base: './',
  plugins: [react(), tailwindcss(), dataPlugin],
  server: { port: 9000, strictPort: true },
  preview: { port: 9000, strictPort: true },
})
