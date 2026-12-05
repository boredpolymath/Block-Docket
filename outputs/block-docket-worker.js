"use strict";

const scope = self.registration.scope;
const cachePrefix = "block-docket-shell:" + scope + ":";
const shellCache = cachePrefix + "2";
const home = new URL("./", scope).href;
const shell = [
  "./", "./analytics.js", "./analytics.css",
  "block-docket.webmanifest",
  "block-docket-icons/block-token-32.png",
  "block-docket-icons/block-token-180.png",
  "block-docket-icons/block-token-192.png",
  "block-docket-icons/block-token-512.png",
].map(file => new URL(file, scope).href);

self.addEventListener("install", event => {
  event.waitUntil(caches.open(shellCache).then(cache => cache.addAll(shell)));
});

self.addEventListener("activate", event => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(cachePrefix) && name !== shellCache) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", event => {
  const {request} = event;
  if (request.method !== "GET") return;

  const url = new URL(request.url);
  url.search = "";
  const isHome = request.mode === "navigate" &&
    (url.href === home || url.href === new URL("index.html", scope).href);
  const key = isHome ? home : request.url;
  if (!shell.includes(key)) return;

  event.respondWith((async () => {
    const cache = await caches.open(shellCache);
    let response;
    try {
      response = await fetch(request);
    } catch (error) {
      const saved = await cache.match(key);
      if (saved) return saved;
      throw error;
    }
    if (response.ok) {
      try { await cache.put(key, response.clone()); } catch (error) {
        console.warn("Block Docket could not refresh its offline copy.", error);
      }
    }
    return response;
  })());
});
