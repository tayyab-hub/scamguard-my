// Small loopback-only test server for built frontend assets and Vercel-style SPA rewrites.
// Resolve requested paths inside dist, serve the WASM MIME type and return safe errors; no
// backend proxy is provided.

// Test-only static server: exercise built files and the checked-in Vercel SPA rewrite.
// No API implementation, fixture responses, FastAPI process or development proxy.
import { createServer, request as forward } from 'node:http'
import { readFile, stat } from 'node:fs/promises'
import { extname, resolve, sep } from 'node:path'
import { fileURLToPath, URL } from 'node:url'
import process from 'node:process'

const frontend = fileURLToPath(new URL('../', import.meta.url))
const output = resolve(frontend, 'dist')
const { rewrites, headers: headerRules = [] } = JSON.parse(
  await readFile(resolve(frontend, 'vercel.json'), 'utf8'),
)
// Apply the checked-in Vercel response headers (CSP and friends) so built-site tests run under the
// same policy as production.
const securityHeaders = (pathname) =>
  Object.fromEntries(
    headerRules
      .filter(({ source }) => new RegExp(`^${source}$`).test(pathname))
      .flatMap(({ headers }) => headers.map(({ key, value }) => [key, value])),
  )
const types = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'text/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.svg': 'image/svg+xml',
  '.png': 'image/png',
  '.json': 'application/json',
  '.wasm': 'application/wasm',
}

async function findFile(pathname) {
  const candidate = resolve(output, `.${pathname}`)
  if (!candidate.startsWith(output + sep)) return undefined
  return (await stat(candidate).catch(() => undefined))?.isFile() ? candidate : undefined
}

const port = Number(process.env.PORT || 4173)
// Optional test-only proxy (like Vercel's /api rewrite) so persistence tests can run the built
// site, with its security headers, against a local FastAPI server.
const apiTarget = process.env.API_PROXY_TARGET ? new URL(process.env.API_PROXY_TARGET) : null

createServer(async (request, response) => {
  if (apiTarget && request.url.startsWith('/api/')) {
    const upstream = forward(
      {
        hostname: apiTarget.hostname,
        port: apiTarget.port,
        path: request.url,
        method: request.method,
        headers: { ...request.headers, host: apiTarget.host },
      },
      (reply) => {
        response.writeHead(reply.statusCode ?? 502, reply.headers)
        reply.pipe(response)
      },
    )
    upstream.on('error', () => response.writeHead(502).end())
    request.pipe(upstream)
    return
  }
  try {
    const pathname = decodeURIComponent(new URL(request.url, `http://127.0.0.1:${port}`).pathname)
    let file = await findFile(pathname)
    if (!file) {
      const rewrite = rewrites.find(({ source }) => new RegExp(`^${source}$`).test(pathname))
      if (rewrite) file = await findFile(rewrite.destination)
    }
    if (!file) {
      response.writeHead(404).end()
      return
    }
    response.writeHead(200, {
      ...securityHeaders(pathname),
      'Content-Type': types[extname(file)] || 'application/octet-stream',
      'Cache-Control': 'no-store',
    })
    response.end(await readFile(file))
  } catch {
    response.writeHead(500).end()
  }
}).listen(port, '127.0.0.1')
