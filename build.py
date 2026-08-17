#!/usr/bin/env python3
"""Wrap sleep-coach.html (an artifact fragment) into an installable offline PWA.

The artifact host injects <!doctype><head><body> at publish time, so the source
file has no head of its own. Served locally it needs one -- above all a viewport
meta, without which iPhone Safari lays the page out at 980px.

Also emits a service worker + manifest so the app installs and runs with no
server. NOTE: service workers only register in a *secure context* -- HTTPS, or
localhost. Over http://<lan-ip> the browser refuses, so the built page shows an
explicit "offline: needs HTTPS" chip rather than failing silently.

Run after editing sleep-coach.html:  python3 build.py
"""
import hashlib
import pathlib
import re
import struct
import zlib

HERE = pathlib.Path(__file__).parent
SRC = HERE / "sleep-coach.html"
OUT = HERE / "docs"          # GitHub Pages serves this folder as the site root

BG = (14, 18, 25)          # --bg dark
AMBER = (233, 164, 92)     # --awake
BLUE = (127, 160, 236)     # --asleep


def moon_png(size):
    """The brand mark: a crescent, amber into blue, on the app's dark ground."""
    cx = cy = size / 2
    r_disc = size * 0.42
    bx, by = cx + size * 0.17, cy - size * 0.17   # crescent bite
    r_bite = size * 0.29
    ss = 3 if size <= 192 else 2                  # supersample for smooth edges

    rows = []
    for y in range(size):
        row = bytearray()
        for x in range(size):
            acc = [0.0, 0.0, 0.0]
            for sy in range(ss):
                for sx in range(ss):
                    px, py = x + (sx + 0.5) / ss, y + (sy + 0.5) / ss
                    d1 = ((px - cx) ** 2 + (py - cy) ** 2) ** 0.5
                    d2 = ((px - bx) ** 2 + (py - by) ** 2) ** 0.5
                    if d1 <= r_disc and d2 > r_bite:
                        t = max(0.0, min(1.0, ((px + py) / (2 * size) - 0.15) / 0.7))
                        col = [AMBER[i] + (BLUE[i] - AMBER[i]) * t for i in range(3)]
                    else:
                        col = list(BG)
                    for i in range(3):
                        acc[i] += col[i]
            n = ss * ss
            row += bytes(int(acc[i] / n + 0.5) for i in range(3))
        rows.append(row)

    raw = b"".join(b"\x00" + bytes(r) for r in rows)

    def chunk(tag, data):
        return (struct.pack(">I", len(data)) + tag + data
                + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF))

    return (b"\x89PNG\r\n\x1a\n"
            + chunk(b"IHDR", struct.pack(">IIBBBBB", size, size, 8, 2, 0, 0, 0))
            + chunk(b"IDAT", zlib.compress(raw, 9))
            + chunk(b"IEND", b""))


MANIFEST = """{
  "name": "Nightward",
  "short_name": "Nightward",
  "description": "Wake-window sleep tracking and an adaptive schedule for a 5-month-old.",
  "start_url": "./",
  "scope": "./",
  "display": "standalone",
  "orientation": "portrait",
  "background_color": "#0E1219",
  "theme_color": "#0E1219",
  "icons": [
    { "src": "icon-192.png", "sizes": "192x192", "type": "image/png" },
    { "src": "icon-512.png", "sizes": "512x512", "type": "image/png" },
    { "src": "icon-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable" }
  ]
}
"""

SW = """// Precache everything, then serve cache-first: once installed the app runs
// with no server and no network at all. CACHE is stamped with a build hash so
// a rebuild replaces the old copy instead of serving it forever.
const CACHE = "nightward-%(stamp)s";
const FILES = [
  "./", "./index.html", "./manifest.webmanifest",
  "./icon.png", "./icon-192.png", "./icon-512.png"
];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(FILES)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys()
      .then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k))))
      .then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  // Navigations always resolve to the shell, so a cold offline launch works.
  if (e.request.mode === "navigate") {
    e.respondWith(caches.match("./index.html").then((r) => r || fetch(e.request)));
    return;
  }
  e.respondWith(
    caches.match(e.request).then((hit) => hit || fetch(e.request).then((res) => {
      if (res && res.status === 200 && res.type === "basic") {
        const copy = res.clone();
        caches.open(CACHE).then((c) => c.put(e.request, copy));
      }
      return res;
    }).catch(() => caches.match("./index.html")))
  );
});
"""

# Registers the worker and reports the result in the footer. A secure-context
# check up front is the whole point: on http://<lan-ip> register() rejects, and
# without this the failure is invisible.
BOOT = """
<script>
(function () {
  function chip(text, ok) {
    var foot = document.querySelector(".foot");
    if (!foot) return;
    var s = document.getElementById("swChip") || document.createElement("span");
    s.id = "swChip";
    s.textContent = text;
    s.style.cssText = "font-size:11px;padding:6px 12px;border-radius:999px;align-self:center;" +
      "border:1px solid " + (ok ? "var(--asleep-line)" : "var(--warn)") + ";" +
      "color:" + (ok ? "var(--asleep)" : "var(--warn)") + ";";
    if (!s.parentNode) foot.appendChild(s);
  }
  if (!("serviceWorker" in navigator)) { chip("offline unsupported", false); return; }
  if (!window.isSecureContext) {
    chip("offline off \\u00b7 needs HTTPS", false);
    return;
  }
  navigator.serviceWorker.register("./sw.js")
    .then(function () { chip("offline ready", true); })
    .catch(function (err) { chip("offline failed \\u00b7 " + err.name, false); });
})();
</script>
"""

HEAD = """<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-title" content="Nightward">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="format-detection" content="telephone=no">
<meta name="theme-color" content="#0E1219" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#F4F6FA" media="(prefers-color-scheme: light)">
<meta name="color-scheme" content="dark light">
<link rel="manifest" href="manifest.webmanifest">
<link rel="apple-touch-icon" href="icon.png">
<link rel="icon" href="icon.png">
<style>
/* stand-in for the reset the artifact host injects */
*,*::before,*::after { box-sizing: border-box; }
html { -webkit-text-size-adjust: 100%; }
body { margin: 0; min-height: 100dvh; }
</style>
</head>
<body>
"""


def main():
    src = SRC.read_text()
    m = re.search(r"<title>(.*?)</title>\s*", src, re.S)   # <title> belongs in <head>
    title = m.group(1) if m else "Nightward"
    body = (src[:m.start()] + src[m.end():]) if m else src
    stamp = hashlib.sha256(src.encode()).hexdigest()[:12]

    OUT.mkdir(exist_ok=True)
    head = HEAD.replace("<head>", "<head>\n<title>%s</title>" % title, 1)
    (OUT / "index.html").write_text(head + body.strip() + BOOT + "\n</body>\n</html>\n")
    (OUT / "manifest.webmanifest").write_text(MANIFEST)
    (OUT / "sw.js").write_text(SW % {"stamp": stamp})
    (OUT / ".nojekyll").write_text("")   # keep Pages from running the files through Jekyll
    for name, size in [("icon.png", 180), ("icon-192.png", 192), ("icon-512.png", 512)]:
        (OUT / name).write_bytes(moon_png(size))

    print("build %s -> %s" % (stamp, OUT))
    for f in sorted(OUT.iterdir()):
        print("  %-24s %6.1f KB" % (f.name, f.stat().st_size / 1024))


if __name__ == "__main__":
    main()
