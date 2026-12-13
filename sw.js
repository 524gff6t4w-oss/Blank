// cache-version: 1797127935
// cache-version: 1797127794
// cache-version: 1797127281
// cache-version: 1797126430
// cache-version: 1797125765
// cache-version: 1797124581
// cache-version: 1797124219
// cache-version: 1797124019
// cache-version: 1797123531
// cache-version: 1797120363
// cache-version: 1797037982035
const CACHE_NAME = "shogi-ai-recorder-v1797129271";
const ASSETS = [
  "./",
  "./index.html", "./dojo.js?v=1",
  "./manifest.json",
  "./classes.json",
  "./shogi_model.onnx",
  "./ort/ort-wasm-simd.wasm",
  "./ort/ort-wasm.wasm",
  "./ort/ort.wasm.min.js"
];

self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => cache.addAll(ASSETS)).then(() => self.skipWaiting())
  );
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((keys) =>
      Promise.all(keys.filter((k) => k !== CACHE_NAME).map((k) => caches.delete(k)))
    ).then(() => self.clients.claim())
  );
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  if (url.origin !== self.location.origin) return;

  event.respondWith(
    caches.match(event.request, { ignoreSearch: true }).then((cached) => {
      if (cached) return cached;
      return fetch(event.request)
        .then((res) => {
          if (res && res.status === 200) {
            const copy = res.clone();
            caches.open(CACHE_NAME).then((cache) => cache.put(event.request, copy));
          }
          return res;
        })
        .catch(() => {
          if (event.request.mode === "navigate") {
            return caches.match("./index.html");
          }
        });
    })
  );
});
