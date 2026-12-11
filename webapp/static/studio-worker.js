"use strict";

const cachePrefix = "taijianicu-manuscript-shell-";
const cacheName = cachePrefix + "v2";
const files = ["manuscript.html", "manuscript.css", "manuscript-transfer.js", "manuscript.js", "favicon.svg"];
const urls = files.map((file) => new URL("/static/" + file, self.location.origin).href);

self.addEventListener("install", (event) => {
  event.waitUntil((async () => {
    // Only anonymous, public static resources can become available offline.
    const resources = await Promise.all(urls.map(async (url) => {
      const response = await fetch(url, { credentials: "omit", cache: "no-store", redirect: "error" });
      if (!response.ok || /private|no-store/i.test(response.headers.get("Cache-Control") ?? "")) {
        throw new Error("Offline preparation unavailable");
      }
      return response;
    }));
    const cache = await caches.open(cacheName);
    await Promise.all(resources.map((response, index) => cache.put(urls[index], response)));
    await self.skipWaiting();
  })());
});

self.addEventListener("activate", (event) => {
  event.waitUntil((async () => {
    for (const name of await caches.keys()) {
      if (name.startsWith(cachePrefix) && name !== cacheName) await caches.delete(name);
    }
    await self.clients.claim();
  })());
});

self.addEventListener("fetch", (event) => {
  if (event.request.method !== "GET") return;
  const url = new URL(event.request.url);
  const publicAsset = event.request.mode === "navigate" ? url.origin + url.pathname : url.href;
  const studioEntry = event.request.mode === "navigate" && url.origin === self.location.origin &&
    (url.pathname === "/" || url.pathname === "/studio" || url.pathname.startsWith("/studio/"));
  if (!studioEntry && !urls.includes(publicAsset)) return;
  event.respondWith((async () => {
    let response;
    try {
      response = await fetch(event.request);
    } catch (error) {
      if (studioEntry && await caches.match(urls[0], { cacheName })) {
        return Response.redirect(urls[0]);
      }
      const resource = await caches.match(publicAsset, { cacheName });
      if (resource) return resource;
      throw error;
    }
    if (response.status === 401 || response.status === 403 ||
        /private|no-store/i.test(response.headers.get("Cache-Control") ?? "")) {
      await caches.delete(cacheName);
    }
    return response;
  })());
});
