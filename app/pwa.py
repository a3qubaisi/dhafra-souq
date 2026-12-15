"""Makes the web app installable on phones ("Add to Home Screen") and usable offline."""
import json
from pathlib import Path

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, Response

STATIC = Path(__file__).parent / "static"

SERVICE_WORKER = """
const CACHE = "%(cache)s";
const SHELL = %(shell)s;
self.addEventListener("install", e => {
  e.waitUntil(caches.open(CACHE).then(c => c.addAll(SHELL)).then(() => self.skipWaiting()));
});
self.addEventListener("activate", e => {
  e.waitUntil(caches.keys().then(keys => Promise.all(
    keys.filter(k => k !== CACHE).map(k => caches.delete(k)))).then(() => self.clients.claim()));
});
self.addEventListener("fetch", e => {
  const req = e.request;
  if (req.method !== "GET" || new URL(req.url).origin !== location.origin) return;
  // Network first so data is always fresh; fall back to the cached screen offline.
  e.respondWith(fetch(req).then(res => {
    if (res.ok && SHELL.includes(new URL(req.url).pathname)) {
      const copy = res.clone(); caches.open(CACHE).then(c => c.put(req, copy));
    }
    return res;
  }).catch(() => caches.match(req).then(r => r || caches.match(SHELL[0]))));
});
"""

HEAD_TAGS = (
    '<link rel="manifest" href="/manifest.webmanifest">'
    '<meta name="theme-color" content="{color}">'
    '<meta name="apple-mobile-web-app-capable" content="yes">'
    '<meta name="mobile-web-app-capable" content="yes">'
    '<meta name="apple-mobile-web-app-title" content="{short}">'
    '<link rel="apple-touch-icon" href="/icon-180.png">'
    '<link rel="icon" type="image/png" sizes="64x64" href="/icon-64.png">'
    '<link rel="icon" type="image/png" sizes="192x192" href="/icon-192.png">'
)

REGISTER_SW = (
    "<script>if('serviceWorker' in navigator){addEventListener('load',()=>"
    "navigator.serviceWorker.register('/sw.js').catch(()=>{}));}</script>"
)


def head_tags(short: str, color: str) -> str:
    return HEAD_TAGS.format(short=short, color=color) + REGISTER_SW


def register(app: FastAPI, *, name: str, short: str, description: str, color: str,
             background: str, start_url: str, shell: list[str], version: str = "v1") -> None:
    manifest = {
        "name": name, "short_name": short, "description": description,
        "start_url": start_url, "scope": "/", "display": "standalone",
        "background_color": background, "theme_color": color, "lang": "ar", "dir": "auto",
        "icons": [{"src": f"/icon-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "any"}
                  for s in (192, 512)]
                 + ([{"src": f"/maskable-{s}.png", "sizes": f"{s}x{s}", "type": "image/png", "purpose": "maskable"}
                     for s in (192, 512)] if (STATIC / "icon-mask-512.png").is_file() else []),
    }
    worker = SERVICE_WORKER % {"cache": f"{short}-{version}", "shell": json.dumps(shell)}

    @app.get("/manifest.webmanifest", include_in_schema=False)
    def manifest_file():
        return Response(json.dumps(manifest, ensure_ascii=False),
                        media_type="application/manifest+json")

    @app.get("/sw.js", include_in_schema=False)
    def service_worker():
        return Response(worker, media_type="application/javascript",
                        headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})

    @app.get("/icon-{size}.png", include_in_schema=False)
    def icon(size: int):
        path = STATIC / f"icon-{size}.png"
        if size not in (64, 180, 192, 512) or not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/hero-{width}.webp", include_in_schema=False)
    def hero_image(width: int):
        path = STATIC / f"hero-{width}.webp"
        if width not in (900, 1344) or not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "public, max-age=604800"})

    @app.get("/favicon.ico", include_in_schema=False)
    def favicon():
        return FileResponse(STATIC / "icon-64.png", media_type="image/png",
                            headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/maskable-{size}.png", include_in_schema=False)
    def icon_mask(size: int):
        path = STATIC / f"icon-mask-{size}.png"
        if size not in (192, 512) or not path.is_file():
            raise HTTPException(status_code=404)
        return FileResponse(path, media_type="image/png", headers={"Cache-Control": "public, max-age=86400"})
