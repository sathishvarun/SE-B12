/* Kalam service worker: caches only static files so the app installs and opens fast.
   Pages and data always come fresh from the server. */
var CACHE = "kalam-static-v5";
var ASSETS = ["/static/css/kalam.css?v=5", "/static/js/app.js?v=1", "/static/img/favicon.svg",
  "/static/fonts/fraunces-latin-500-normal.woff2", "/static/fonts/inter-latin-400-normal.woff2"];
self.addEventListener("install", function (e) { e.waitUntil(caches.open(CACHE).then(function (c) { return c.addAll(ASSETS); })); self.skipWaiting(); });
self.addEventListener("activate", function (e) {
  e.waitUntil(caches.keys().then(function (keys) { return Promise.all(keys.filter(function (k) { return k !== CACHE; }).map(function (k) { return caches.delete(k); })); }));
  self.clients.claim();
});
self.addEventListener("fetch", function (e) {
  var url = new URL(e.request.url);
  if (e.request.method !== "GET" || url.origin !== location.origin || !url.pathname.startsWith("/static/")) return;
  e.respondWith(caches.match(e.request).then(function (hit) { return hit || fetch(e.request); }));
});
