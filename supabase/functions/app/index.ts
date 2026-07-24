import "@supabase/functions-js/edge-runtime.d.ts"

const SUPABASE_URL = Deno.env.get("SUPABASE_URL")!
const SERVICE_ROLE_KEY = Deno.env.get("SUPABASE_SERVICE_ROLE_KEY")!

const CONTENT_TYPES: Record<string, string> = {
  ".html": "text/html; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".js": "application/javascript; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".geojson": "application/geo+json; charset=utf-8",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".svg": "image/svg+xml",
  ".ico": "image/x-icon",
  ".pdf": "application/pdf",
  ".webp": "image/webp",
}

Deno.serve(async (req) => {
  const url = new URL(req.url)
  let path = url.pathname.replace(/^\/?app\/?/, "").replace(/^\//, "")
  if (!path) path = "index.html"

  const ext = path.substring(path.lastIndexOf("."))
  const contentType = CONTENT_TYPES[ext] || "application/octet-stream"

  const storageUrl = `${SUPABASE_URL}/storage/v1/object/site/${path}`
  const res = await fetch(storageUrl, {
    headers: { Authorization: `Bearer ${SERVICE_ROLE_KEY}` },
  })

  if (!res.ok) {
    const body = await res.text()
    return new Response(JSON.stringify({
      error: `Failed to fetch`,
      pathname: url.pathname,
      path,
      storageUrl,
      supabaseUrl: SUPABASE_URL,
      status: res.status,
      storageBody: body.slice(0, 300),
    }), {
      status: 404,
      headers: { "Content-Type": "application/json" },
    })
  }

  const body = await res.arrayBuffer()
  return new Response(body, {
    headers: {
      "Content-Type": contentType,
      "Cache-Control": "public, max-age=3600",
    },
  })
})
