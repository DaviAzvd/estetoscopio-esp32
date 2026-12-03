/* Service worker: guarda os arquivos do app para que ele abra sem internet depois da
   primeira visita. Estratégia "rede primeiro": com internet, sempre busca a versão mais
   nova (e atualiza a cópia guardada); sem internet, usa a cópia. Assim uma correção
   publicada no GitHub Pages chega ao celular na abertura seguinte.
   Ao mudar a lista de arquivos, troque o nome do cache para descartar o antigo. */
const CACHE = "ausculta-v17";
const FILES = ["./", "./index.html", "./estilo.css", "./app.js", "./manifest.json", "./icon.svg", "./icon-192.png", "./icon-512.png"];

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => Promise.all(FILES.map((f) => c.add(f).catch(() => {})))));
  self.skipWaiting();
});

self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((keys) => Promise.all(keys.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
});

self.addEventListener("fetch", (e) => {
  if (e.request.method !== "GET") return;
  e.respondWith(
    fetch(e.request)
      .then((r) => {
        if (r.ok) {
          const copy = r.clone();
          caches.open(CACHE).then((c) => c.put(e.request, copy));
        }
        return r;
      })
      .catch(() => caches.match(e.request, { ignoreSearch: true })),
  );
});
