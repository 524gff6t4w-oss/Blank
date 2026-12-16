const CACHE_NAME = "shogi-orig-zoom-v1797391176";
const ASSETS = ["./", "./index.html", "./clock.html", "https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js", "https://unpkg.com/peerjs@1.5.4/dist/peerjs.min.js", "./shogi_model.onnx?v=1797389540"];

self.addEventListener("install", (e) => {
  self.skipWaiting();
  e.waitUntil(
    caches.open(CACHE_NAME).then((cache) =>
      Promise.allSettled(ASSETS.map((url) => cache.add(url)))
    )
  );
});

self.addEventListener("activate", (e) => {
  e.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    caches.match(e.request, { ignoreSearch: false }).then((cached) => {
      if (cached) return cached;
      return fetch(e.request).then((res) => {
        if (res && (res.status === 200 || res.type === "opaque")) {
          const copy = res.clone();
          caches.open(CACHE_NAME).then((c) => c.put(e.request, copy));
        }
        return res;
      }).catch(() => caches.match("./index.html", "./clock.html", "https://cdn.jsdelivr.net/npm/jsqr@1.4.0/dist/jsQR.min.js", "https://unpkg.com/peerjs@1.5.4/dist/peerjs.min.js"));
    })
  );
});
