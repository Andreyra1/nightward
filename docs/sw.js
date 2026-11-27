// Precache everything, then serve cache-first: once installed the app runs
// with no server and no network at all. CACHE is stamped with a build hash so
// a rebuild replaces the old copy instead of serving it forever.
const CACHE = "nightward-6577d6860004";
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
