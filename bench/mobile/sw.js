const version='plate-mobile-v5',shell=['/','/app.js','/192.png','/512.png','/app.webmanifest','/foods']
self.oninstall=e=>e.waitUntil(caches.open(version).then(c=>c.addAll(shell)).then(()=>self.skipWaiting()))
self.onactivate=e=>e.waitUntil(self.clients.claim())
self.onfetch=e=>{
 const url=new URL(e.request.url)
 if(e.request.method==='GET'&&url.origin===location.origin&&shell.includes(url.pathname))
 e.respondWith(fetch(e.request).catch(()=>caches.match(url.pathname,{cacheName:version})))
}
